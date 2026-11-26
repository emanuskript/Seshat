# Seshat

Seshat is a manuscript annotation and analysis platform. It combines:
- a Vue frontend for image/PDF upload, IIIF viewing, annotation, export, and scribe-analysis workflows,
- a Python Flask backend for image preparation + scribe detection,
- an optional Node/Express + WebSocket collaboration server with PostgreSQL.

## Repository Structure

- `src/` — Vue frontend
- `python-backend/` — Flask ML/OCR backend (`/health`, `/prepare`, `/analyze`, ...)
- `server/` — collaboration API + WebSocket backend (`/api/sessions`, `/ws`)
- `ops/gwdg_deploy.sh` — Ubuntu deployment script (frontend + both backends + nginx)
- `DEPLOYING_TO_HF.md` — Hugging Face Spaces (Docker) backend deployment guide

## Prerequisites

- Node.js 20 or 22 (20 LTS recommended)
- npm
- Python 3.10+ (3.11 recommended)
- (Optional for collaboration server) Docker + Docker Compose

## Local Development

### 1) Install frontend dependencies

```bash
npm install
```

### 2) Create and install Python backend environment

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r python-backend/requirements.txt
```

### 3) Run the Python backend (terminal A)

```bash
cd python-backend
../.venv/bin/python app.py
```

Default backend URL: `http://localhost:5001`

### 4) Run the frontend (terminal B)

```bash
npm run serve
```

Default frontend URL: `http://localhost:8081`

The frontend proxies ML calls from `/ml/*` to `http://localhost:5001` via `vue.config.js`.

## IIIF compatibility

Seshat accepts IIIF Presentation API 2 and 3 manifests as well as direct image
URLs. The shared parser in `src/services/iiifService.js` preserves canvas order
and identity, reads v2 sequences/canvases and v3 AnnotationPages, accepts both
`id`/`@id` and `type`/`@type`, and selects only image-bearing painting
annotations. Multiple image alternatives on one canvas remain one manuscript
page.

Image API 2 and 3 services are resolved from the painting body. Seshat fetches
`info.json` before initializing OpenSeadragon:

- services advertising tiles are passed to OpenSeadragon as IIIF tile sources;
- non-tiled services use an advertised, appropriately sized derivative;
- Image API 3 uses `max` rather than the invalid v2-only `full` size keyword;
- a valid image URL supplied by the manifest is retained as the fallback when
  `info.json` is unavailable.

Manifest and image-service metadata requests have a 15-second timeout and at
most two retries with exponential backoff for network errors, timeouts, HTTP
408/425/429, and HTTP 5xx responses. Permanent HTTP errors, malformed JSON, and
non-manifest JSON are not retried. Failed manifest requests are never silently
reinterpreted as image URLs. The viewer displays a retryable error state instead
of an indefinite spinner.

Both reference providers currently allow browser CORS requests, so no manifest
proxy is required:

- e-codices Presentation v2:
  `https://www.e-codices.unifr.ch/metadata/iiif/csg-1394/manifest.json`
- Bayerische Staatsbibliothek Presentation v3:
  `https://api.digitale-sammlungen.de/iiif/presentation/v3/bsb00075075/manifest`

Deterministic tests use captured provider fixtures and do not require network
access:

```bash
npm run test:iiif
```

An optional live integration check fetches both manifests, resolves their first
Image API service, and validates a first-page image response:

```bash
npm run test:iiif:live
```

Run the complete frontend service suite, lint, and production build with:

```bash
npm test
npm run lint
npm run build
```

### 5) (Optional) Run collaboration server (terminal C)

```bash
cd server
npm install
npm run setup
npm run dev
```

Default collaboration URL: `http://localhost:3001`

## Environment Variables

The frontend reads these values when present:

- `VUE_APP_API_URL` — collaboration API base URL (e.g. `http://localhost:3001`)
- `VUE_APP_WS_URL` — collaboration WebSocket URL base (e.g. `ws://localhost:3001`)
- `VUE_APP_PHAROSIGHT_API_BASE` — ML backend base URL (e.g. `http://localhost:5001` or `/ml`)
- `VITE_PHAROSIGHT_API_BASE` — same purpose as above, used in some runtime contexts
- `window.__PHAROSIGHT_API_BASE__` — runtime override injected into built frontend

