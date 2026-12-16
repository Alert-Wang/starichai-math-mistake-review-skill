#!/usr/bin/env python3
"""Local web dashboard for the Singapore maths mistake book.

Runs only on this computer (127.0.0.1 by default), uses the Python standard
library, and stores everything in the SQLite file managed by mistake_store.py.

    python3 scripts/study_app.py --open

Then open the printed local URL. Review sheets generated with
``build_worksheet.py --record-student "<alias>"`` appear in the book.
"""

import argparse
import datetime as _dt
import html
import json
import os
import re
import socket
import sys
import threading
import traceback
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
ASSETS = SKILL_DIR / "assets"
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import build_worksheet  # noqa: E402
import capture_auth  # noqa: E402
import mistake_store as store  # noqa: E402
import paper_generator  # noqa: E402
import upload_processor  # noqa: E402
import vision_generator  # noqa: E402

TIME_CHART_DAYS = 14
TIME_CHART_BAR_HEIGHT = 96
DEFAULT_CAPTURE_PORT = 8766


def _esc(value):
    return html.escape(str(value or ""), quote=True)


def _local_time(value):
    if not value:
        return ""
    try:
        parsed = _dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed.astimezone().strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return str(value)


def _local_date(value):
    if not value:
        return None
    try:
        parsed = _dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=_dt.timezone.utc)
    return parsed.astimezone().date()


def _lan_ip():
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("8.8.8.8", 80))
        address = sock.getsockname()[0]
        sock.close()
        return address
    except OSError:
        return None


def _capture_port():
    try:
        return int(os.environ.get("SG_MISTAKE_CAPTURE_PORT", DEFAULT_CAPTURE_PORT))
    except ValueError:
        return DEFAULT_CAPTURE_PORT


def _student_query(student):
    if not student:
        return ""
    return "?" + urllib.parse.urlencode({"student": student})


def _student_from_query(query, students):
    requested = urllib.parse.parse_qs(query, keep_blank_values=True).get("student", [""])[0]
    if not requested:
        return None
    names = {student["name"] for student in students}
    return requested if requested in names else None


def _brief_for_model(student, db_path):
    """Remove local paths and the generic prompt before sending a brief to a model."""
    brief = store.brief_markdown(student=student, db_path=db_path, limit=30)
    marker = "## Suggested prompt for the LLM"
    if marker in brief:
        brief = brief.split(marker, 1)[0].rstrip()
    kept = []
    for line in brief.splitlines():
        if line.startswith(("Generated:", "Student filter:", "Database:", "- Student:")):
            continue
        kept.append(line)
    return "\n".join(kept).strip()


def _paper_focus(summary):
    """Pick up to four focus skills; weakest first, then not reviewed."""
    skills = [item for item in summary.get("skills", []) if item.get("skill")]
    real = [item for item in skills if item["skill"] != "(not recorded)"]
    candidates = real or skills
    candidates = sorted(
        candidates,
        key=lambda item: (
            0 if item.get("needs_practice") else (1 if item.get("unreviewed") else 2),
            -int(item.get("needs_practice", 0)),
            -int(item.get("unreviewed", 0)),
            -int(item.get("total", 0)),
        ),
    )
    weak = [
        item for item in candidates
        if item.get("needs_practice") or item.get("unreviewed")
    ]
    chosen = (weak or candidates)[:4]
    focus = [
        {
            "skill": item.get("skill") or "Targeted mathematics",
            "topic": item.get("topic") or "",
            "needs_practice": int(item.get("needs_practice", 0)),
            "unreviewed": int(item.get("unreviewed", 0)),
            "total": int(item.get("total", 0)),
        }
        for item in chosen
    ]
    if focus:
        return focus
    for topic in sorted(
        summary.get("topics", []),
        key=lambda item: (
            -int(item.get("needs_practice", 0)),
            -int(item.get("unreviewed", 0)),
            -int(item.get("total", 0)),
        ),
    )[:4]:
        label = " → ".join(part for part in (topic.get("strand"), topic.get("topic")) if part)
        focus.append({
            "skill": label or "Targeted mathematics",
            "topic": topic.get("topic") or "",
            "needs_practice": int(topic.get("needs_practice", 0)),
            "unreviewed": int(topic.get("unreviewed", 0)),
            "total": int(topic.get("total", 0)),
        })
    return focus


def _common_level(mistakes):
    counts = {}
    first_seen = {}
    for index, item in enumerate(mistakes):
        key = ((item.get("level") or "").strip(), (item.get("track") or "").strip())
        if not key[0] and not key[1]:
            continue
        counts[key] = counts.get(key, 0) + 1
        first_seen.setdefault(key, index)
    if not counts:
        return "", ""
    level, track = max(counts, key=lambda key: (counts[key], -first_seen[key]))
    return level, track


def _paper_context(student, db_path):
    if not student:
        raise ValueError("请先在顶部选择一名学生。")
    mistakes = store.list_mistakes(student=student, db_path=db_path)
    if not mistakes:
        raise ValueError("这个学生还没有错题记录。")
    summary = store.get_summary(student=student, db_path=db_path)
    focus = _paper_focus(summary)
    if not focus:
        raise ValueError("还没有足够的考点信息来生成考卷。")
    level, track = _common_level(mistakes)
    return {
        "brief": _brief_for_model(student, db_path),
        "focus": focus,
        "level": level,
        "track": track,
        "source_mistake_ids": [item["id"] for item in mistakes],
    }


def _status_label(result):
    return {
        "got_it": "已掌握",
        "needs_practice": "待加强",
    }.get(result or "", "未复习")


def _status_class(result):
    return result if result in ("got_it", "needs_practice") else "new"


