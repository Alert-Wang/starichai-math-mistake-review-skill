#!/usr/bin/env python3
"""Pairing code and signed cookies for the phone capture server.

The mobile server is intentionally small and unprivileged: it only accepts a
photo upload, and every route except the pairing form requires a device cookie.
The pairing code and signing secret live in a local file (mode 0600).
"""

import hashlib
import hmac
import json
import os
import secrets
import time
from pathlib import Path


CONFIG_ENV = "SG_MISTAKE_CAPTURE_CONFIG"
DEFAULT_FILENAME = "capture.json"
PAIRING_CODE_LENGTH = 12
PAIRING_GROUPS = 4
SESSION_COOKIE = "sg_capture_session"
SESSION_SECONDS = 90 * 24 * 60 * 60
ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def config_path():
    configured = os.environ.get(CONFIG_ENV)
    if configured:
        return Path(configured).expanduser().resolve()
    return (Path.home() / ".sg-math-mistake-review" / DEFAULT_FILENAME).resolve()


def _read_file():
    path = config_path()
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_file(data):
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    tmp.replace(path)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def _new_pairing_code():
    body = "".join(secrets.choice(ALPHABET) for _ in range(PAIRING_CODE_LENGTH))
    return "-".join(
        body[index:index + PAIRING_GROUPS]
        for index in range(0, len(body), PAIRING_GROUPS)
    )


def normalize_pairing_code(value):
    return "".join(ch for ch in str(value or "").upper() if ch.isalnum())


def ensure_config():
    """Create or return the local pairing config without exposing the secret."""
    path = config_path()
    data = _read_file()
    changed = False
    if not normalize_pairing_code(data.get("pairing_code")):
        data["pairing_code"] = _new_pairing_code()
        changed = True
    if not data.get("cookie_secret"):
        data["cookie_secret"] = secrets.token_urlsafe(32)
        changed = True
    if changed:
        _write_file(data)
    return {
        "pairing_code": data["pairing_code"],
        "cookie_secret": data["cookie_secret"],
        "config_path": str(path),
    }


def reset_config():
    """Issue a new code and invalidate every previously paired device."""
    data = {
        "pairing_code": _new_pairing_code(),
        "cookie_secret": secrets.token_urlsafe(32),
    }
    _write_file(data)
    return {
        "pairing_code": data["pairing_code"],
        "cookie_secret": data["cookie_secret"],
        "config_path": str(config_path()),
    }


def verify_pairing_code(candidate):
    expected = normalize_pairing_code(ensure_config()["pairing_code"])
    actual = normalize_pairing_code(candidate)
    if not expected or not actual:
        return False
    return hmac.compare_digest(expected, actual)


def _sign(secret, value):
    return hmac.new(
        str(secret).encode("utf-8"),
        str(value).encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def make_session_cookie(now=None):
    config = ensure_config()
    expires = int(now if now is not None else time.time()) + SESSION_SECONDS
    signature = _sign(config["cookie_secret"], expires)
    return "%d.%s" % (expires, signature)


def verify_session_cookie(value, now=None):
    if not value or "." not in value:
        return False
    expires_text, signature = value.split(".", 1)
    try:
        expires = int(expires_text)
    except ValueError:
        return False
    current = int(now if now is not None else time.time())
    if expires <= current:
        return False
    expected = _sign(ensure_config()["cookie_secret"], expires)
    return hmac.compare_digest(expected, signature)


if __name__ == "__main__":
    print(json.dumps({
        "config_path": ensure_config()["config_path"],
        "pairing_code": ensure_config()["pairing_code"],
    }, ensure_ascii=False, indent=2))
