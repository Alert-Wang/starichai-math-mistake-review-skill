#!/usr/bin/env python3
"""Small phone-facing server for taking and uploading one maths-mistake photo.

It is deliberately separate from study_app.py so a Cloudflare Tunnel can expose
this capture page without exposing the local dashboard. A pairing code is
required; every upload is stored in SQLite and the original file is saved under
the local uploads directory.
"""

import argparse
import datetime as _dt
import hashlib
import html
import json
import os
import re
import secrets
import sys
import threading
import time
import traceback
import urllib.parse
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent
ASSETS = SKILL_DIR / "assets"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import capture_auth  # noqa: E402
import mistake_store as store  # noqa: E402
import upload_processor  # noqa: E402
import vision_generator  # noqa: E402


MAX_UPLOAD_BYTES = 15 * 1024 * 1024
MAX_FORM_BYTES = 4096
PAIRING_FAILURE_LIMIT = 8
PAIRING_FAILURE_WINDOW = 10 * 60
PAIRING_BLOCK_SECONDS = 10 * 60
IMAGE_TYPES = {
    b"\xff\xd8\xff": ("image/jpeg", "jpg"),
    b"\x89PNG\r\n\x1a\n": ("image/png", "png"),
}


class PairingLimiter:
    def __init__(self):
        self._lock = threading.Lock()
        self._failures = {}
        self._blocked_until = {}

    def blocked_seconds(self, ip):
        with self._lock:
            remaining = self._blocked_until.get(ip, 0) - time.time()
            return max(0, int(remaining))

    def record_failure(self, ip):
        with self._lock:
            now = time.time()
            recent = [stamp for stamp in self._failures.get(ip, []) if now - stamp < PAIRING_FAILURE_WINDOW]
            recent.append(now)
            self._failures[ip] = recent
            if len(recent) >= PAIRING_FAILURE_LIMIT:
                self._blocked_until[ip] = now + PAIRING_BLOCK_SECONDS
                self._failures[ip] = []

    def clear(self, ip):
        with self._lock:
            self._failures.pop(ip, None)
            self._blocked_until.pop(ip, None)


def _detect_image(body):
    for prefix, result in IMAGE_TYPES.items():
        if body.startswith(prefix):
            return result
    if len(body) >= 12 and body[:4] == b"RIFF" and body[8:12] == b"WEBP":
        return ("image/webp", "webp")
    return None


def _atomic_write(path, data):
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("xb") as handle:
        handle.write(data)
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    tmp.replace(path)


def _student_options(students):
    return "".join(
        '<option value="%s">%s</option>'
        % (html.escape(student["name"], quote=True), html.escape(student["name"]))
        for student in students
    )


def _render(template_name, replacements):
    page = (ASSETS / template_name).read_text(encoding="utf-8")
    for key, value in replacements.items():
        page = page.replace("{{" + key + "}}", value)
    return page


def render_pair_page(error=""):
    return _render("capture_pair.html", {"ERROR": error})


def render_capture_page(db_path=None):
    students = store.list_students(db_path=db_path)
    return _render("capture.html", {"STUDENT_OPTIONS": _student_options(students)})


def _cookie_value(header, name):
    if not header:
        return None
    jar = cookies.SimpleCookie()
    try:
        jar.load(header)
    except cookies.CookieError:
        return None
    morsel = jar.get(name)
    return morsel.value if morsel else None


def _is_secure_request(headers):
    return (
        (headers.get("X-Forwarded-Proto") or "").lower() == "https"
        or (headers.get("X-Forwarded-Ssl") or "").lower() == "on"
    )


def _client_ip(handler):
    for header in ("CF-Connecting-IP", "X-Forwarded-For"):
        value = handler.headers.get(header)
        if value:
            return value.split(",", 1)[0].strip()
    return handler.client_address[0] if handler.client_address else "unknown"


def _lan_ip():
    import socket

    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("8.8.8.8", 80))
        address = sock.getsockname()[0]
        sock.close()
        return address
    except OSError:
        return None