FRAC_RE = re.compile(r"\\frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}")
SUPERSCRIPT_RE = re.compile(r"\^\{?([0-9+\-=()n]+)\}?")
SUPERSCRIPT_MAP = str.maketrans(
    "0123456789+-=()n",
    "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿ",
)
SUBSCRIPT_RE = re.compile(r"_(?:\{([^{}]+)\}|([0-9A-Za-z]))")
SUBSCRIPT_MAP = str.maketrans(
    "0123456789+-=()aehklmnopstx",
    "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ₐₑₕₖₗₘₙₒₚₛₜₓ",
)
SUBSCRIPT_CHARS = set("0123456789+-=()aehklmnopstx")


def _plain_subscript(match):
    value = match.group(1) or match.group(2) or ""
    if all(char in SUBSCRIPT_CHARS for char in value):
        return value.translate(SUBSCRIPT_MAP)
    return value


def _plain_preview(text):
    """Make a compact card snippet readable without a maths renderer."""
    text = text or ""
    previous = None
    while previous != text:
        previous = text
        text = FRAC_RE.sub(lambda match: "%s/%s" % (match.group(1), match.group(2)), text)
    for source, target in (
        ("\\(", ""), ("\\)", ""), ("\\[", ""), ("\\]", ""),
        ("\\times", "×"), ("\\div", "÷"), ("\\cdot", "·"),
        ("\\leqslant", "≤"), ("\\geqslant", "≥"), ("\\le", "≤"), ("\\ge", "≥"),
        ("\\lt", "<"), ("\\gt", ">"), ("\\angle", "∠"), ("^\\circ", "°"),
        ("\\ldots", "…"), ("\\dots", "…"), ("\\sqrt", "√"),
        ("\\log", "log"), ("\\ln", "ln"), ("\\sin", "sin"), ("\\cos", "cos"), ("\\tan", "tan"),
        ("\\pi", "π"), ("\\theta", "θ"), ("\\alpha", "α"), ("\\beta", "β"),
        ("\\infty", "∞"), ("\\pm", "±"), ("\\neq", "≠"), ("\\ne", "≠"), ("\\approx", "≈"),
        ("\\rightarrow", "→"), ("\\Rightarrow", "⇒"), ("\\to", "→"), ("\\%", "%"),
    ):
        text = text.replace(source, target)
    text = re.sub(r"\\text\s*\{([^{}]*)\}", r"\1", text)
    text = re.sub(r"\\[A-Za-z]+", "", text)
    text = SUPERSCRIPT_RE.sub(
        lambda match: match.group(1).translate(SUPERSCRIPT_MAP),
        text,
    )
    text = SUBSCRIPT_RE.sub(_plain_subscript, text)
    return text.replace("{", "").replace("}", "")


def _stacked_bar(counts):
    total = counts.get("total", 0)
    if not total:
        return ""
    segments = []
    for css_class, key in (
        ("seg-got", "got_it"),
        ("seg-needs", "needs_practice"),
        ("seg-new", "unreviewed"),
    ):
        value = counts.get(key, 0)
        if value:
            segments.append(
                '<span class="%s" style="width:%.2f%%"></span>' % (css_class, value * 100.0 / total)
            )
    label = "已掌握 %d，待加强 %d，未复习 %d" % (
        counts.get("got_it", 0), counts.get("needs_practice", 0), counts.get("unreviewed", 0)
    )
    return '<div class="stacked-bar" role="img" aria-label="%s">%s</div>' % (_esc(label), "".join(segments))


def _render_stats(totals):
    cards = [
        ("stat-yellow", totals.get("total", 0), "错题总数"),
        ("stat-coral", totals.get("needs_practice", 0), "待加强"),
        ("stat-green", totals.get("got_it", 0), "已掌握"),
        ("stat-blue", totals.get("unreviewed", 0), "未复习"),
    ]
    return "\n".join(
        '<div class="stat-card %s"><span class="stat-num">%d</span><span class="stat-label">%s</span></div>'
        % (css_class, number, _esc(label))
        for css_class, number, label in cards
    )


def _time_chart_rows(mistakes, today=None, days=TIME_CHART_DAYS):
    today = today or _dt.datetime.now().astimezone().date()
    start = today - _dt.timedelta(days=days - 1)
    buckets = {}
    for item in mistakes or []:
        day = _local_date(item.get("created_at"))
        if day is None or day < start or day > today:
            continue
        bucket = buckets.setdefault(
            day, {"total": 0, "got_it": 0, "needs_practice": 0, "unreviewed": 0}
        )
        bucket["total"] += 1
        result = item.get("latest_result")
        if result in ("got_it", "needs_practice"):
            bucket[result] += 1
        else:
            bucket["unreviewed"] += 1
    rows = []
    for offset in range(days):
        day = start + _dt.timedelta(days=offset)
        counts = buckets.get(day) or {
            "total": 0, "got_it": 0, "needs_practice": 0, "unreviewed": 0,
        }
        rows.append({"date": day, "total": counts["total"], "got_it": counts["got_it"],
                     "needs_practice": counts["needs_practice"],
                     "unreviewed": counts["unreviewed"]})
    return rows


