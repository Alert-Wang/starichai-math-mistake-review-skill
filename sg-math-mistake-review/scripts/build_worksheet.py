#!/usr/bin/env python3
"""
Check a review-sheet body and wrap it into a mobile-friendly HTML page.

The body is the HTML fragment described in references/output-template.md.
The script refuses to build (exit 1) and lists every problem when the body
breaks a rule, so a broken sheet never reaches a child silently.

Examples:
    python scripts/build_worksheet.py --title "Fraction of a remainder" --body body.html
    cat body.html | python scripts/build_worksheet.py --title "..." --body - --out-dir out
    python scripts/build_worksheet.py --title "..." --body body.html --check-only

Standard library only; Python 3.8+.
"""

import argparse
import datetime as _dt
import html
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATE = SKILL_DIR / "assets" / "template.html"
STYLE = SKILL_DIR / "assets" / "memphis.css"
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

REQUIRED_SECTIONS = ["question", "topic", "diagnosis", "insight", "solution", "practice"]
PRACTICE_COUNT = 2
MIN_SVG_FONT = 22  # user units in a 600-wide viewBox (~13 px on a phone); smaller is unreadable
VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "source", "track", "wbr",
}
# Tags whose balance we check; SVG children are checked by the XML parser.
CHECKED_TAGS = {
    "section", "article", "div", "details", "summary", "figure", "figcaption",
    "ol", "ul", "li", "p", "table", "tr", "td", "th", "svg", "header", "span",
    "strong", "em", "h2", "h3",
}
FORBIDDEN_TAG_RE = re.compile(r"<\s*(script|iframe|object|embed|link|style|meta|base|form)\b", re.I)
EVENT_ATTR_RE = re.compile(r"\son[a-z]+\s*=", re.I)
EXTERNAL_SRC_RE = re.compile(r"\s(?:src|href)\s*=\s*[\"']?\s*(?:https?:|//|javascript:)", re.I)
SVG_BLOCK_RE = re.compile(r"<svg\b.*?</svg\s*>", re.I | re.S)
# "$" followed by LaTeX-looking content and another "$" on the same line.
# Checked after removing \( ... \) and \[ ... \] spans, so money amounts next
# to proper maths ("$12 for \(3\) pens and $4") are not flagged.
DOLLAR_MATH_RE = re.compile(r"\$[^$\n]*(?:\\[A-Za-z]+|\^|_\{)[^$\n]*\$")
PROPER_MATH_RE = re.compile(r"\\\(.*?\\\)|\\\[.*?\\\]")
UNESCAPED_PERCENT_RE = re.compile(r"(?<!\\)%")
FONT_SIZE_RE = re.compile(r"font-size\s*[=:]\s*[\"']?\s*([0-9.]+)")


