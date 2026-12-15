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

REQUIRED_SECTIONS = ["question", "topic", "diagnosis", "insight", "solution", "practice"]
PRACTICE_COUNT = 2
MIN_SVG_FONT = 20  # user units in a 600-wide viewBox; smaller is unreadable on a phone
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
        box = (root.get("viewBox") or "").replace(",", " ").split()
        if len(box) == 4:
            try:
                x0, y0, w, h = (float(v) for v in box)
            except ValueError:
                x0 = y0 = w = h = None
            if w:
                for attrs in TEXT_XY_RE.findall(block):
                    xm = re.search(r"\sx\s*=\s*[\"']([-0-9.]+)[\"']", attrs)
                    ym = re.search(r"\sy\s*=\s*[\"']([-0-9.]+)[\"']", attrs)
                    if xm and ym:
                        x, y = float(xm.group(1)), float(ym.group(1))
                        if not (x0 <= x <= x0 + w and y0 < y <= y0 + h):
                            problems.append("%s has a label at (%g, %g) outside its viewBox" % (label, x, y))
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
TEXT_XY_RE = re.compile(r"<text\b([^>]*)>", re.I)
ANSWER_RE = re.compile(r"<p\b[^>]*class\s*=\s*[\"'][^\"']*\banswer\b", re.I)


def _section(body, name):
    m = re.search(r"<section\b[^>]*\bid\s*=\s*[\"']%s[\"'].*?</section\s*>" % name, body, re.I | re.S)
    return m.group(0) if m else ""


def check_body(body):
    """Return a list of human-readable problems; empty means the body is fine."""
    problems = []
    if not body or not body.strip():
        return ["body is empty"]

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


def slugify(title):
    slug = re.sub(r"[^A-Za-z0-9]+", "-", title).strip("-").lower()
    slug = re.sub(r"-{2,}", "-", slug)[:80].strip("-")
    if len(slug) < 3:
        slug = "review-sheet-" + _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    return slug + ".html"


def build_page(title, body, lang="en"):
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
    return page.replace("{{BODY}}", body.strip())


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check and build a Singapore maths review sheet (HTML).")
    parser.add_argument("--title", required=True, help="Sheet title, e.g. 'Fraction of a remainder (before and after)'")
    parser.add_argument("--body", required=True, help="Path to the body HTML fragment, or - for stdin")
    parser.add_argument("--out-dir", default=".", help="Where to write the page (default: current directory)")
    parser.add_argument("--filename", help="Output file name (default: made from the title)")
    parser.add_argument("--lang", default="en", help="Page language (default: en)")
    parser.add_argument("--check-only", action="store_true", help="Only check the body; write nothing")
    args = parser.parse_args(argv)

    try:
        body = sys.stdin.read() if args.body == "-" else Path(args.body).read_text(encoding="utf-8")
    except OSError as exc:
        print("Error reading body: %s" % exc, file=sys.stderr)
        return 2

    problems = check_body(body)
    if not args.title.strip():
        problems.append("title is empty")
    if problems:
        print("NOT BUILT - fix these and run again:", file=sys.stderr)
        for p in problems:
            print("  - " + p, file=sys.stderr)
        return 1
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
        out_path.write_text(build_page(args.title, body, args.lang), encoding="utf-8")
    except OSError as exc:
        print("Error writing page: %s" % exc, file=sys.stderr)
        return 2
    print("Built: %s" % out_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