def _render_time_chart(mistakes, student=None, today=None):
    rows = _time_chart_rows(mistakes, today=today)
    window_total = sum(row["total"] for row in rows)
    max_total = max((row["total"] for row in rows), default=0)
    scope = _esc(student or "全部学生")
    subtitle = "最近 %d 天 · %s · 共 %d 道" % (TIME_CHART_DAYS, scope, window_total)
    legend = (
        '<div class="chart-legend" aria-hidden="true">'
        '<span><i class="chart-key chart-key-got"></i>已掌握</span>'
        '<span><i class="chart-key chart-key-needs"></i>待加强</span>'
        '<span><i class="chart-key chart-key-new"></i>未复习</span>'
        "</div>"
    )
    if not max_total:
        body = (
            '<p class="time-chart-empty">最近 %d 天还没有错题记录。生成复习单后，'
            "这里会显示每天的数量和复习状态。</p>" % TIME_CHART_DAYS
        )
    else:
        scale = TIME_CHART_BAR_HEIGHT / max_total
        columns = []
        for row in rows:
            day = row["date"]
            label = "%d/%d" % (day.month, day.day)
            segments = []
            active = []
            for key, name, css_class in (
                ("got_it", "已掌握", "chart-seg-got"),
                ("needs_practice", "待加强", "chart-seg-needs"),
                ("unreviewed", "未复习", "chart-seg-new"),
            ):
                count = row[key]
                if count:
                    segments.append(
                        '<span class="chart-seg %s" style="height:%.2fpx"></span>'
                        % (css_class, count * scale)
                    )
                    active.append("%s %d" % (name, count))
            detail = ("（%s）" % "，".join(active)) if active else ""
            tooltip = "%s：%d 道%s" % (day.isoformat(), row["total"], detail)
            bar = (
                '<div class="chart-bar">%s</div>' % "".join(segments)
                if row["total"] else ""
            )
            columns.append(
                '<div class="chart-col" title="%s" aria-label="%s">'
                '<div class="chart-bar-area">%s</div>'
                '<span class="chart-label">%s</span>'
                "</div>"
                % (_esc(tooltip), _esc(tooltip), bar, label)
            )
        aria_label = (
            "最近 %d 天错题时间分布，共 %d 道，单日最多 %d 道。"
            % (TIME_CHART_DAYS, window_total, max_total)
        )
        body = (
            '<div class="chart-bars" role="img" aria-label="%s">%s</div>'
            % (_esc(aria_label), "".join(columns))
        )
    return (
        '<section id="time-chart" class="time-chart" aria-labelledby="time-chart-title">'
        '<div class="time-chart-head"><div>'
        '<h2 class="time-chart-title" id="time-chart-title">错题时间分布</h2>'
        '<p class="time-chart-sub">%s</p>'
        "</div>%s</div>"
        "%s"
        "</section>"
    ) % (subtitle, legend if max_total else "", body)


def _render_topic_rows(rows, kind):
    if not rows:
        message = "还没有考点数据。" if kind == "skill" else "还没有主题数据。"
        return '<div class="empty-state">%s</div>' % _esc(message)
    cards = []
    for row in rows:
        if kind == "skill":
            name = row.get("skill") or "(未记录技能)"
        else:
            name = " → ".join(part for part in (row.get("strand"), row.get("topic")) if part) or "(未记录主题)"
        counts = {
            "total": row.get("total", 0),
            "got_it": row.get("got_it", 0),
            "needs_practice": row.get("needs_practice", 0),
            "unreviewed": row.get("unreviewed", 0),
        }
        if counts["needs_practice"]:
            badge = '<span class="topic-badge">%d 待加强</span>' % counts["needs_practice"]
        elif counts["unreviewed"]:
            badge = '<span class="topic-badge topic-badge-new">%d 未复习</span>' % counts["unreviewed"]
        else:
            badge = '<span class="topic-badge topic-badge-good">已掌握</span>'
        meta = [
            "共 %d" % counts["total"],
            "已掌握 %d" % counts["got_it"],
            "待加强 %d" % counts["needs_practice"],
            "未复习 %d" % counts["unreviewed"],
        ]
        if row.get("latest_activity"):
            meta.append("最近 " + _local_time(row["latest_activity"]))
        cards.append(
            """
            <div class="topic-card">
              <div class="topic-head">
                <span class="topic-name">%s</span>
                %s
              </div>
              %s
              <div class="topic-meta">%s</div>
            </div>
            """
            % (
                _esc(name),
                badge,
                _stacked_bar(counts),
                "".join("<span>%s</span>" % _esc(part) for part in meta),
            )
        )
    return "\n".join(cards)


def _empty_mistake_card():
    command = 'python3 "%s" --title "..." --body body.html --out-dir out --record-student "Student A"' % (
        SKILL_DIR / "scripts" / "build_worksheet.py"
    )
    return (
        '<div class="empty-state">'
        "还没有错题记录。<br>"
        "生成复习单时加上 <code>--record-student</code>，它就会自动出现在这里。"
        '<code class="env-command">%s</code>'
        "</div>" % _esc(command)
    )


def _render_mistake_cards(mistakes):
    if not mistakes:
        return _empty_mistake_card()
    cards = []
    for item in mistakes:
        result = item.get("latest_result")
        status_class = _status_class(result)
        status_label = _status_label(result)
        question = re.sub(r"\s+", " ", _plain_preview(item.get("question_text") or "")).strip()
        skill = re.sub(r"\s+", " ", _plain_preview(item.get("skill_tested") or "未记录")).strip()
        tags = []
        level = " · ".join(part for part in (item.get("level"), item.get("track")) if part)
        topic = " → ".join(part for part in (item.get("strand"), item.get("topic")) if part)
        if level:
            tags.append(level)
        if topic:
            tags.append(topic)
        tags = tags[:2]
        tags_html = "".join('<span class="mc-tag">%s</span>' % _esc(tag) for tag in tags)
        search_text = " ".join(
            str(value or "")
            for value in (
                item.get("title"), question, item.get("question_text"), item.get("skill_tested"),
                item.get("strand"), item.get("topic"), item.get("diagnosis_text"),
                item.get("student_name"),
            )
        ).lower()
        created_date = _local_time(item.get("created_at"))[:10]
        reviewed_date = (
            _local_time(item["latest_review_at"])[:10]
            if item.get("latest_review_at")
            else ""
        )
        review_note = (" · 复习 " + reviewed_date) if reviewed_date else ""
        marks_html = (
            '<span class="mc-marks">%s</span>' % _esc(item.get("marks"))
            if item.get("marks") else ""
        )
        cards.append(
            """
            <article class="mistake-card" data-status="%s" data-search="%s">
              <div class="mc-top">
                <span class="status-pill status-%s">%s</span>
                %s
              </div>
              <h3 class="mc-title"><a href="/mistake/%d">%s</a></h3>
              <div class="mc-tags">%s</div>
              <p class="mc-question">%s</p>
              <p class="mc-skill"><strong>考点：</strong>%s</p>
              <div class="mc-footer">
                <span class="mc-date">记录 %s%s</span>
                <a class="mc-open" href="/mistake/%d">打开 →</a>
              </div>
            </article>
            """
            % (
                _esc(status_class),
                _esc(search_text),
                _esc(status_class),
                _esc(status_label),
                marks_html,
                item["id"],
                _esc(item.get("title")),
                tags_html,
                _esc(question),
                _esc(skill),
                _esc(created_date),
                _esc(review_note),
                item["id"],
            )
        )
    return "\n".join(cards)