## Build for Production

```bash
npm run build
```

Output is generated in `dist/`.

## Health Checks

- ML backend: `GET /health` (example: `http://localhost:5001/health`)
- Collaboration backend: `GET /health` (example: `http://localhost:3001/health`)

## Troubleshooting

### Upload fails with `Unexpected token 'P', "Proxy erro"...`

This means the frontend got plain-text proxy output (usually backend unreachable) instead of JSON.

Checklist:
1. Ensure frontend is running (`npm run serve`).
2. Ensure Python backend is running on port `5001`.
3. Test proxy path: `http://localhost:8081/ml/health` should return `{"status":"ok"}`.

## Deployment (Server)

The complete production runbook is [DEPLOYMENT.md](DEPLOYMENT.md). It documents
the three processes, PostgreSQL migrations/backups, capability-token migration,
TLS, limits, verification, and rollback.

### Option A: One-command Ubuntu deployment (recommended)

Use `ops/gwdg_deploy.sh` on Ubuntu 22.04:

```bash
sudo APP_HOST=your.server.domain \
  PUBLIC_ORIGIN=https://your.server.domain \
  bash ops/gwdg_deploy.sh
```

What it configures:
- Node.js + npm
- Python venv + ML dependencies
- PostgreSQL database
- collaboration server systemd service
- ML backend systemd service
- nginx reverse proxy serving built frontend + API proxying
- Let's Encrypt TLS certificate, HTTP-to-HTTPS redirect, and automatic renewal

Important environment knobs:
- `APP_HOST` (required)
- `APP_NAME`, `APP_ROOT`, `REPO_URL`, `BRANCH`
- `NODE_PORT` (default `3001`), `PY_PORT` (default `5001`)
- `DB_NAME`, `DB_USER`, `DB_PASS`
- `ENABLE_TLS` (default `1`), `TLS_EMAIL` (recommended for expiry notices)

Before running it, point `APP_HOST` at the VM and allow inbound TCP 80 and 443
in the host firewall and GWDG security group. The script uses the running HTTP
site for the ACME challenge, provisions the certificate, then redirects HTTP to
HTTPS. Set `TLS_EMAIL=you@example.org` to receive certificate notices. Use
`ENABLE_TLS=0` only when a trusted upstream proxy already terminates TLS. Then
verify:
- frontend over `https://<APP_HOST>/`
- collaboration health at `https://<APP_HOST>/health`
- ML health at `https://<APP_HOST>/ml/health`

The deployment script also recovers from an unrelated Cloudsmith Caddy
repository returning an error during `apt-get update`. Because this deployment
uses Nginx, the script disables only the failing Caddy source, preserves it as a
`*.disabled-by-seshat` backup, and retries APT. It does not uninstall an existing
Caddy package or alter its configuration.

### Option B: Manual deployment (frontend + both backends)

1. Build frontend:
   - `npm ci`
   - `npm run build`
2. Serve `dist/` with nginx.
3. Apply `server/prisma/migrations` with `npx prisma migrate deploy`, then run
   the collaboration backend with Node as an unprivileged service.
4. Run the Python backend with Gunicorn as an unprivileged service; do not use
   Flask's development server in production.
5. Configure reverse proxy:
   - `/` → static frontend (`dist/`)
   - `/api` and `/ws` → collaboration backend
   - `/ml` → Python backend

### Option C: Deploy ML backend to Hugging Face Spaces (Docker)

If you only want hosted ML inference while keeping your own frontend/server:
- follow `DEPLOYING_TO_HF.md`,
- set frontend ML base to your HF URL via `VITE_PHAROSIGHT_API_BASE` / `VUE_APP_PHAROSIGHT_API_BASE`.

## Related Docs

- `DEPLOYING_TO_HF.md` — Hugging Face deployment
- `server/README.md` and `server/SETUP.md` — collaboration server setup
- `JSON_UPLOAD_FEATURE.md` — JSON upload flow details

## License

Licensed under Apache License 2.0. See [LICENSE](LICENSE).