class _BalanceChecker(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.errors = []

    def handle_starttag(self, tag, attrs):
        if tag in VOID_TAGS or tag not in CHECKED_TAGS:
            return
        if tag == "p" and self.stack and self.stack[-1] == "p":
            # An unclosed <p> before a new one: HTML auto-closes it, but flag it.
            self.errors.append("unclosed <p> before line %d" % self.getpos()[0])
            self.stack.pop()
        self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        return

    def handle_endtag(self, tag):
        if tag not in CHECKED_TAGS:
            return
        if tag not in self.stack:
            self.errors.append("stray </%s> at line %d" % (tag, self.getpos()[0]))
            return
        while self.stack:
            top = self.stack.pop()
            if top == tag:
                break
            self.errors.append("<%s> not closed before </%s> at line %d" % (top, tag, self.getpos()[0]))


def _label_boxes(root):
    """Approximate boxes of <text> labels (inherited font-size/text-anchor; transforms are skipped)."""
    boxes = []

    def walk(node, inherited):
        attrs = dict(inherited)
        for key in ("font-size", "text-anchor"):
            if node.get(key):
                attrs[key] = node.get(key)
        if node.get("transform"):
            return
        tag = node.tag.split("}")[-1]
        if tag == "text":
            text = "".join(node.itertext()).strip()
            try:
                x, y = float(node.get("x")), float(node.get("y"))
                size = float(re.sub(r"[^0-9.]", "", attrs.get("font-size", "16")) or 16)
            except (TypeError, ValueError):
                return
            width = 0.58 * size * max(len(text), 1)
            anchor = attrs.get("text-anchor", "start")
            left = x - width / 2 if anchor == "middle" else (x - width if anchor == "end" else x)
            boxes.append((text, left, y - 0.72 * size, left + width, y + 0.18 * size))
            return
        for child in node:
            walk(child, attrs)

    walk(root, {})
    return boxes


def _label_problems(root):
    problems = []
    box = (root.get("viewBox") or "").replace(",", " ").split()
    try:
        x0, y0, w, h = (float(v) for v in box)
    except ValueError:
        return problems
    boxes = _label_boxes(root)
    for text, l, t, r, b in boxes:
        if l < x0 - 2 or t < y0 - 2 or r > x0 + w + 2 or b > y0 + h + 2:
            problems.append('has label "%s" running outside its viewBox' % text[:20])
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, c = boxes[i], boxes[j]
            overlap_w = min(a[3], c[3]) - max(a[1], c[1])
            overlap_h = min(a[4], c[4]) - max(a[2], c[2])
            if overlap_w > 3 and overlap_h > 3:
                problems.append('has labels "%s" and "%s" overlapping' % (a[0][:15], c[0][:15]))
    return problems


def _check_svgs(body):
    problems = []
    for i, match in enumerate(SVG_BLOCK_RE.finditer(body), 1):
        block = match.group(0)
        label = "SVG #%d" % i
        if "xmlns=" not in block.split(">", 1)[0]:
            block_for_parse = block.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1)
        else:
            block_for_parse = block
        try:
            root = ET.fromstring(block_for_parse)
        except ET.ParseError as exc:
            problems.append("%s is not well-formed XML: %s" % (label, exc))
            continue
        if not root.get("viewBox"):
            problems.append("%s has no viewBox (needed so it scales on phones)" % label)
        if root.get("width") or root.get("height"):
            problems.append("%s sets width/height; remove them and rely on viewBox" % label)
        if "\\(" in block or "\\[" in block:
            problems.append("%s contains LaTeX; SVG labels must be plain text (e.g. 30°, √2, x²)" % label)
        if not list(root):
            problems.append("%s is empty" % label)
        problems.extend("%s %s" % (label, msg) for msg in _label_problems(root))
        small = sorted({float(v) for v in FONT_SIZE_RE.findall(block) if float(v) < MIN_SVG_FONT})
        if small:
            problems.append("%s uses font-size %s; minimum is %d so labels stay readable on a phone"
                            % (label, ", ".join("%g" % s for s in small), MIN_SVG_FONT))
    opened = len(re.findall(r"<svg\b", body, re.I))
    closed = len(re.findall(r"</svg\s*>", body, re.I))
    if opened != closed:
        problems.append("found %d <svg> but %d </svg>" % (opened, closed))
    return problems


KATEX_BLOCK_RE = re.compile(r"<!--KATEX-->.*?<!--/KATEX-->\n?", re.S)
CJK_RE = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")
UNKIND_RE = re.compile(r"\b(careless|carelessly|silly|lazy|stupid|dumb|obviously)\b", re.I)
ANSWER_RE = re.compile(r"<p\b[^>]*class\s*=\s*[\"'][^\"']*\banswer\b", re.I)


def _count_parts(fragment):
    """Number of distinct (a), (b), ... question parts, ignoring anything inside SVG."""
    text = re.sub(r"<svg\b.*?</svg\s*>", "", fragment, flags=re.I | re.S)
    return len(set(re.findall(r"\(([a-e])\)\s*(?:<[^>]+>\s*)*[A-Z]", text)))


def _section(body, name):
    m = re.search(r"<section\b[^>]*\bid\s*=\s*[\"']%s[\"'].*?</section\s*>" % name, body, re.I | re.S)
    return m.group(0) if m else ""


