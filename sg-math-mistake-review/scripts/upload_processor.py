#!/usr/bin/env python3
"""Turn one stored phone upload into a draft review sheet via the vision model."""

import sys
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import mistake_store as store  # noqa: E402
import vision_generator  # noqa: E402


def _level_hint(student, db_path):
    for mistake in store.list_mistakes(student=student, db_path=db_path):
        level = (mistake.get("level") or "").strip()
        track = (mistake.get("track") or "").strip()
        label = " ".join(part for part in (level, track) if part)
        if label:
            return label
    return ""


def process_upload(upload_id, db_path=None, config=None, timeout=None):
    """Generate a draft review sheet for pending/failed upload and return the upload row."""
    upload = store.get_upload(upload_id, db_path=db_path)
    if not upload:
        raise ValueError("upload %s not found" % upload_id)
    config = config or vision_generator.load_config()
    if not config.get("configured"):
        raise vision_generator.VisionError(
            "视觉模型未配置。请在「手机上传」页填写视觉模型的 Base URL、模型名和 API key。"
        )
    if upload.get("status") == "done" and upload.get("mistake_id"):
        return upload
    if not store.claim_upload(upload_id, db_path=db_path):
        raise ValueError("这张照片正在生成中，或已经生成完成。")
    image_path = store.upload_file_path(upload)
    try:
        result = vision_generator.generate_review(
            image_path=image_path,
            mime=upload.get("mime") or "image/jpeg",
            level_hint=_level_hint(upload["student_name"], db_path),
            config=config,
            timeout=timeout,
        )
        mistake_id = store.save_worksheet(
            result["title"],
            result["body_html"],
            student=upload["student_name"],
            db_path=db_path,
        )
        store.complete_upload(
            upload_id, mistake_id, model=result.get("model") or config.get("model") or "",
            db_path=db_path,
        )
    except Exception as exc:
        store.fail_upload(
            upload_id, str(exc), model=config.get("model") or "", db_path=db_path,
        )
        raise
    return store.get_upload(upload_id, db_path=db_path)