def _render_student_options(students, selected):
    options = ['<option value=""%s>全部学生</option>' % (" selected" if not selected else "")]
    for student in students:
        name = student["name"]
        options.append(
            '<option value="%s"%s>%s (%d)</option>'
            % (_esc(name), " selected" if selected == name else "", _esc(name), student.get("mistakes", 0))
        )
    return "".join(options)


UPLOAD_STATUS_LABELS = {
    "pending": "待处理",
    "processing": "生成中",
    "done": "已生成",
    "failed": "生成失败",
}


def _render_upload_rows(uploads, vision_ready):
    if not uploads:
        return (
            '<div class="upload-empty">'
            '<span class="upload-empty-icon" aria-hidden="true">'
            '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
            'stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M4 8h3l1.5-2h7L17 8h3v11H4z"/><circle cx="12" cy="13" r="3.2"/>'
            "</svg></span>"
            "<p>还没有照片</p>"
            "</div>"
        )
    rows = []
    for item in uploads:
        status = item.get("status") or "pending"
        status_label = UPLOAD_STATUS_LABELS.get(status, status)
        student = item.get("student_name") or "未分配"
        created = _local_time(item.get("created_at"))
        note = ""
        if status == "failed" and item.get("error_text"):
            error = str(item["error_text"])
            if len(error) > 260:
                error = error[:259] + "…"
            note = '<p class="upload-error">%s</p>' % _esc(error)
        elif status == "done":
            note = '<p class="upload-draft-note">AI 草稿，请先检查。</p>'
        elif status == "pending" and not vision_ready:
            note = '<p class="upload-note">配置视觉模型后生成</p>'
        action = ""
        if status == "done" and item.get("mistake_id"):
            action = '<a class="btn btn-ghost upload-action" href="/mistake/%d">检查复习单 →</a>' % int(item["mistake_id"])
        elif status == "processing":
            action = '<span class="upload-wait">生成中…</span>'
        elif status in ("pending", "failed"):
            disabled = "" if vision_ready else ' disabled title="请先配置视觉模型"'
            label = "重试生成" if status == "failed" else "生成复习单"
            action = (
                '<button type="button" class="btn btn-good upload-generate upload-action" '
                'data-upload-id="%d"%s>%s</button>'
                % (int(item["id"]), disabled, label)
            )
        elif item.get("mistake_id"):
            action = '<a class="btn btn-ghost upload-action" href="/mistake/%d">查看 →</a>' % int(item["mistake_id"])
        rows.append(
            """
            <article class="upload-card" data-status="%s" data-upload-id="%d">
              <a class="upload-thumb-link" href="/upload-image/%d" target="_blank" rel="noopener">
                <img class="upload-thumb" src="/upload-image/%d" alt="上传的错题照片" loading="lazy">
                <span class="status-pill upload-badge upload-status-%s">%s</span>
              </a>
              <div class="upload-card-body">
                <div class="upload-card-head">
                  <strong class="upload-student">%s</strong>
                  <span class="upload-meta">%s</span>
                </div>
                %s
                <div class="upload-actions">%s</div>
              </div>
            </article>
            """
            % (
                _esc(status),
                int(item["id"]),
                int(item["id"]),
                int(item["id"]),
                _esc(status),
                _esc(status_label),
                _esc(student),
                _esc(created),
                note,
                action,
            )
        )
    return "\n".join(rows)


def _render_vision_status_html(config):
    if config.get("configured"):
        local_note = (
            " (local endpoint)"
            if config.get("local_endpoint") and not config.get("api_key_set")
            else ""
        )
        return (
            '<span class="model-badge ok">已配置</span> '
            '<span class="model-summary">%s @ %s%s</span>'
            % (_esc(config.get("model")), _esc(config.get("base_url")), _esc(local_note))
        )
    return (
        '<span class="model-badge off">未配置</span> '
        '<span class="model-summary">照片会留在队列里等家长生成。</span>'
    )


