"""Check the viewer's JPEG round trip through local Nginx after deployment."""
import io
import json
import re
import subprocess
import sys

from PIL import Image


def check(host, tls, port=None):
    scheme = "https" if tls else "http"
    port = port or (443 if tls else 80)
    origin = f"{scheme}://{host}:{port}"
    curl = [
        "curl", "--fail", "--silent", "--show-error", "--max-time", "30",
        "--noproxy", "*", "--resolve", f"{host}:{port}:127.0.0.1",
    ]
    photo = io.BytesIO()
    Image.new("RGB", (32, 24), "orange").save(photo, "JPEG")
    result = subprocess.check_output(
        [*curl, "-F", "image=@-;filename=check.jpg;type=image/jpeg", origin + "/ml/prepare"],
        input=photo.getvalue(),
    )
    path = json.loads(result)["pages"][0]["image_static"]
    if not re.fullmatch(r"/static/jobs/[0-9a-f]{12}/page_1\.jpg", path):
        raise ValueError(f"Unexpected image path: {path!r}")
    # The normal job expiry timer removes this small synthetic upload.
    data = subprocess.check_output([*curl, origin + "/ml" + path])
    with Image.open(io.BytesIO(data)) as page:
        if page.format != "JPEG" or page.size != (32, 24):
            raise ValueError("Unexpected prepared image")
        page.load()


if __name__ == "__main__":
    check(sys.argv[1], sys.argv[2] == "1")