class _Handler(BaseHTTPRequestHandler):
    server_version = "SgMathCapture/1.0"
    protocol_version = "HTTP/1.1"
    limiter = PairingLimiter()

    def log_message(self, fmt, *args):
        # Keep aliases and pairing activity out of routine request logs.
        return

    def _send(self, status, body, content_type, headers=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _html(self, page, status=200, headers=None):
        extra = {
            "Content-Security-Policy": (
                "default-src 'self'; img-src 'self' blob: data:; "
                "style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
                "connect-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
            )
        }
        extra.update(headers or {})
        self._send(status, page.encode("utf-8"), "text/html; charset=utf-8", extra)

    def _json(self, data, status=200):
        self._send(
            status,
            json.dumps(data, ensure_ascii=False).encode("utf-8"),
            "application/json; charset=utf-8",
        )

    def _authenticated(self):
        value = _cookie_value(self.headers.get("Cookie"), capture_auth.SESSION_COOKIE)
        return capture_auth.verify_session_cookie(value)

    def _read_body(self, limit):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except (TypeError, ValueError):
            return None
        if length <= 0 or length > limit:
            return None
        try:
            return self.rfile.read(length)
        except OSError:
            return None

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        try:
            self._handle_get()
        except Exception:
            traceback.print_exc()
            self._send(500, b"Internal server error", "text/plain; charset=utf-8")

    def _handle_get(self):
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path or "/"
        if path == "/healthz":
            self._json({"ok": True, "service": "capture"})
            return
        if path == "/favicon.ico":
            self._send(204, b"", "image/x-icon")
            return
        if path in ("/", "/capture"):
            if self._authenticated():
                self._html(render_capture_page(self.db_path))
            else:
                self._html(render_pair_page())
            return
        self._send(404, b"Not found", "text/plain; charset=utf-8")

    def do_POST(self):
        try:
            self._handle_post()
        except Exception:
            traceback.print_exc()
            try:
                self._json({"ok": False, "error": "internal server error"}, status=500)
            except Exception:
                pass

    def _handle_post(self):
        parsed = urllib.parse.urlsplit(self.path)
        if parsed.path == "/pair":
            self._handle_pair()
            return
        if parsed.path == "/logout":
            self._handle_logout()
            return
        if parsed.path == "/api/upload":
            self._handle_upload(parsed)
            return
        self._send(404, b"Not found", "text/plain; charset=utf-8")

    def _handle_pair(self):
        ip = _client_ip(self)
        remaining = self.limiter.blocked_seconds(ip)
        if remaining:
            self._html(
                render_pair_page("尝试次数太多，请 %d 分钟后再试。" % max(1, (remaining + 59) // 60)),
                status=429,
                headers={"Retry-After": str(remaining)},
            )
            return
        raw = self._read_body(MAX_FORM_BYTES)
        if raw is None:
            self._html(render_pair_page("无效的配对请求。"), status=400)
            return
        form = urllib.parse.parse_qs(raw.decode("utf-8", "replace"), keep_blank_values=True)
        code = (form.get("pairing_code") or [""])[0]
        if not capture_auth.verify_pairing_code(code):
            self.limiter.record_failure(ip)
            self._html(render_pair_page("配对码不正确，请再检查一次。"), status=401)
            return
        self.limiter.clear(ip)
        value = capture_auth.make_session_cookie()
        cookie = "%s=%s; Path=/; HttpOnly; SameSite=Lax; Max-Age=%d" % (
            capture_auth.SESSION_COOKIE, value, capture_auth.SESSION_SECONDS,
        )
        if _is_secure_request(self.headers):
            cookie += "; Secure"
        self.send_response(303)
        self.send_header("Location", "/")
        self.send_header("Set-Cookie", cookie)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _handle_logout(self):
        cookie = "%s=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0" % capture_auth.SESSION_COOKIE
        self.send_response(303)
        self.send_header("Location", "/")
        self.send_header("Set-Cookie", cookie)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _handle_upload(self, parsed):
        if not self._authenticated():
            self._json({"ok": False, "error": "手机尚未配对，请重新输入配对码。"}, status=401)
            return
        if self.headers.get("X-Capture-Upload") != "1":
            self._json({"ok": False, "error": "无效的上传请求。"}, status=403)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except (TypeError, ValueError):
            length = 0
        if length <= 0:
            self._json({"ok": False, "error": "没有收到照片。"}, status=400)
            return
        if length > MAX_UPLOAD_BYTES:
            self._json({"ok": False, "error": "照片太大，请重新拍一张。"}, status=413)
            return
        length_header = str(length)
        if self.headers.get("Content-Length") != length_header:
            self._json({"ok": False, "error": "上传长度不正确。"}, status=400)
            return
        body = self.rfile.read(length)
        detected = _detect_image(body)
        if not detected:
            self._json(
                {"ok": False, "error": "只支持 JPEG、PNG 或 WebP 图片。"},
                status=415,
            )
            return
        mime, extension = detected
        query = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
        student = (query.get("student") or [""])[0].strip()
        if not student or len(student) > 60 or any(ord(ch) < 32 for ch in student):
            self._json({"ok": False, "error": "请选择或填写一个学生代号。"}, status=400)
            return
        upload_root = store.uploads_dir()
        now = _dt.datetime.now()
        relative = Path("%04d" % now.year) / ("%02d" % now.month) / (
            secrets.token_hex(16) + "." + extension
        )
        absolute = upload_root / relative
        try:
            absolute.parent.mkdir(parents=True, exist_ok=True)
            os.chmod(absolute.parent, 0o700)
            _atomic_write(absolute, body)
        except OSError:
            traceback.print_exc()
            self._json({"ok": False, "error": "服务器无法保存照片。"}, status=500)
            return
        try:
            upload_id = store.save_upload(
                student=student,
                image_path=str(relative).replace(os.sep, "/"),
                mime=mime,
                file_size=len(body),
                sha256=hashlib.sha256(body).hexdigest(),
                db_path=self.db_path,
            )
        except Exception:
            try:
                absolute.unlink()
            except OSError:
                pass
            traceback.print_exc()
            self._json({"ok": False, "error": "服务器无法记录这张照片。"}, status=500)
            return
        auto_processing = vision_generator.load_config().get("configured", False)
        if auto_processing:
            threading.Thread(
                target=_process_in_background,
                args=(upload_id, self.db_path),
                daemon=True,
            ).start()
        self._json({
            "ok": True,
            "upload_id": upload_id,
            "student": student,
            "status": "pending",
            "auto_processing": bool(auto_processing),
        })


def _process_in_background(upload_id, db_path):
    try:
        upload_processor.process_upload(upload_id, db_path=db_path)
    except Exception:
        # upload_processor already records the failure on the upload row.
        return


def make_handler(db_path=None):
    db = str(store._db_path(db_path))

    class Handler(_Handler):
        pass

    Handler.db_path = db
    return Handler


def create_server(db_path=None, host="127.0.0.1", port=8766):
    server = ThreadingHTTPServer((host, port), make_handler(db_path))
    server.daemon_threads = True
    return server


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Serve the phone capture page (pairing code required).",
    )
    parser.add_argument("--db", help="SQLite path (default: SG_MISTAKE_DB or ~/.sg-math-mistake-review/mistakes.db)")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (use 0.0.0.0 for LAN access)")
    parser.add_argument("--port", type=int, default=8766, help="Port (default: 8766)")
    args = parser.parse_args(argv)

    capture_auth.ensure_config()
    store.uploads_dir().mkdir(parents=True, exist_ok=True)
    server = create_server(db_path=args.db, host=args.host, port=args.port)
    host, port = server.server_address[:2]
    shown_host = "127.0.0.1" if host in ("0.0.0.0", "::") else host
    print("Phone capture: http://%s:%s/" % (shown_host, port))
    lan = _lan_ip() if host in ("0.0.0.0", "::") else None
    if lan:
        print("LAN phone URL: http://%s:%s/" % (lan, port))
    config = capture_auth.ensure_config()
    print("Pairing code: %s" % config["pairing_code"])
    print("Dashboard stays local at http://127.0.0.1:8765/ in another terminal.")
    print("Only tunnel this capture port to Cloudflare; do not expose port 8765.")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
