#!/usr/bin/env python3
"""Local SQLite mistake book for the Singapore maths mistake-review skill.

The review sheet stays a self-contained HTML file. This module records the same
sheet in a local SQLite database so a parent, tutor or offline LLM can later
summarise weak topics and build targeted practice.

Standard library only; Python 3.8+.
"""

import argparse
import datetime as _dt
import json
import os
import re
import sqlite3
import sys
from contextlib import contextmanager
from html.parser import HTMLParser
from pathlib import Path


REVIEW_RESULTS = {
    "got_it": "Got it",
    "needs_practice": "Needs practice",
}
REVIEW_RESULT_LABELS = {key: value for key, value in REVIEW_RESULTS.items()}

SECTION_RE = re.compile(
    r'<section\b[^>]*\bid\s*=\s*["\']([^"\']+)["\'][^>]*>(.*?)</section\s*>',
    re.I | re.S,
)
HEADER_RE = re.compile(
    r'<header\b[^>]*class\s*=\s*["\'][^"\']*\bsheet-meta\b[^"\']*["\'][^>]*>(.*?)</header\s*>',
    re.I | re.S,
)
TAG_RE = re.compile(
    r'<p\b[^>]*class\s*=\s*["\'][^"\']*\btag\b[^"\']*["\'][^>]*>(.*?)</p\s*>',
    re.I | re.S,
)
ANSWER_RE = re.compile(
    r'<p\b[^>]*class\s*=\s*["\'][^"\']*\banswer\b[^"\']*["\'][^>]*>(.*?)</p\s*>',
    re.I | re.S,
)
PRACTICE_RE = re.compile(
    r'<article\b[^>]*class\s*=\s*["\'][^"\']*\bpractice-q\b[^"\']*["\'][^>]*>(.*?)</article\s*>',
    re.I | re.S,
)
DETAILS_RE = re.compile(r"<details\b[^>]*>(.*?)</details\s*>", re.I | re.S)
SUMMARY_RE = re.compile(r"<summary\b[^>]*>.*?</summary\s*>", re.I | re.S)
SECTION_HEADING_RE = re.compile(r"<h2\b[^>]*>.*?</h2\s*>", re.I | re.S)

SCHEMA = """
CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS mistakes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    level TEXT,
    track TEXT,
    marks TEXT,
    strand TEXT,
    topic TEXT,
    skill_tested TEXT,
    tags_json TEXT NOT NULL DEFAULT '[]',
    question_text TEXT,
    diagnosis_text TEXT,
    insight_text TEXT,
    solution_text TEXT,
    answer_text TEXT,
    check_text TEXT,
    practice_json TEXT NOT NULL DEFAULT '[]',
    body_html TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_mistakes_student ON mistakes(student_id);
CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mistake_id INTEGER NOT NULL REFERENCES mistakes(id) ON DELETE CASCADE,
    result TEXT NOT NULL CHECK (result IN ('got_it', 'needs_practice')),
    target TEXT NOT NULL DEFAULT 'mistake',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_reviews_mistake ON reviews(mistake_id);
CREATE TABLE IF NOT EXISTS papers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    level TEXT,
    track TEXT,
    duration_minutes INTEGER NOT NULL DEFAULT 30,
    total_marks INTEGER NOT NULL DEFAULT 0,
    question_count INTEGER NOT NULL DEFAULT 0,
    focus_json TEXT NOT NULL DEFAULT '[]',
    paper_json TEXT NOT NULL,
    source_mistake_ids_json TEXT NOT NULL DEFAULT '[]',
    model TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_papers_student ON papers(student_id);
CREATE TABLE IF NOT EXISTS uploads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    image_path TEXT NOT NULL,
    mime TEXT NOT NULL,
    file_size INTEGER NOT NULL,
    sha256 TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'processing', 'done', 'failed')),
    error_text TEXT,
    mistake_id INTEGER REFERENCES mistakes(id) ON DELETE SET NULL,
    model TEXT,
    created_at TEXT NOT NULL,
    processed_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_uploads_student ON uploads(student_id);
CREATE INDEX IF NOT EXISTS idx_uploads_status ON uploads(status);
"""


