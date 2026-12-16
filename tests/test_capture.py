"""Tests for the phone capture server, uploads and vision review generation."""

import datetime as _dt
import hashlib
import http.client
import json
import os
import re
import stat
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "sg-math-mistake-review" / "scripts"
for path in (SCRIPTS, Path(__file__).resolve().parent):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import capture_auth  # noqa: E402
import capture_server  # noqa: E402
import mistake_store as store  # noqa: E402
import study_app  # noqa: E402
import upload_processor  # noqa: E402
import vision_generator  # noqa: E402
from fake_llm import FakeLLM, isolated_extra_env  # noqa: E402


TINY_JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64 + b"\xff\xd9"


def example_body():
    text = (ROOT / "sg-math-mistake-review" / "references" / "output-template.md").read_text(encoding="utf-8")
    return re.findall(r"```html\n(.*?)```", text, re.S)[0]


def vision_content(title="Rate: pages printed in one minute"):
    return json.dumps({"title": title, "body_html": example_body()})


class CaptureAuthTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.config = Path(self._tmp.name) / "capture.json"
        self._env = isolated_extra_env(capture_config=self.config)
        self._env.__enter__()

    def tearDown(self):
        self._env.__exit__(None, None, None)
        self._tmp.cleanup()

    def test_pairing_code_cookie_and_reset(self):
        config = capture_auth.ensure_config()
        self.assertRegex(config["pairing_code"], r"^[A-Z2-9]{4}-[A-Z2-9]{4}-[A-Z2-9]{4}$")
        self.assertEqual(capture_auth.ensure_config()["pairing_code"], config["pairing_code"])
        self.assertEqual(stat.S_IMODE(self.config.stat().st_mode), 0o600)
        self.assertTrue(capture_auth.verify_pairing_code(config["pairing_code"].lower()))
        self.assertFalse(capture_auth.verify_pairing_code("wrong"))
        cookie = capture_auth.make_session_cookie(now=1000)
        self.assertTrue(capture_auth.verify_session_cookie(cookie, now=1001))
        self.assertFalse(
            capture_auth.verify_session_cookie(cookie, now=1000 + capture_auth.SESSION_SECONDS)
        )
        old_code = config["pairing_code"]
        capture_auth.reset_config()
        self.assertFalse(capture_auth.verify_pairing_code(old_code))
        self.assertFalse(capture_auth.verify_session_cookie(cookie, now=1001))


class UploadStoreTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.db = Path(self._tmp.name) / "mistakes.db"
        self.uploads = Path(self._tmp.name) / "uploads"
        self._env = isolated_extra_env(upload_dir=self.uploads)
        self._env.__enter__()

    def tearDown(self):
        self._env.__exit__(None, None, None)
        self._tmp.cleanup()

    def test_upload_lifecycle(self):
        upload_id = store.save_upload(
            "Child A", "2026/12/photo.jpg", "image/jpeg", 123, "abc", db_path=self.db
        )
        upload = store.get_upload(upload_id, db_path=self.db)
        self.assertEqual(upload["student_name"], "Child A")
        self.assertEqual(upload["status"], "pending")
        self.assertEqual(upload["file_size"], 123)
        rows = store.list_uploads(student="Child A", db_path=self.db)
        self.assertEqual([row["id"] for row in rows], [upload_id])
        self.assertTrue(store.claim_upload(upload_id, db_path=self.db))
        self.assertFalse(store.claim_upload(upload_id, db_path=self.db))
        self.assertEqual(store.get_upload(upload_id, db_path=self.db)["status"], "processing")
        mistake_id = store.save_worksheet(
            "Test sheet", example_body(), student="Child A", db_path=self.db,
        )
        store.complete_upload(upload_id, mistake_id, model="vision-test", db_path=self.db)
        upload = store.get_upload(upload_id, db_path=self.db)
        self.assertEqual(upload["status"], "done")
        self.assertEqual(upload["mistake_id"], mistake_id)
        store.fail_upload(upload_id, "model could not read the photo", db_path=self.db)
        upload = store.get_upload(upload_id, db_path=self.db)
        self.assertEqual(upload["status"], "failed")
        self.assertIn("could not read", upload["error_text"])


class VisionGeneratorTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._env = isolated_extra_env(
            vision_config=Path(self._tmp.name) / "vision.json",
        )
        self._env.__enter__()
        self.image = Path(self._tmp.name) / "photo.jpg"
        self.image.write_bytes(TINY_JPEG)

    def tearDown(self):
        self._env.__exit__(None, None, None)
        self._tmp.cleanup()

    def test_generate_review_uses_image_and_adds_adult_check(self):
        with FakeLLM(response_content=vision_content()) as fake:
            with mock.patch.dict(os.environ, {
                "SG_MISTAKE_VISION_BASE_URL": fake.base_url,
                "SG_MISTAKE_VISION_MODEL": "fake-vision",
                "SG_MISTAKE_VISION_API_KEY": "test-key",
            }):
                result = vision_generator.generate_review(
                    image_path=str(self.image), mime="image/jpeg",
                )
        self.assertEqual(result["title"], "Rate: pages printed in one minute")
        self.assertEqual(result["model"], "fake-vision")
        self.assertIn('class="check"', result["body_html"])
        self.assertIn("generated automatically", result["body_html"])
        request = fake.requests[0]
        content = request["payload"]["messages"][1]["content"]
        self.assertEqual(content[1]["type"], "image_url")
        self.assertTrue(content[1]["image_url"]["url"].startswith("data:image/jpeg;base64,"))
        self.assertIn("===== SKILL.md =====", content[0]["text"])

    def test_generate_review_requires_configuration(self):
        with self.assertRaises(vision_generator.VisionError):
            vision_generator.generate_review(image_path=str(self.image))


class UploadProcessorTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.db = Path(self._tmp.name) / "mistakes.db"
        self.uploads = Path(self._tmp.name) / "uploads"
        self._env = isolated_extra_env(
            vision_config=Path(self._tmp.name) / "vision.json",
            upload_dir=self.uploads,
        )
        self._env.__enter__()

    def tearDown(self):
        self._env.__exit__(None, None, None)
        self._tmp.cleanup()

    def test_process_upload_saves_worksheet_and_links_it(self):
        relative = Path("2026/12/photo.jpg")
        path = self.uploads / relative
        path.parent.mkdir(parents=True)
        path.write_bytes(TINY_JPEG)
        upload_id = store.save_upload(
            "Child A", str(relative), "image/jpeg", len(TINY_JPEG),
            hashlib.sha256(TINY_JPEG).hexdigest(), db_path=self.db,
        )
        with FakeLLM(response_content=vision_content()) as fake:
            with mock.patch.dict(os.environ, {
                "SG_MISTAKE_VISION_BASE_URL": fake.base_url,
                "SG_MISTAKE_VISION_MODEL": "fake-vision",
                "SG_MISTAKE_VISION_API_KEY": "test-key",
            }):
                result = upload_processor.process_upload(upload_id, db_path=self.db)
        self.assertEqual(result["status"], "done")
        self.assertIsNotNone(result["mistake_id"])
        mistake = store.get_mistake(result["mistake_id"], db_path=self.db)
        self.assertEqual(mistake["student_name"], "Child A")
        self.assertEqual(mistake["title"], "Rate: pages printed in one minute")


class CaptureServerTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.db = Path(self._tmp.name) / "mistakes.db"
        self.uploads = Path(self._tmp.name) / "uploads"
        self._env = isolated_extra_env(
            capture_config=Path(self._tmp.name) / "capture.json",
            vision_config=Path(self._tmp.name) / "vision.json",
            upload_dir=self.uploads,
        )
        self._env.__enter__()
        capture_auth.ensure_config()
        self.server = capture_server.create_server(db_path=self.db, host="127.0.0.1", port=0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.port = self.server.server_address[1]

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)
        self._env.__exit__(None, None, None)
        self._tmp.cleanup()

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        data = response.read()
        result = (response.status, dict(response.getheaders()), data)
        connection.close()
        return result

    def paired_cookie(self):
        code = capture_auth.ensure_config()["pairing_code"]
        body = "pairing_code=" + code
        status, headers, _ = self.request(
            "POST", "/pair", body=body,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        self.assertEqual(status, 303)
        return headers["Set-Cookie"].split(";", 1)[0]

    def test_pairing_and_camera_upload(self):
        status, headers, page = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("配对码", page.decode())
        self.assertNotIn('capture="environment"', page.decode())
        status, headers, page = self.request(
            "POST", "/pair", body="pairing_code=nope",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        self.assertEqual(status, 401)
        cookie = self.paired_cookie()
        status, _, page = self.request("GET", "/", headers={"Cookie": cookie})
        self.assertEqual(status, 200)
        self.assertIn('capture="environment"', page.decode())
        self.assertIn('id="camera-input"', page.decode())
        status, _, _ = self.request(
            "POST", "/api/upload?student=Child%20A", body=TINY_JPEG,
            headers={"Content-Type": "image/jpeg", "X-Capture-Upload": "1"},
        )
        self.assertEqual(status, 401)
        status, _, body = self.request(
            "POST", "/api/upload?student=Child%20A", body=TINY_JPEG,
            headers={
                "Content-Type": "image/jpeg",
                "X-Capture-Upload": "1",
                "Cookie": cookie,
            },
        )
        self.assertEqual(status, 200)
        upload = json.loads(body.decode())
        self.assertTrue(upload["ok"])
        self.assertFalse(upload["auto_processing"])
        row = store.get_upload(upload["upload_id"], db_path=self.db)
        self.assertEqual(row["status"], "pending")
        self.assertEqual(row["student_name"], "Child A")
        path = store.upload_file_path(row)
        self.assertTrue(path.is_file())
        self.assertEqual(path.read_bytes(), TINY_JPEG)

    def test_rejects_non_image_upload(self):
        cookie = self.paired_cookie()
        status, _, _ = self.request(
            "POST", "/api/upload?student=Child%20A", body=b"<html>not an image</html>",
            headers={"Content-Type": "text/html", "X-Capture-Upload": "1", "Cookie": cookie},
        )
        self.assertEqual(status, 415)
        self.assertEqual(store.list_uploads(db_path=self.db), [])

    def test_auto_generates_review_when_vision_is_configured(self):
        with FakeLLM(response_content=vision_content()) as fake:
            with mock.patch.dict(os.environ, {
                "SG_MISTAKE_VISION_BASE_URL": fake.base_url,
                "SG_MISTAKE_VISION_MODEL": "fake-vision",
                "SG_MISTAKE_VISION_API_KEY": "test-key",
            }):
                cookie = self.paired_cookie()
                status, _, body = self.request(
                    "POST", "/api/upload?student=Child%20A", body=TINY_JPEG,
                    headers={
                        "Content-Type": "image/jpeg",
                        "X-Capture-Upload": "1",
                        "Cookie": cookie,
                    },
                )
                self.assertEqual(status, 200)
                upload_id = json.loads(body.decode())["upload_id"]
                deadline = time.time() + 10
                row = store.get_upload(upload_id, db_path=self.db)
                while row and row["status"] in ("pending", "processing") and time.time() < deadline:
                    time.sleep(0.1)
                    row = store.get_upload(upload_id, db_path=self.db)
                self.assertEqual(row["status"], "done", row.get("error_text"))
                self.assertIsNotNone(row["mistake_id"])
                self.assertEqual(store.get_mistake(row["mistake_id"], db_path=self.db)["student_name"], "Child A")


class MainServerUploadTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.db = Path(self._tmp.name) / "mistakes.db"
        self.uploads = Path(self._tmp.name) / "uploads"
        self._env = isolated_extra_env(
            capture_config=Path(self._tmp.name) / "capture.json",
            vision_config=Path(self._tmp.name) / "vision.json",
            upload_dir=self.uploads,
        )
        self._env.__enter__()
        self.server = study_app.create_server(db_path=self.db, host="127.0.0.1", port=0)
        self.server.RequestHandlerClass.log_message = lambda *args, **kwargs: None
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.port = self.server.server_address[1]

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)
        self._env.__exit__(None, None, None)
        self._tmp.cleanup()

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        data = response.read()
        result = (response.status, dict(response.getheaders()), data)
        connection.close()
        return result

    def test_manual_generate_endpoint_and_upload_image_route(self):
        relative = Path("2026/12/photo.jpg")
        path = self.uploads / relative
        path.parent.mkdir(parents=True)
        path.write_bytes(TINY_JPEG)
        upload_id = store.save_upload(
            "Child A", str(relative), "image/jpeg", len(TINY_JPEG),
            hashlib.sha256(TINY_JPEG).hexdigest(), db_path=self.db,
        )
        with FakeLLM(response_content=vision_content()) as fake:
            with mock.patch.dict(os.environ, {
                "SG_MISTAKE_VISION_BASE_URL": fake.base_url,
                "SG_MISTAKE_VISION_MODEL": "fake-vision",
                "SG_MISTAKE_VISION_API_KEY": "test-key",
            }):
                status, _, body = self.request(
                    "POST", "/api/uploads/%d/generate" % upload_id, body=b"{}",
                    headers={"Content-Type": "application/json"},
                )
        self.assertEqual(status, 200, body.decode())
        result = json.loads(body.decode())
        self.assertTrue(result["ok"])
        upload = store.get_upload(upload_id, db_path=self.db)
        self.assertEqual(upload["status"], "done")
        self.assertEqual(upload["mistake_id"], result["mistake_id"])
        status, headers, image = self.request("GET", "/upload-image/%d" % upload_id)
        self.assertEqual(status, 200)
        self.assertEqual(image, TINY_JPEG)
        self.assertEqual(headers.get("Content-Type"), "image/jpeg")
