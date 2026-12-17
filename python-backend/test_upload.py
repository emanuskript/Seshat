import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

import app


class UploadTests(unittest.TestCase):
    def test_jpeg_in_external_data_directory_is_readable_at_returned_url(self):
        photo = io.BytesIO()
        Image.new("RGB", (37, 19), "white").save(photo, "JPEG")
        photo.seek(0)
        client = app.app.test_client()
        with tempfile.TemporaryDirectory() as directory:
            static = Path(directory) / "static"
            with patch.multiple(app, STATIC_DIR=static, JOBS_DIR=static / "jobs"):
                result = client.post("/prepare", data={"image": (photo, "page.JPG")})
                self.assertEqual(result.status_code, 200)
                path = result.get_json()["pages"][0]["image_static"]
                with client.get(path) as response:
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.mimetype, "image/jpeg")
                    self.assertTrue(response.cache_control.no_store)
                    with Image.open(io.BytesIO(response.data)) as page:
                        page.load()
                        self.assertEqual(page.size, (37, 19))