def render_dashboard(db_path=None, student=None):
    students = store.list_students(db_path=db_path)
    if student and student not in {item["name"] for item in students}:
        student = None
    summary = store.get_summary(student=student, db_path=db_path)
    mistakes = store.list_mistakes(student=student, db_path=db_path)
    papers = store.list_papers(student=student, db_path=db_path)
    uploads = store.list_uploads(student=student, db_path=db_path)
    config = paper_generator.load_config()
    vision_config = vision_generator.load_config()
    vision_ready = bool(vision_config.get("configured"))
    total = int(summary["totals"].get("total", 0))
    generate_hint = ""
    if not student:
        generate_hint = "请先在顶部选择一名学生，再生成考卷。"
    elif total == 0:
        generate_hint = "这个学生还没有错题记录。"
    elif not config["configured"]:
        generate_hint = "请先在下方模型设置里配置 API key 或本地模型接口。"
    generate_ready = "true" if not generate_hint else "false"
    env_flags = []
    if config.get("env_api_key"):
        env_flags.append("API key")
    if config.get("env_base_url"):
        env_flags.append("Base URL")
    if config.get("env_model"):
        env_flags.append("模型")
    env_note = (
        '<p class="env-note">%s 来自环境变量，优先于此处保存的值。</p>'
        % _esc("、".join(env_flags))
    ) if env_flags else ""
    if config.get("env_api_key"):
        key_placeholder = "API key 已由环境变量提供"
    elif config.get("api_key_set"):
        key_placeholder = "API key 已保存；留空保持不变"
    else:
        key_placeholder = "输入 API key"
    vision_flags = []
    if vision_config.get("env_api_key"):
        vision_flags.append("API key")
    if vision_config.get("env_base_url"):
        vision_flags.append("Base URL")
    if vision_config.get("env_model"):
        vision_flags.append("模型")
    vision_env_note = (
        '<p class="env-note">%s 来自环境变量，优先于此处保存的值。</p>'
        % _esc("、".join(vision_flags))
    ) if vision_flags else ""
    if vision_config.get("env_api_key"):
        vision_key_placeholder = "API key 已由环境变量提供"
    elif vision_config.get("api_key_set"):
        vision_key_placeholder = "API key 已保存；留空保持不变"
    else:
        vision_key_placeholder = "输入 API key"
    try:
        capture_code = capture_auth.ensure_config().get("pairing_code") or ""
    except OSError:
        capture_code = ""
    capture_port = _capture_port()
    lan_ip = _lan_ip()
    capture_lan_url = (
        "http://%s:%d/" % (lan_ip, capture_port)
        if lan_ip else "http://<这台电脑的局域网 IP>:%d/" % capture_port
    )
    query = _student_query(student)
    template = (ASSETS / "dashboard.html").read_text(encoding="utf-8")
    css = (ASSETS / "memphis.css").read_text(encoding="utf-8") + "\n" + (
        ASSETS / "app.css"
    ).read_text(encoding="utf-8")
    values = {
        "STYLE": css,
        "STUDENT_OPTIONS": _render_student_options(students, student),
        "STUDENT_LABEL": _esc(student or "全部学生"),
        "GENERATED_AT": _esc(_local_time(summary["generated_at"])),
        "EXPORT_JSON_HREF": _esc("/export.json" + query),
        "EXPORT_MD_HREF": _esc("/export.md" + query),
        "STATS": _render_stats(summary["totals"]),
        "TIME_CHART": _render_time_chart(mistakes, student=student),
        "TOTAL_COUNT": str(summary["totals"].get("total", 0)),
        "MISTAKE_CARDS": _render_mistake_cards(mistakes),
        "SKILL_ROWS": _render_topic_rows(summary["skills"], "skill"),
        "TOPIC_ROWS": _render_topic_rows(summary["topics"], "topic"),
        "UPLOAD_COUNT": str(len(uploads)),
        "UPLOAD_ROWS": _render_upload_rows(uploads, vision_ready),
        "CAPTURE_PORT": str(capture_port),
        "CAPTURE_LAN_URL": _esc(capture_lan_url),
        "CAPTURE_CODE": _esc(capture_code),
        "CAPTURE_SERVER_PATH": _esc(str(SKILL_DIR / "scripts" / "capture_server.py")),
        "VISION_STATUS_HTML": _render_vision_status_html(vision_config),
        "VISION_BASE_URL": _esc(vision_config.get("base_url")),
        "VISION_MODEL": _esc(vision_config.get("model")),
        "VISION_KEY_PLACEHOLDER": _esc(vision_key_placeholder),
        "VISION_CONFIG_PATH": _esc(vision_config.get("config_path")),
        "VISION_ENV_NOTE": vision_env_note,
        "VISION_SETTINGS_OPEN": "",
        "DB_PATH": _esc(str(store._db_path(db_path))),
        "PAPER_COUNT": str(len(papers)),
        "PAPER_ROWS": _render_paper_rows(papers),
        "GENERATE_STUDENT": _esc(student or ""),
        "GENERATE_STUDENT_LABEL": _esc(
            ("当前学生：" + student) if student else "当前学生：全部学生（先在顶部选择具体学生）"
        ),
        "GENERATE_READY": generate_ready,
        "GENERATE_DISABLED": "" if generate_ready == "true" else "disabled",
        "GENERATE_HINT": _esc(generate_hint),
        "MODEL_STATUS_HTML": _model_status_html(config),
        "LLM_BASE_URL": _esc(config.get("base_url")),
        "LLM_MODEL": _esc(config.get("model")),
        "LLM_KEY_PLACEHOLDER": _esc(key_placeholder),
        "SETTINGS_OPEN": "open" if not config.get("configured") else "",
        "HIDDEN_STUDENT": _esc(student or ""),
        "CONFIG_PATH": _esc(config.get("config_path")),
        "LLM_ENV_NOTE": env_note,
    }
    page = template
    for key, value in values.items():
        page = page.replace("{{" + key + "}}", value)
    return page


def _render_app_bar(mistake):
    latest = mistake.get("latest_result")
    label = store.REVIEW_RESULT_LABELS.get(latest, "New")
    query = _student_query(mistake.get("student_name"))
    pressed_got = ' aria-pressed="true"' if latest == "got_it" else ' aria-pressed="false"'
    pressed_retry = ' aria-pressed="true"' if latest == "needs_practice" else ' aria-pressed="false"'
    return (
        '<div class="study-bar" data-mistake-id="%d">'
        '<a href="/%s">← Mistake book</a>'
        '<span class="study-who">Student: %s</span>'
        '<span class="study-status" aria-live="polite">Status: %s</span>'
        '<span class="study-actions">'
        '<button type="button" class="btn btn-good" data-review-result="got_it"%s>Got it</button>'
        '<button type="button" class="btn btn-retry" data-review-result="needs_practice"%s>Needs practice</button>'
        '<button type="button" class="btn btn-ghost" data-action="print">Print</button>'
        "</span></div>"
    ) % (
        mistake["id"],
        _esc(query),
        _esc(mistake.get("student_name")),
        _esc(label),
        pressed_got,
        pressed_retry,
    )