def check_body(body, forbid=()):
    """Return a list of human-readable problems; empty means the body is fine.

    forbid: strings (e.g. the child's name, class, school seen in the photo) that must not appear.
    """
    problems = []
    if not body or not body.strip():
        return ["body is empty"]
    visible = html.unescape(re.sub(r"<[^>]+>", " ", body))  # text only: attribute values like #e6e6e6 don't count
    for item in forbid:
        item = item.strip()
        if item and re.search(r"(?<![A-Za-z0-9])%s(?![A-Za-z0-9])" % re.escape(item), visible, re.I):
            problems.append('personal detail "%s" appears on the sheet; remove it' % item)

    for name in REQUIRED_SECTIONS:
        if not re.search(r"<section\b[^>]*\bid\s*=\s*[\"']%s[\"']" % name, body, re.I):
            problems.append('missing <section id="%s">' % name)

    practice = _section(body, "practice")
    if practice:
        articles = re.findall(r"<article\b[^>]*class\s*=\s*[\"'][^\"']*practice-q[^\"']*[\"'].*?</article\s*>",
                              practice, re.I | re.S)
        if len(articles) != PRACTICE_COUNT:
            problems.append('practice section has %d <article class="practice-q">; need exactly %d'
                            % (len(articles), PRACTICE_COUNT))
        for i, art in enumerate(articles, 1):
            details = re.findall(r"<details\b.*?</details\s*>", art, re.I | re.S)
            if len(details) != 1:
                problems.append("practice %d needs exactly one <details> solution block (found %d)" % (i, len(details)))
            elif not ANSWER_RE.search(details[0]):
                problems.append('practice %d solution has no <p class="answer">' % i)
            else:
                stem = art[:art.lower().index("<details")]
                n_parts = _count_parts(stem)
                if n_parts >= 2 and len(ANSWER_RE.findall(details[0])) < n_parts:
                    problems.append('practice %d has %d parts but %d <p class="answer"> in its solution; give one per part'
                                    % (i, n_parts, len(ANSWER_RE.findall(details[0]))))
    solution = _section(body, "solution")
    if solution and not ANSWER_RE.search(solution):
        problems.append('solution section has no <p class="answer">')

    positions = []
    for name in REQUIRED_SECTIONS:
        m = re.search(r"<section\b[^>]*\bid\s*=\s*[\"']%s[\"']" % name, body, re.I)
        if m:
            positions.append((m.start(), name))
    if [n for _, n in sorted(positions)] != [n for _, n in positions]:
        problems.append("sections are out of order; use: " + ", ".join(REQUIRED_SECTIONS))
    if not re.search(r"<header\b[^>]*class\s*=\s*[\"'][^\"']*sheet-meta", body, re.I):
        problems.append('missing <header class="sheet-meta"> with the level/topic tags')

    check = re.search(r"<div\b[^>]*class\s*=\s*[\"'][^\"']*\bcheck\b[^\"']*[\"'][^>]*>(.*?)</div\s*>", body, re.I | re.S)
    if check:
        text = re.sub(r"<[^>]+>", "", check.group(1)).strip()
        if not text.startswith("\u26a0 For the adult"):
            problems.append('the check box must start with "\u26a0 For the adult:"')
        question_at = re.search(r"<section\b[^>]*\bid\s*=\s*[\"']question[\"']", body, re.I)
        if question_at and check.start() > question_at.start():
            problems.append("the check box must come before the question section (under the header)")

    question = _section(body, "question")
    if re.search(r"<text\b[^>]*fill\s*=\s*[\"']#b03a2e[\"']", question, re.I):
        problems.append('the question figure has a red "?" or highlight; reproduce the original figure only')
    if check and re.search(r"answer key|\bkey\b", check.group(1), re.I):
        if not re.search(r"\bkey\b", _section(body, "solution"), re.I):
            problems.append("the check box says the answer key disagrees; add one calm line about it "
                            "for the child at the end of the worked solution")
    n_parts = _count_parts(question)
    solution_answers = len(ANSWER_RE.findall(_section(body, "solution")))
    if n_parts >= 2 and solution_answers < n_parts:
        problems.append("the question has %d parts but the solution has %d <p class=\"answer\">; give one per part"
                        % (n_parts, solution_answers))

    child_part = re.sub(r"<section\b[^>]*\bid\s*=\s*[\"']parent-note[\"'].*?</section\s*>", "", body,
                        flags=re.I | re.S)
    if CJK_RE.search(child_part):
        problems.append("Chinese text outside <section id=\"parent-note\">; the child's sections are English only")
    unkind = sorted({w.lower() for w in UNKIND_RE.findall(SVG_BLOCK_RE.sub("", child_part))})
    if unkind:
        problems.append("unkind or discouraging words for a child: " + ", ".join(unkind))

    if FORBIDDEN_TAG_RE.search(body):
        problems.append("body contains a forbidden tag (script/iframe/object/embed/link/style/meta/base/form)")
    if EVENT_ATTR_RE.search(body):
        problems.append("body contains an on* event attribute")
    if EXTERNAL_SRC_RE.search(body):
        problems.append("body links to an external or javascript: URL; keep the sheet self-contained")

    text_only = SVG_BLOCK_RE.sub("", body)
    for left, right in (("\\(", "\\)"), ("\\[", "\\]")):
        if text_only.count(left) != text_only.count(right):
            problems.append("unbalanced maths delimiters: %d '%s' vs %d '%s'"
                            % (text_only.count(left), left, text_only.count(right), right))
    for line_no, line in enumerate(text_only.splitlines(), 1):
        if DOLLAR_MATH_RE.search(PROPER_MATH_RE.sub("", line)):
            problems.append("line %d uses $...$ for maths; use \\( ... \\) because $ means dollars: %s"
                            % (line_no, line.strip()[:80]))
        if "$$" in line:
            problems.append("line %d uses $$; use \\[ ... \\] for display maths" % line_no)
        for span in PROPER_MATH_RE.findall(line):
            if re.search(r"<[A-Za-z/!?]", span):
                problems.append("line %d has a raw < inside maths (read as an HTML tag); write \\lt or &lt;: %s"
                                % (line_no, span[:60]))
            if UNESCAPED_PERCENT_RE.search(span):
                problems.append("line %d has %% inside maths; write \\%% (a bare %% starts a LaTeX comment): %s"
                                % (line_no, span[:60]))

    problems.extend(_check_svgs(body))

    checker = _BalanceChecker()
    checker.feed(text_only)
    checker.close()
    problems.extend(checker.errors)
    for tag in checker.stack:
        problems.append("<%s> is never closed" % tag)
    return problems


