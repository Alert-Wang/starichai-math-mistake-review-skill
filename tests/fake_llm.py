"""Small in-process OpenAI-compatible fake server for tests."""

import contextlib
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


LLM_ENV_KEYS = (
    "SG_MISTAKE_LLM_CONFIG",
    "SG_MISTAKE_LLM_API_KEY",
    "DEEPSEEK_API_KEY",
    "SG_MISTAKE_LLM_BASE_URL",
    "SG_MISTAKE_LLM_MODEL",
    "SG_MISTAKE_LLM_TIMEOUT",
)

EXTRA_ENV_KEYS = (
    "SG_MISTAKE_DB",
    "SG_MISTAKE_CAPTURE_CONFIG",
    "SG_MISTAKE_CAPTURE_PORT",
    "SG_MISTAKE_UPLOAD_DIR",
    "SG_MISTAKE_VISION_CONFIG",
    "SG_MISTAKE_VISION_BASE_URL",
    "SG_MISTAKE_VISION_MODEL",
    "SG_MISTAKE_VISION_API_KEY",
    "SG_MISTAKE_VISION_TIMEOUT",
    "SG_MISTAKE_VISION_SLIM_REFS",
)


@contextlib.contextmanager
def isolated_llm_env(config_path, **values):
    old = {key: os.environ.get(key) for key in LLM_ENV_KEYS}
    for key in LLM_ENV_KEYS:
        os.environ.pop(key, None)
    os.environ["SG_MISTAKE_LLM_CONFIG"] = str(config_path)
    for key, value in values.items():
        os.environ[key] = str(value)
    try:
        yield
    finally:
        for key, value in old.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


@contextlib.contextmanager
def isolated_extra_env(capture_config=None, vision_config=None, upload_dir=None, **values):
    old = {key: os.environ.get(key) for key in EXTRA_ENV_KEYS}
    for key in EXTRA_ENV_KEYS:
        os.environ.pop(key, None)
    if capture_config:
        os.environ["SG_MISTAKE_CAPTURE_CONFIG"] = str(capture_config)
    if vision_config:
        os.environ["SG_MISTAKE_VISION_CONFIG"] = str(vision_config)
    if upload_dir:
        os.environ["SG_MISTAKE_UPLOAD_DIR"] = str(upload_dir)
    for key, value in values.items():
        os.environ[key] = str(value)
    try:
        yield
    finally:
        for key, value in old.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def sample_paper():
    return {
        "title": "Fractions and percentages: targeted practice",
        "instructions": "Show all your working clearly.",
        "questions": [
            {
                "skill": "fraction of a remainder",
                "topic": "Fractions",
                "marks": 4,
                "question": "A shop had some pens. It sold half on Monday and half of the rest on Tuesday. It had 12 left. How many pens were there at first?",
                "answer": "48",
                "explanation": "After Tuesday, one quarter of the total is 12, so the total is 48.",
            },
            {
                "skill": "successive percentage",
                "topic": "Percentage",
                "marks": 3,
                "question": "A bag costs $80. Its price is reduced by 10%, then by a further 10% off the sale price. Find the final price.",
                "answer": "$64.80",
                "explanation": "Sale price = 80 × 0.9 = 72. Final price = 72 × 0.9 = 64.8.",
            },
        ],
    }


class FakeLLM:
    """Fake API server; records requests and returns a fixed JSON paper."""

    def __init__(self, paper=None, reject_json_mode=False, response_content=None):
        self.paper = paper if paper is not None else sample_paper()
        self.reject_json_mode = reject_json_mode
        self.response_content = response_content
        self.requests = []
        self.server = None
        self.thread = None
        self.base_url = ""

    def start(self):
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                return

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length)
                try:
                    payload = json.loads(raw.decode("utf-8"))
                except ValueError:
                    payload = {}
                outer.requests.append({
                    "path": self.path,
                    "headers": dict(self.headers),
                    "payload": payload,
                })
                if outer.reject_json_mode and "response_format" in payload:
                    body = json.dumps({"error": {"message": "response_format is not supported"}}).encode("utf-8")
                    self.send_response(400)
                else:
                    content = outer.response_content
                    if content is None:
                        content = json.dumps(outer.paper, ensure_ascii=False)
                    body = json.dumps({
                        "choices": [{
                            "finish_reason": "stop",
                            "message": {"role": "assistant", "content": content},
                        }],
                    }, ensure_ascii=False).encode("utf-8")
                    self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = "http://127.0.0.1:%d/v1" % self.server.server_address[1]
        return self

    def stop(self):
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()
            self.server = None
        if self.thread is not None:
            self.thread.join(timeout=3)
            self.thread = None

    def __enter__(self):
        return self.start()

    def __exit__(self, exc_type, exc, tb):
        self.stop()