def _model_status_html(config):
    if config.get("configured"):
        local_note = " (local endpoint)" if config.get("local_endpoint") and not config.get("api_key_set") else ""
        return (
            '<span class="model-badge ok">已配置</span> '
            '<span class="model-summary">%s @ %s%s</span>'
            % (_esc(config.get("model")), _esc(config.get("base_url")), _esc(local_note))
        )
    return (
        '<span class="model-badge off">未配置</span> '
        '<span class="model-summary">请在下方填写 API key，或配置一个 localhost 模型接口。</span>'
    )


def _render_paper_rows(papers):
    if not papers:
        return (
            '<div class="empty-state">还没有生成过考卷。'
            '配置模型后点上面的「一键生成考卷」，生成记录会保存在本机 SQLite。</div>'
        )
    rows = []
    for paper in papers:
        focus = paper.get("focus") or []
        focus_tags = []
        for item in focus[:3]:
            focus_tags.append('<span class="mc-tag">%s</span>' % _esc(item.get("skill") or item.get("topic") or "Focus"))
        if len(focus) > 3:
            focus_tags.append('<span class="mc-tag">+%d</span>' % (len(focus) - 3))
        meta = (
            "%s · %d questions · %d marks · %s min · %s"
            % (
                paper.get("student_name") or "",
                int(paper.get("question_count") or 0),
                int(paper.get("total_marks") or 0),
                int(paper.get("duration_minutes") or 0),
                paper.get("model") or "model",
            )
        )
        rows.append(
            """
            <article class="paper-row">
              <div class="paper-main">
                <h3><a href="/paper/%d">%s</a></h3>
                <div class="mc-tags">%s</div>
                <p class="paper-meta">%s · %s</p>
              </div>
              <a class="btn btn-ghost" href="/paper/%d">打开考卷 →</a>
            </article>
            """
            % (
                paper["id"],
                _esc(paper.get("title")),
                "".join(focus_tags),
                _esc(meta),
                _esc(_local_time(paper.get("created_at"))),
                paper["id"],
            )
        )
    return "\n".join(rows)


def _render_paper_questions(paper):
    items = []
    for index, question in enumerate(paper.get("questions") or [], 1):
        marks = int(question.get("marks") or 0)
        lines = max(3, min(marks + 1, 8))
        items.append(
            """
            <li class="exam-question">
              <div class="exam-q-head">
                <span class="exam-q-num">%d.</span>
                <span class="exam-q-marks">[%d]</span>
              </div>
              <div class="exam-q-text">%s</div>
              <div class="exam-q-space" style="height:%dpx" aria-hidden="true"></div>
            </li>
            """
            % (
                index,
                marks,
                _esc(question.get("question")),
                lines * 26,
            )
        )
    return "\n".join(items)


def _render_paper_answers(paper):
    items = []
    for index, question in enumerate(paper.get("questions") or [], 1):
        explanation = _esc(question.get("explanation") or "")
        explanation_html = (
            '<div class="ink-working"><span class="ink-label">Working:</span> %s</div>' % explanation
            if explanation else ""
        )
        items.append(
            """
            <article class="ink-answer">
              <div class="ink-head">
                <span class="ink-q">Question %d</span>
                <span class="ink-marks">[%d]</span>
              </div>
              <div class="ink-line"><span class="ink-label">Answer:</span> %s</div>
              %s
            </article>
            """
            % (
                index,
                int(question.get("marks") or 0),
                _esc(question.get("answer")),
                explanation_html,
            )
        )
    return "\n".join(items)


def render_paper(paper):
    template = (ASSETS / "paper.html").read_text(encoding="utf-8")
    css = (ASSETS / "paper.css").read_text(encoding="utf-8")
    level = " · ".join(part for part in (paper.get("level"), paper.get("track")) if part)
    topics = []
    for item in paper.get("focus") or []:
        topic = item.get("topic") or item.get("skill")
        if topic and topic not in topics:
            topics.append(topic)
    for question in paper.get("questions") or []:
        topic = question.get("topic")
        if topic and topic not in topics:
            topics.append(topic)
    topics_line = " · ".join(topics[:6]) or "Targeted mathematics"
    generated_at = _local_time(paper.get("created_at"))
    query = _student_query(paper.get("student_name"))
    page = template.replace("{{STYLE}}", css)
    replacements = {
        "TITLE": _esc(paper.get("title")),
        "BACK_HREF": _esc("/" + query + "#papers"),
        "STUDENT_NAME": _esc(paper.get("student_name") or "Student"),
        "MODEL": _esc(paper.get("model") or "model"),
        "LEVEL_LINE": _esc(level or "Maths"),
        "TOPICS_LINE": _esc(topics_line),
        "QUESTION_COUNT": str(len(paper.get("questions") or [])),
        "TOTAL_MARKS": str(int(paper.get("total_marks") or 0)),
        "DURATION_MINUTES": str(int(paper.get("duration_minutes") or 0)),
        "INSTRUCTIONS": _esc(
            paper.get("instructions") or "Answer all questions. Show all your working clearly."
        ),
        "QUESTIONS": _render_paper_questions(paper),
        "ANSWERS": _render_paper_answers(paper),
        "GENERATED_AT": _esc(generated_at),
    }
    for key, value in replacements.items():
        page = page.replace("{{" + key + "}}", value)
    return page


def render_sheet(mistake, db_path=None):
    app_bar = _render_app_bar(mistake)
    generated_date = _local_time(mistake.get("created_at"))[:10]
    page = build_worksheet.build_page(
        mistake["title"], mistake["body_html"], lang="en", app_bar=app_bar,
    )
    if generated_date:
        page = re.sub(r"Created \d{4}-\d{2}-\d{2}\.", "Created %s." % generated_date, page, count=1)
    return page