RULE_WORDS_RE = re.compile(
    r"\b(always|never|means|mean|whenever|every|any|if|unless|remember|rule|must|should|cannot|can't|"
    r"don't|do not|is called|is the same as|the same as|so you|so the|check)\b", re.I)


def general_statements(body):
    """Sentences that read like general rules, tips or definitions, for the author to test.

    Not a check: the builder cannot judge truth. It lists every sentence of the key insight, plus
    rule-like sentences elsewhere in the child's sections that contain no specific number (a sentence
    with no number from this question claims something general), so each can be tested for a
    counter-case before the sheet is handed over.
    """
    child = re.sub(r"<section\b[^>]*\bid\s*=\s*[\"']parent-note[\"'].*?</section\s*>", " ", body, flags=re.I | re.S)
    child = re.sub(r"<svg\b.*?</svg\s*>", " ", child, flags=re.I | re.S)

    def sentences(fragment):
        text = re.sub(r"</?(li|p|h2|h3|div|summary|ol|ul|figcaption|section|article|details)\b[^>]*>", "\n", fragment,
                      flags=re.I)
        text = html.unescape(re.sub(r"<[^>]+>", " ", text))
        out = []
        for line in text.split("\n"):
            for s in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", line).strip()):
                if len(s) >= 25:
                    out.append(s)
        return out

    found = sentences(_section(child, "insight"))
    for s in sentences(child):
        plain = re.sub(r"\\\(.*?\\\)|\\\[.*?\\\]", " ", s)
        if s.lower().startswith("check"):
            continue  # substitution checks are specific, not general claims
        if s not in found and RULE_WORDS_RE.search(plain) and not re.search(r"\d", plain):
            found.append(s)
    return found[:25]


def slugify(title):
    slug = re.sub(r"[^A-Za-z0-9]+", "-", title).strip("-").lower()
    slug = re.sub(r"-{2,}", "-", slug)[:80].strip("-")
    if len(slug) < 3:
        slug = "review-sheet-" + _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    return slug + ".html"


