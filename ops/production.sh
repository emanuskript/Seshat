#!/usr/bin/env bash
# Production VM. Keep both names on the same renewable certificate.
set -euo pipefail
export APP_HOST=v021067.vm.gwdguser.de
export APP_ALIAS=seshat.134-76-21-67.sslip.io
exec bash "$(dirname "$0")/gwdg_deploy.sh"