def make_handler(db_path=None):
    db = str(store._db_path(db_path))

    class Handler(BaseHTTPRequestHandler):
        server_version = "SgMistakeBook/1.0"
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):
            sys.stderr.write("[study_app] %s - %s\n" % (self.address_string(), fmt % args))

        def _send_bytes(self, status, body, content_type, headers=None):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for key, value in (headers or {}).items():
                self.send_header(key, value)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _send_html(self, page, status=200):
            self._send_bytes(status, page.encode("utf-8"), "text/html; charset=utf-8")

        def _send_json(self, data, status=200):
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self._send_bytes(status, body, "application/json; charset=utf-8")

        def _send_text(self, text, status=200, content_type="text/plain; charset=utf-8", headers=None):
            self._send_bytes(status, text.encode("utf-8"), content_type, headers=headers)

        def _not_found(self):
            self._send_text("Not found", status=404)

        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            try:
                self._handle_get()
            except Exception:
                traceback.print_exc()
                try:
                    self._send_text("Internal server error", status=500)
                except Exception:
                    pass

        def _handle_get(self):
            parsed = urllib.parse.urlsplit(self.path)
            path = parsed.path or "/"
            query = parsed.query
            students = store.list_students(db_path=db)

            if path == "/":
                student = _student_from_query(query, students)
                self._send_html(render_dashboard(db_path=db, student=student))
                return
            if path.startswith("/mistake/"):
                match = re.match(r"^/mistake/(\d+)/?$", path)
                if not match:
                    self._not_found()
                    return
                mistake = store.get_mistake(int(match.group(1)), db_path=db)
                if not mistake:
                    self._not_found()
                    return
                self._send_html(render_sheet(mistake, db_path=db))
                return
            if path.startswith("/paper/"):
                match = re.match(r"^/paper/(\d+)/?$", path)
                if not match:
                    self._not_found()
                    return
                paper = store.get_paper(int(match.group(1)), db_path=db)
                if not paper:
                    self._not_found()
                    return
                self._send_html(render_paper(paper))
                return
            match = re.match(r"^/upload-image/(\d+)/?$", path)
            if match:
                upload = store.get_upload(int(match.group(1)), db_path=db)
                if not upload:
                    self._not_found()
                    return
                image_path = store.upload_file_path(upload).resolve()
                try:
                    image_path.relative_to(store.uploads_dir().resolve())
                except ValueError:
                    self._not_found()
                    return
                if not image_path.is_file():
                    self._not_found()
                    return
                self._send_bytes(
                    200, image_path.read_bytes(),
                    upload.get("mime") or "application/octet-stream",
                )
                return
            if path in ("/export.json", "/export"):
                student = _student_from_query(query, students)
                if query and student is None:
                    self._not_found()
                    return
                data = store.export_data(student=student, db_path=db)
                body = json.dumps(data, ensure_ascii=False, indent=2)
                filename = "mistake-book-%s.json" % _dt.date.today().strftime("%Y%m%d")
                self._send_text(body, content_type="application/json; charset=utf-8", headers={
                    "Content-Disposition": 'attachment; filename="%s"' % filename,
                })
                return
            if path in ("/export.md",):
                student = _student_from_query(query, students)
                if query and student is None:
                    self._not_found()
                    return
                body = store.brief_markdown(student=student, db_path=db)
                filename = "mistake-book-%s.md" % _dt.date.today().strftime("%Y%m%d")
                self._send_text(body, content_type="text/markdown; charset=utf-8", headers={
                    "Content-Disposition": 'attachment; filename="%s"' % filename,
                })
                return
            if path == "/healthz":
                self._send_json({"ok": True})
                return
            if path == "/favicon.ico":
                self._send_bytes(204, b"", "image/x-icon")
                return
            self._not_found()

        def do_POST(self):
            try:
                self._handle_post()
            except Exception:
                traceback.print_exc()
                try:
                    self._send_json({"ok": False, "error": "internal server error"}, status=500)
                except Exception:
                    pass

        def _handle_post(self):
            parsed = urllib.parse.urlsplit(self.path)
            if parsed.path == "/api/review":
                self._handle_review()
                return
            if parsed.path == "/api/paper/generate":
                self._handle_generate_paper()
                return
            if parsed.path == "/settings/llm":
                self._handle_llm_settings()
                return
            if parsed.path == "/settings/vision":
                self._handle_vision_settings()
                return
            if parsed.path == "/settings/capture/reset":
                self._handle_capture_reset()
                return
            match = re.match(r"^/api/uploads/(\d+)/generate$", parsed.path)
            if match:
                self._handle_generate_upload(int(match.group(1)))
                return
            self._not_found()

        def _read_body(self, limit=65536):
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                return None
            if length <= 0 or length > limit:
                return None
            try:
                return self.rfile.read(length)
            except OSError:
                return None

        def _handle_review(self):
            raw = self._read_body(16384)
            if raw is None:
                self._send_json({"ok": False, "error": "invalid request size"}, status=400)
                return
            try:
                payload = json.loads(raw.decode("utf-8"))
                mistake_id = int(payload["mistake_id"])
                result = str(payload["result"])
            except (KeyError, TypeError, ValueError, json.JSONDecodeError):
                self._send_json({"ok": False, "error": "invalid JSON payload"}, status=400)
                return
            if result not in store.REVIEW_RESULTS:
                self._send_json({"ok": False, "error": "result must be got_it or needs_practice"}, status=400)
                return
            try:
                store.record_review(mistake_id, result, db_path=db)
            except ValueError as exc:
                status = 404 if "not found" in str(exc) else 400
                self._send_json({"ok": False, "error": str(exc)}, status=status)
                return
            self._send_json({
                "ok": True,
                "mistake_id": mistake_id,
                "result": result,
                "status_label": store.REVIEW_RESULTS[result],
                "saved_at": store.utc_now(),
            })

        def _handle_llm_settings(self):
            raw = self._read_body(32768)
            if raw is None:
                self._send_text("Invalid form submission", status=400)
                return
            form = urllib.parse.parse_qs(raw.decode("utf-8", "replace"), keep_blank_values=True)

            def field(name):
                return form.get(name, [""])[0]

            try:
                api_key = field("api_key")
                paper_generator.save_config(
                    base_url=field("base_url").strip(),
                    model=field("model").strip(),
                    api_key=api_key if api_key.strip() else None,
                    clear_key=bool(field("clear_key")),
                )
            except ValueError as exc:
                self._send_text("模型设置错误：" + str(exc), status=400)
                return
            student = field("student").strip()
            target = "/"
            if student:
                target += "?" + urllib.parse.urlencode({"student": student})
            target += "#papers"
            self.send_response(303)
            self.send_header("Location", target)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def _redirect_settings(self, student, anchor):
            target = "/" + _student_query(student) + "#" + anchor
            self.send_response(303)
            self.send_header("Location", target)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def _handle_vision_settings(self):
            raw = self._read_body(32768)
            if raw is None:
                self._send_text("Invalid form submission", status=400)
                return
            form = urllib.parse.parse_qs(raw.decode("utf-8", "replace"), keep_blank_values=True)

            def field(name):
                return form.get(name, [""])[0]

            try:
                api_key = field("api_key")
                vision_generator.save_config(
                    base_url=field("base_url").strip(),
                    model=field("model").strip(),
                    api_key=api_key if api_key.strip() else None,
                    clear_key=bool(field("clear_key")),
                )
            except ValueError as exc:
                self._send_text("视觉模型设置错误：" + str(exc), status=400)
                return
            self._redirect_settings(field("student").strip(), "uploads")

        def _handle_capture_reset(self):
            raw = self._read_body(4096)
            if raw is None:
                self._send_text("Invalid form submission", status=400)
                return
            form = urllib.parse.parse_qs(raw.decode("utf-8", "replace"), keep_blank_values=True)
            capture_auth.reset_config()
            self._redirect_settings((form.get("student") or [""])[0].strip(), "uploads")

        def _handle_generate_upload(self, upload_id):
            length_header = self.headers.get("Content-Length")
            if length_header:
                try:
                    length = int(length_header)
                except ValueError:
                    length = 0
                if length > 4096:
                    self._send_json({"ok": False, "error": "invalid request size"}, status=400)
                    return
                if length > 0:
                    self.rfile.read(length)
            try:
                upload = upload_processor.process_upload(upload_id, db_path=db)
            except vision_generator.VisionError as exc:
                message = str(exc)
                status = 400 if ("未配置" in message or "not configured" in message) else 502
                self._send_json({"ok": False, "error": message}, status=status)
                return
            except ValueError as exc:
                message = str(exc)
                status = 404 if "not found" in message else 409
                self._send_json({"ok": False, "error": message}, status=status)
                return
            except Exception as exc:
                self._send_json(
                    {"ok": False, "error": str(exc)[:400] or "生成失败，请稍后重试。"},
                    status=502,
                )
                return
            self._send_json({
                "ok": True,
                "upload_id": upload_id,
                "mistake_id": upload.get("mistake_id") if upload else None,
                "status": upload.get("status") if upload else None,
            })

        def _handle_generate_paper(self):
            raw = self._read_body(16384)
            if raw is None:
                self._send_json({"ok": False, "error": "invalid request size"}, status=400)
                return
            try:
                payload = json.loads(raw.decode("utf-8"))
                student = str(payload.get("student") or "").strip()
            except (TypeError, ValueError, json.JSONDecodeError):
                self._send_json({"ok": False, "error": "invalid JSON payload"}, status=400)
                return
            if not student:
                self._send_json({"ok": False, "error": "请先选择一名学生。"}, status=400)
                return
            config = paper_generator.load_config()
            if not config.get("configured"):
                self._send_json(
                    {"ok": False, "error": "请先在「考卷」页配置模型 API（DeepSeek API key 或 localhost 模型接口）。"},
                    status=400,
                )
                return
            try:
                context = _paper_context(student, db)
                paper = paper_generator.generate_paper(
                    brief=context["brief"],
                    focus=context["focus"],
                    level=context["level"],
                    track=context["track"],
                    question_count=paper_generator.DEFAULT_QUESTION_COUNT,
                    duration_minutes=paper_generator.DEFAULT_DURATION_MINUTES,
                    config=config,
                )
                paper_id = store.save_paper(
                    student,
                    paper,
                    source_mistake_ids=context["source_mistake_ids"],
                    db_path=db,
                )
            except paper_generator.LLMError as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=502)
                return
            except ValueError as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=400)
                return
            self._send_json({
                "ok": True,
                "paper_id": paper_id,
                "title": paper["title"],
                "question_count": len(paper["questions"]),
                "total_marks": paper["total_marks"],
            })

    return Handler


def create_server(db_path=None, host="127.0.0.1", port=8765):
    server = ThreadingHTTPServer((host, port), make_handler(db_path))
    server.daemon_threads = True
    return server


def main(argv=None):
    parser = argparse.ArgumentParser(description="Serve the local SQLite maths mistake book.")
    parser.add_argument("--db", help="SQLite path (default: SG_MISTAKE_DB or ~/.sg-math-mistake-review/mistakes.db)")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: localhost only)")
    parser.add_argument("--port", type=int, default=8765, help="Port (default: 8765)")
    parser.add_argument("--open", action="store_true", help="Open the dashboard in the default browser")
    args = parser.parse_args(argv)

    server = create_server(db_path=args.db, host=args.host, port=args.port)
    host, port = server.server_address[:2]
    shown_host = "127.0.0.1" if host in ("0.0.0.0", "::") else host
    url = "http://%s:%s/" % (shown_host, port)
    print("Mistake book: %s" % url)
    print("Database: %s" % store._db_path(args.db))
    print("Press Ctrl+C to stop.")
    if args.open:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