def build_page(title, body, lang="en", app_bar=""):
    template = TEMPLATE.read_text(encoding="utf-8")
    if "\\(" not in body and "\\[" not in body:
        # No maths on the page: drop KaTeX so the sheet works offline without a warning.
        template = KATEX_BLOCK_RE.sub("", template)
    else:
        template = template.replace("<!--KATEX-->", "").replace("<!--/KATEX-->", "")
    generated = "Created " + _dt.date.today().isoformat() + "."
    page = template.replace("{{LANG}}", html.escape(lang, quote=True))
    page = page.replace("{{TITLE}}", html.escape(title.strip()))
    page = page.replace("{{GENERATED}}", generated)
    page = page.replace("{{STYLE}}", STYLE.read_text(encoding="utf-8"))
    page = page.replace("{{APPBAR}}", app_bar)
    return page.replace("{{BODY}}", body.strip())


def preview_page(page):
    """Phone-width copy with every <details> open, for screenshots (browsers often refuse windows < 500 px)."""
    page = re.sub(r"<details\b(?![^>]*\bopen\b)", "<details open", page)
    preview_style = (
        "  html, body { width: 390px; overflow-x: hidden; }\n"
        "  .sheet-tabs { display: none !important; }\n"
        "  .sheet-panel[hidden] { display: block !important; }\n"
    )
    return page.replace("</style>", preview_style + "</style>", 1)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check and build a Singapore maths review sheet (HTML).")
    parser.add_argument("--title", required=True, help="Sheet title, e.g. 'Fraction of a remainder (before and after)'")
    parser.add_argument("--body", required=True, help="Path to the body HTML fragment, or - for stdin")
    parser.add_argument("--out-dir", default=".", help="Where to write the page (default: current directory)")
    parser.add_argument("--filename", help="Output file name (default: made from the title)")
    parser.add_argument("--lang", default="en", help="Page language (default: en)")
    parser.add_argument("--check-only", action="store_true", help="Only check the body; write nothing")
    parser.add_argument("--forbid", default="",
                        help="Comma-separated personal details from the photo (name, class, school) that must not appear")
    parser.add_argument("--preview", action="store_true",
                        help="Also write <name>.preview.html: 390 px wide with every solution open, for a screenshot")
    parser.add_argument("--record-student", help="Save the built sheet to the local SQLite mistake book under this student alias")
    parser.add_argument("--db", help="SQLite mistake-book path (default: SG_MISTAKE_DB or ~/.sg-math-mistake-review/mistakes.db)")
    args = parser.parse_args(argv)

    try:
        body = sys.stdin.read() if args.body == "-" else Path(args.body).read_text(encoding="utf-8")
    except OSError as exc:
        print("Error reading body: %s" % exc, file=sys.stderr)
        return 2

    forbid = [s for s in args.forbid.split(",") if s.strip()]
    problems = check_body(body, forbid)
    if not args.title.strip():
        problems.append("title is empty")
    if problems:
        print("NOT BUILT - fix these and run again:", file=sys.stderr)
        for p in problems:
            print("  - " + p, file=sys.stderr)
        return 1
    statements = general_statements(body)
    if statements:
        print("TEST THESE GENERAL STATEMENTS (find a counter-case for each, including this sheet's practice"
              " questions; add the missing condition or delete the sentence):")
        for s in statements:
            print("  ? " + s)
    if args.check_only:
        print("OK: body passes all checks")
        return 0

    out_dir = Path(args.out_dir)
    filename = args.filename or slugify(args.title)
    if not filename.endswith(".html"):
        filename += ".html"
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / filename
        page = build_page(args.title, body, args.lang)
        out_path.write_text(page, encoding="utf-8")
        if args.preview:
            preview_path = out_dir / (filename[:-len(".html")] + ".preview.html")
            preview_path.write_text(preview_page(page), encoding="utf-8")
    except OSError as exc:
        print("Error writing page: %s" % exc, file=sys.stderr)
        return 2
    print("Built: %s" % out_path)
    if args.record_student:
        try:
            from mistake_store import save_worksheet
            mistake_id = save_worksheet(
                title=args.title,
                body_html=body,
                student=args.record_student,
                db_path=args.db,
                validate=False,
            )
        except Exception as exc:  # keep the sheet usable even if the local book is unavailable
            print("Warning: sheet built, but saving to the mistake book failed: %s" % exc, file=sys.stderr)
        else:
            print("Recorded in mistake book: #%s (%s)" % (mistake_id, args.record_student))
    if args.preview:
        print("Preview (390 px, solutions open): %s" % preview_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