def default_db_path():
    """Default database path. SG_MISTAKE_DB overrides ~/.sg-math-mistake-review."""
    configured = os.environ.get("SG_MISTAKE_DB")
    if configured:
        return Path(configured).expanduser().resolve()
    return (Path.home() / ".sg-math-mistake-review" / "mistakes.db").resolve()


def utc_now():
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _db_path(db_path=None):
    return Path(db_path).expanduser().resolve() if db_path else default_db_path()


def _connect(db_path=None):
    path = _db_path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=5.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    conn.executescript(SCHEMA)
    return conn


@contextmanager
def _open(db_path=None):
    conn = _connect(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


class _TextExtractor(HTMLParser):
    """Turn a body fragment into readable plain text, leaving out SVG labels."""

    SKIP_TAGS = {"script", "style", "svg"}
    BLOCK_TAGS = {
        "p", "div", "li", "h1", "h2", "h3", "h4", "br", "section", "article",
        "details", "summary", "figcaption", "tr", "td", "th", "header", "footer",
    }

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._parts = []

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in self.SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth == 0 and tag in self.BLOCK_TAGS:
            self._parts.append("\n")

    def handle_startendtag(self, tag, attrs):
        if self._skip_depth == 0 and tag.lower() in self.BLOCK_TAGS:
            self._parts.append("\n")

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in self.SKIP_TAGS:
            if self._skip_depth > 0:
                self._skip_depth -= 1
            return
        if self._skip_depth == 0 and tag in self.BLOCK_TAGS:
            self._parts.append("\n")

    def handle_data(self, data):
        if self._skip_depth == 0:
            self._parts.append(data)

    def text(self):
        raw = "".join(self._parts).replace("\xa0", " ")
        lines = []
        for line in raw.splitlines():
            cleaned = re.sub(r"[ \t\r\f\v]+", " ", line).strip()
            if cleaned:
                lines.append(cleaned)
        return "\n".join(lines)


def visible_text(fragment):
    parser = _TextExtractor()
    parser.feed(fragment or "")
    parser.close()
    return parser.text()


def _sections(body_html):
    return {match.group(1): match.group(2) for match in SECTION_RE.finditer(body_html or "")}


def _answers(fragment):
    return [visible_text(match) for match in ANSWER_RE.findall(fragment or "")]


def _split_once(text):
    parts = text.split(" · ", 1)
    return parts[0].strip(), (parts[1].strip() if len(parts) > 1 else "")


def _practices(practice_section):
    practices = []
    for article in PRACTICE_RE.findall(practice_section or ""):
        details_match = DETAILS_RE.search(article)
        stem = article[:details_match.start()] if details_match else article
        details = details_match.group(1) if details_match else ""
        solution = visible_text(SUMMARY_RE.sub("", details))
        answer = "; ".join(_answers(details))
        practices.append({
            "question_text": visible_text(stem),
            "solution_text": solution,
            "answer_text": answer,
        })
    return practices


def worksheet_metadata(body_html):
    """Extract the fields the local mistake book stores from a review-sheet body."""
    sections = _sections(body_html)
    header = HEADER_RE.search(body_html or "")
    tags = [visible_text(match) for match in TAG_RE.findall(header.group(1))] if header else []
    tags = [tag for tag in tags if tag]

    level, track = _split_once(tags[0]) if tags else ("", "")
    strand, topic = _split_once(tags[1]) if len(tags) > 1 else ("", "")
    marks = " · ".join(tags[2:]) if len(tags) > 2 else ""

    topic_text = visible_text(SECTION_HEADING_RE.sub("", sections.get("topic", ""), count=1))
    skill_match = re.search(r"Skill tested:\s*(.+?)(?:\n|$)", topic_text, re.I)
    skill_tested = skill_match.group(1).strip() if skill_match else ""

    check_section = re.search(
        r'<div\b[^>]*class\s*=\s*["\'][^"\']*\bcheck\b[^"\']*["\'][^>]*>(.*?)</div\s*>',
        body_html or "",
        re.I | re.S,
    )

    solution_html = SECTION_HEADING_RE.sub("", sections.get("solution", ""), count=1)
    diagnosis_html = SECTION_HEADING_RE.sub("", sections.get("diagnosis", ""), count=1)
    insight_html = SECTION_HEADING_RE.sub("", sections.get("insight", ""), count=1)
    question_html = SECTION_HEADING_RE.sub("", sections.get("question", ""), count=1)
    return {
        "tags": tags,
        "level": level,
        "track": track,
        "marks": marks,
        "strand": strand,
        "topic": topic,
        "skill_tested": skill_tested,
        "question_text": visible_text(question_html),
        "diagnosis_text": visible_text(diagnosis_html),
        "insight_text": visible_text(insight_html),
        "solution_text": visible_text(solution_html),
        "answer_text": "; ".join(_answers(solution_html)),
        "check_text": visible_text(check_section.group(1)) if check_section else "",
        "practices": _practices(sections.get("practice", "")),
    }


def save_worksheet(title, body_html, student="default", db_path=None, validate=True):
    """Insert one review sheet and return its mistake id."""
    title = (title or "").strip()
    student = (student or "").strip() or "default"
    if not title:
        raise ValueError("title is empty")
    if not (body_html or "").strip():
        raise ValueError("body_html is empty")
    if validate:
        from build_worksheet import check_body
        problems = check_body(body_html)
        if problems:
            raise ValueError("invalid worksheet body: " + "; ".join(problems))

    meta = worksheet_metadata(body_html)
    created = utc_now()
    with _open(db_path) as conn:
        conn.execute(
            "INSERT OR IGNORE INTO students(name, created_at) VALUES (?, ?)",
            (student, created),
        )
        student_row = conn.execute("SELECT id FROM students WHERE name = ?", (student,)).fetchone()
        cursor = conn.execute(
            """
            INSERT INTO mistakes(
                student_id, title, level, track, marks, strand, topic, skill_tested,
                tags_json, question_text, diagnosis_text, insight_text, solution_text,
                answer_text, check_text, practice_json, body_html, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                student_row["id"], title, meta["level"], meta["track"], meta["marks"],
                meta["strand"], meta["topic"], meta["skill_tested"],
                json.dumps(meta["tags"], ensure_ascii=False),
                meta["question_text"], meta["diagnosis_text"], meta["insight_text"],
                meta["solution_text"], meta["answer_text"], meta["check_text"],
                json.dumps(meta["practices"], ensure_ascii=False),
                body_html, created,
            ),
        )
        return cursor.lastrowid


def record_review(mistake_id, result, db_path=None, target="mistake"):
    """Record a self-assessment for one mistake, idempotently appending history."""
    if result not in REVIEW_RESULTS:
        raise ValueError("result must be one of: " + ", ".join(sorted(REVIEW_RESULTS)))
    with _open(db_path) as conn:
        found = conn.execute("SELECT id FROM mistakes WHERE id = ?", (mistake_id,)).fetchone()
        if not found:
            raise ValueError("mistake %s not found" % mistake_id)
        cursor = conn.execute(
            "INSERT INTO reviews(mistake_id, result, target, created_at) VALUES (?, ?, ?, ?)",
            (mistake_id, result, target, utc_now()),
        )
        return cursor.lastrowid


_LATEST_RESULT_SQL = """
    (SELECT r.result FROM reviews r WHERE r.mistake_id = m.id ORDER BY r.id DESC LIMIT 1)
"""
_LATEST_REVIEW_AT_SQL = """
    (SELECT r.created_at FROM reviews r WHERE r.mistake_id = m.id ORDER BY r.id DESC LIMIT 1)
"""
_LIST_COLUMNS = """
    m.id, m.student_id, s.name AS student_name, m.title, m.level, m.track, m.marks,
    m.strand, m.topic, m.skill_tested, m.question_text, m.answer_text, m.created_at,
    {latest} AS latest_result, {latest_at} AS latest_review_at
""".format(latest=_LATEST_RESULT_SQL, latest_at=_LATEST_REVIEW_AT_SQL)


def list_students(db_path=None):
    with _open(db_path) as conn:
        rows = conn.execute(
            """
            SELECT s.id, s.name, s.created_at, COUNT(m.id) AS mistakes
            FROM students s LEFT JOIN mistakes m ON m.student_id = s.id
            GROUP BY s.id ORDER BY s.name COLLATE NOCASE
            """
        ).fetchall()
        return [dict(row) for row in rows]


def list_mistakes(student=None, db_path=None):
    with _open(db_path) as conn:
        sql = (
            "SELECT " + _LIST_COLUMNS +
            " FROM mistakes m JOIN students s ON s.id = m.student_id"
        )
        params = []
        if student:
            sql += " WHERE s.name = ?"
            params.append(student)
        sql += " ORDER BY m.id DESC"
        rows = conn.execute(sql, params).fetchall()
        return [dict(row) for row in rows]


def get_mistake(mistake_id, db_path=None):
    with _open(db_path) as conn:
        row = conn.execute(
            "SELECT m.*, s.name AS student_name FROM mistakes m "
            "JOIN students s ON s.id = m.student_id WHERE m.id = ?",
            (mistake_id,),
        ).fetchone()
        if not row:
            return None
        data = dict(row)
        data["tags"] = json.loads(data.pop("tags_json") or "[]")
        data["practices"] = json.loads(data.pop("practice_json") or "[]")
        reviews = conn.execute(
            "SELECT id, result, target, created_at FROM reviews "
            "WHERE mistake_id = ? ORDER BY id DESC",
            (mistake_id,),
        ).fetchall()
        data["reviews"] = [dict(review) for review in reviews]
        data["latest_result"] = reviews[0]["result"] if reviews else None
        data["latest_review_at"] = reviews[0]["created_at"] if reviews else None
        return data


def _counts(rows):
    counts = {"total": 0, "got_it": 0, "needs_practice": 0, "unreviewed": 0}
    for row in rows:
        counts["total"] += 1
        result = row.get("latest_result")
        if result in ("got_it", "needs_practice"):
            counts[result] += 1
        else:
            counts["unreviewed"] += 1
    return counts


def get_summary(student=None, db_path=None):
    mistakes = list_mistakes(student=student, db_path=db_path)
    totals = _counts(mistakes)
    topics = {}
    skills = {}
    for item in mistakes:
        topic_key = (item.get("strand") or "", item.get("topic") or "")
        topic_bucket = topics.setdefault(topic_key, {
            "strand": topic_key[0], "topic": topic_key[1],
            "total": 0, "got_it": 0, "needs_practice": 0, "unreviewed": 0,
            "skills": set(), "latest_activity": "",
        })
        _add_to_bucket(topic_bucket, item)
        if item.get("skill_tested"):
            topic_bucket["skills"].add(item["skill_tested"])
        skill_key = item.get("skill_tested") or "(not recorded)"
        skill_bucket = skills.setdefault(skill_key, {
            "skill": skill_key, "topic": item.get("topic") or "",
            "total": 0, "got_it": 0, "needs_practice": 0, "unreviewed": 0,
            "latest_activity": "",
        })
        _add_to_bucket(skill_bucket, item)

    for bucket in list(topics.values()) + list(skills.values()):
        if isinstance(bucket.get("skills"), set):
            bucket["skills"] = sorted(bucket["skills"])

    def sort_key(bucket):
        return (
            -bucket["needs_practice"],
            -bucket["total"],
            (bucket.get("strand", "") + " " + bucket.get("topic", "") + " " + bucket.get("skill", "")).lower(),
        )

    topic_rows = sorted(topics.values(), key=sort_key)
    skill_rows = sorted(skills.values(), key=sort_key)
    return {
        "generated_at": utc_now(),
        "student": student or None,
        "totals": totals,
        "topics": topic_rows,
        "skills": skill_rows,
    }


def _add_to_bucket(bucket, item):
    bucket["total"] += 1
    result = item.get("latest_result")
    if result in ("got_it", "needs_practice"):
        bucket[result] += 1
    else:
        bucket["unreviewed"] += 1
    activity = item.get("latest_review_at") or item.get("created_at") or ""
    if activity > bucket["latest_activity"]:
        bucket["latest_activity"] = activity


def export_data(student=None, db_path=None):
    """Structured data intended for offline analysis by a model."""
    with _open(db_path) as conn:
        students = conn.execute(
            "SELECT id, name, created_at FROM students ORDER BY name COLLATE NOCASE"
        ).fetchall()
        sql = (
            "SELECT m.*, s.name AS student_name, "
            + _LATEST_RESULT_SQL + " AS latest_result, "
            + _LATEST_REVIEW_AT_SQL + " AS latest_review_at FROM mistakes m "
            "JOIN students s ON s.id = m.student_id"
        )
        params = []
        if student:
            sql += " WHERE s.name = ?"
            params.append(student)
        sql += " ORDER BY m.id"
        rows = conn.execute(sql, params).fetchall()
        mistakes = []
        for row in rows:
            data = dict(row)
            data["tags"] = json.loads(data.pop("tags_json") or "[]")
            data["practices"] = json.loads(data.pop("practice_json") or "[]")
            reviews = conn.execute(
                "SELECT result, target, created_at FROM reviews "
                "WHERE mistake_id = ? ORDER BY id",
                (data["id"],),
            ).fetchall()
            data["reviews"] = [dict(review) for review in reviews]
            mistakes.append(data)
        return {
            "app": "sg-math-mistake-review",
            "schema": 1,
            "exported_at": utc_now(),
            "student": student or None,
            "students": [dict(row) for row in students],
            "mistakes": mistakes,
        }


def _status_text(result):
    return REVIEW_RESULTS.get(result or "", "Not reviewed yet")


def brief_markdown(student=None, db_path=None, limit=None):
    """A compact Markdown brief containing everything an offline LLM needs."""
    summary = get_summary(student=student, db_path=db_path)
    data = export_data(student=student, db_path=db_path)
    totals = summary["totals"]
    lines = [
        "# Mistake book brief",
        "",
        "Generated: %s" % summary["generated_at"],
        "Student filter: %s" % (student or "all students"),
        "Database: `%s`" % _db_path(db_path),
        "",
        "## Totals",
        "",
        "- Mistakes: %d" % totals["total"],
        "- Needs practice: %d" % totals["needs_practice"],
        "- Got it: %d" % totals["got_it"],
        "- Not reviewed yet: %d" % totals["unreviewed"],
        "",
        "## Weak topics (needs-practice count first)",
        "",
    ]
    if summary["topics"]:
        for topic in summary["topics"]:
            label = " → ".join(part for part in (topic["strand"], topic["topic"]) if part) or "(topic not recorded)"
            lines.append(
                "- %s — %d mistake(s); needs practice %d, got it %d, not reviewed %d"
                % (label, topic["total"], topic["needs_practice"], topic["got_it"], topic["unreviewed"])
            )
    else:
        lines.append("- No mistakes recorded yet.")

    lines.extend(["", "## Weak skills (needs-practice count first)", ""])
    if summary["skills"]:
        for skill in summary["skills"]:
            lines.append(
                "- %s — %d mistake(s); needs practice %d, got it %d, not reviewed %d"
                % (skill["skill"], skill["total"], skill["needs_practice"], skill["got_it"], skill["unreviewed"])
            )
    else:
        lines.append("- No skills recorded yet.")

    lines.extend(["", "## Mistake records", ""])
    mistakes = list(reversed(data["mistakes"]))
    if limit:
        mistakes = mistakes[:limit]
    for item in mistakes:
        lines.append("### #%d — %s" % (item["id"], item["title"]))
        lines.append("")
        lines.append("- Student: %s" % item.get("student_name", ""))
        lines.append("- Level: %s%s" % (
            item.get("level") or "(not recorded)",
            (" · " + item["track"]) if item.get("track") else "",
        ))
        lines.append("- Topic: %s → %s" % (
            item.get("strand") or "(not recorded)",
            item.get("topic") or "(not recorded)",
        ))
        lines.append("- Skill tested: %s" % (item.get("skill_tested") or "(not recorded)"))
        lines.append("- Latest review: %s" % _status_text(item.get("latest_result")))
        if item.get("latest_review_at"):
            lines.append("- Last reviewed: %s" % item["latest_review_at"])
        lines.append("- Saved: %s" % item.get("created_at", ""))
        lines.append("")
        lines.append("Question: %s" % (item.get("question_text") or ""))
        lines.append("")
        lines.append("What went wrong: %s" % (item.get("diagnosis_text") or ""))
        lines.append("")
        lines.append("Key insight: %s" % (item.get("insight_text") or ""))
        lines.append("")
        lines.append("Answer: %s" % (item.get("answer_text") or ""))
        lines.append("")

    lines.extend([
        "## Suggested prompt for the LLM",
        "",
        "请根据上面的错题记录：",
        "1. 按薄弱程度给考点/技能排序，并说明依据；",
        "2. 生成一份针对薄弱考点的练习卷，保持学生所在年级和新加坡课纲的方法；",
        "3. 为练习卷提供答案、简要讲解，以及未来两周的复习重点。",
        "",
        "不要使用记录中没有依据的假设；如果数据不足，请直接说明。",
        "",
    ])
    return "\n".join(lines)


def save_paper(student, paper, source_mistake_ids=None, db_path=None):
    """Save a normalized generated paper for one student and return its id."""
    if not student:
        raise ValueError("student is required for a targeted paper")
    if not isinstance(paper, dict):
        raise ValueError("paper must be a dict")
    title = (paper.get("title") or "").strip()
    questions = paper.get("questions") or []
    if not title:
        raise ValueError("paper title is empty")
    if not isinstance(questions, list) or not questions:
        raise ValueError("paper has no questions")
    focus = paper.get("focus") or []
    payload = {
        "instructions": paper.get("instructions") or "",
        "questions": questions,
    }
    with _open(db_path) as conn:
        student_row = conn.execute("SELECT id FROM students WHERE name = ?", (student,)).fetchone()
        if not student_row:
            raise ValueError("student %r not found" % student)
        cursor = conn.execute(
            """
            INSERT INTO papers(
                student_id, title, level, track, duration_minutes, total_marks,
                question_count, focus_json, paper_json, source_mistake_ids_json,
                model, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                student_row["id"], title, paper.get("level") or "", paper.get("track") or "",
                int(paper.get("duration_minutes") or 30),
                int(paper.get("total_marks") or sum(int(q.get("marks") or 0) for q in questions)),
                len(questions), json.dumps(focus, ensure_ascii=False),
                json.dumps(payload, ensure_ascii=False),
                json.dumps(source_mistake_ids or [], ensure_ascii=False),
                paper.get("model") or "", utc_now(),
            ),
        )
        return cursor.lastrowid


def list_papers(student=None, db_path=None):
    with _open(db_path) as conn:
        sql = (
            "SELECT p.id, p.student_id, s.name AS student_name, p.title, p.level, p.track, "
            "p.duration_minutes, p.total_marks, p.question_count, p.focus_json, p.model, "
            "p.created_at FROM papers p JOIN students s ON s.id = p.student_id"
        )
        params = []
        if student:
            sql += " WHERE s.name = ?"
            params.append(student)
        sql += " ORDER BY p.id DESC"
        rows = conn.execute(sql, params).fetchall()
        papers = []
        for row in rows:
            item = dict(row)
            item["focus"] = json.loads(item.pop("focus_json") or "[]")
            papers.append(item)
        return papers


def get_paper(paper_id, db_path=None):
    with _open(db_path) as conn:
        row = conn.execute(
            "SELECT p.*, s.name AS student_name FROM papers p "
            "JOIN students s ON s.id = p.student_id WHERE p.id = ?",
            (paper_id,),
        ).fetchone()
        if not row:
            return None
        data = dict(row)
        data["focus"] = json.loads(data.pop("focus_json") or "[]")
        data["source_mistake_ids"] = json.loads(data.pop("source_mistake_ids_json") or "[]")
        payload = json.loads(data.pop("paper_json") or "{}")
        data["instructions"] = payload.get("instructions") or ""
        data["questions"] = payload.get("questions") or []
        return data


UPLOAD_DIR_ENV = "SG_MISTAKE_UPLOAD_DIR"


def uploads_dir():
    configured = os.environ.get(UPLOAD_DIR_ENV)
    if configured:
        return Path(configured).expanduser().resolve()
    return (Path.home() / ".sg-math-mistake-review" / "uploads").resolve()


def upload_file_path(upload):
    path = Path(str(upload.get("image_path") or ""))
    return path if path.is_absolute() else uploads_dir() / path


def _ensure_student(conn, student):
    student = (student or "").strip() or "default"
    conn.execute(
        "INSERT OR IGNORE INTO students(name, created_at) VALUES (?, ?)",
        (student, utc_now()),
    )
    row = conn.execute("SELECT id FROM students WHERE name = ?", (student,)).fetchone()
    return student, row["id"]


def save_upload(student, image_path, mime, file_size, sha256, db_path=None, status="pending"):
    """Record a pending phone upload. image_path may be relative to uploads_dir()."""
    if status not in ("pending", "processing", "done", "failed"):
        raise ValueError("invalid upload status")
    image_path = str(image_path or "").strip()
    if not image_path:
        raise ValueError("image_path is empty")
    with _open(db_path) as conn:
        student, student_id = _ensure_student(conn, student)
        cursor = conn.execute(
            """
            INSERT INTO uploads(
                student_id, image_path, mime, file_size, sha256, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (student_id, image_path, mime, int(file_size), sha256, status, utc_now()),
        )
        return cursor.lastrowid


def _upload_select():
    return (
        "SELECT u.*, s.name AS student_name, m.title AS mistake_title "
        "FROM uploads u JOIN students s ON s.id = u.student_id "
        "LEFT JOIN mistakes m ON m.id = u.mistake_id"
    )


def list_uploads(student=None, status=None, limit=100, db_path=None):
    sql = _upload_select()
    clauses = []
    params = []
    if student:
        clauses.append("s.name = ?")
        params.append(student)
    if status:
        clauses.append("u.status = ?")
        params.append(status)
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY u.id DESC LIMIT ?"
    params.append(max(1, min(int(limit), 500)))
    with _open(db_path) as conn:
        return [dict(row) for row in conn.execute(sql, params).fetchall()]


def get_upload(upload_id, db_path=None):
    with _open(db_path) as conn:
        row = conn.execute(
            _upload_select() + " WHERE u.id = ?", (int(upload_id),)
        ).fetchone()
        return dict(row) if row else None


def claim_upload(upload_id, db_path=None):
    """Atomically move a pending/failed upload to processing."""
    with _open(db_path) as conn:
        cursor = conn.execute(
            """
            UPDATE uploads
            SET status = 'processing', error_text = NULL, processed_at = NULL
            WHERE id = ? AND status IN ('pending', 'failed')
            """,
            (int(upload_id),),
        )
        return cursor.rowcount == 1


def complete_upload(upload_id, mistake_id, model="", db_path=None):
    with _open(db_path) as conn:
        conn.execute(
            """
            UPDATE uploads
            SET status = 'done', mistake_id = ?, model = ?, error_text = NULL,
                processed_at = ?
            WHERE id = ?
            """,
            (int(mistake_id), model or "", utc_now(), int(upload_id)),
        )


def fail_upload(upload_id, error, model="", db_path=None):
    with _open(db_path) as conn:
        conn.execute(
            """
            UPDATE uploads
            SET status = 'failed', error_text = ?, model = ?, processed_at = ?
            WHERE id = ?
            """,
            (str(error or "")[:2000], model or "", utc_now(), int(upload_id)),
        )


def _read_body(path):
    if path == "-":
        return sys.stdin.read()
    return Path(path).read_text(encoding="utf-8")


def _print_list(rows):
    if not rows:
        print("No mistakes recorded yet.")
        return
    print("%-4s  %-14s  %-34s  %s" % ("ID", "Student", "Title", "Latest review"))
    for row in rows:
        title = row["title"]
        if len(title) > 32:
            title = title[:31] + "…"
        print("%-4s  %-14s  %-34s  %s" % (
            row["id"], row["student_name"], title, _status_text(row.get("latest_result")),
        ))


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Record and analyse review sheets in the local SQLite mistake book.",
    )
    parser.add_argument("--db", help="SQLite path (default: SG_MISTAKE_DB or ~/.sg-math-mistake-review/mistakes.db)")
    sub = parser.add_subparsers(dest="command", required=True)

    add = sub.add_parser("add", help="Add a checked review-sheet body")
    add.add_argument("--title", required=True)
    add.add_argument("--body", required=True, help="Path to the body HTML fragment, or - for stdin")
    add.add_argument("--student", default="default")

    listing = sub.add_parser("list", help="List mistakes")
    listing.add_argument("--student")

    review = sub.add_parser("review", help="Record a self-assessment")
    review.add_argument("--id", required=True, type=int)
    review.add_argument("--result", required=True, choices=sorted(REVIEW_RESULTS))

    summary = sub.add_parser("summary", help="Print totals and weak topics as JSON")
    summary.add_argument("--student")

    brief = sub.add_parser("brief", help="Print a Markdown brief for offline LLM analysis")
    brief.add_argument("--student")
    brief.add_argument("--limit", type=int)
    brief.add_argument("--out", help="Write the brief to this file instead of stdout")

    export = sub.add_parser("export", help="Export structured JSON for offline analysis")
    export.add_argument("--student")
    export.add_argument("--out", help="Write JSON to this file instead of stdout")

    args = parser.parse_args(argv)
    try:
        if args.command == "add":
            mistake_id = save_worksheet(
                title=args.title, body_html=_read_body(args.body),
                student=args.student, db_path=args.db,
            )
            print("Recorded mistake #%d in %s" % (mistake_id, _db_path(args.db)))
        elif args.command == "list":
            _print_list(list_mistakes(student=args.student, db_path=args.db))
        elif args.command == "review":
            review_id = record_review(args.id, args.result, db_path=args.db)
            print("Recorded review #%d for mistake #%d (%s)" % (review_id, args.id, REVIEW_RESULTS[args.result]))
        elif args.command == "summary":
            print(json.dumps(get_summary(student=args.student, db_path=args.db), ensure_ascii=False, indent=2))
        elif args.command == "brief":
            text = brief_markdown(student=args.student, db_path=args.db, limit=args.limit)
            if args.out:
                Path(args.out).write_text(text, encoding="utf-8")
                print("Wrote brief: %s" % args.out)
            else:
                print(text)
        elif args.command == "export":
            data = export_data(student=args.student, db_path=args.db)
            text = json.dumps(data, ensure_ascii=False, indent=2)
            if args.out:
                Path(args.out).write_text(text, encoding="utf-8")
                print("Wrote export: %s" % args.out)
            else:
                print(text)
    except (OSError, ValueError, sqlite3.Error) as exc:
        print("Error: %s" % exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
