"""Tests for sg-math-mistake-review/scripts/build_worksheet.py (stdlib unittest).

Run: python3 -m unittest discover -s tests -v
"""

import importlib.util
import io
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "sg-math-mistake-review"
SCRIPT = SKILL / "scripts" / "build_worksheet.py"
if str(SKILL / "scripts") not in sys.path:
    sys.path.insert(0, str(SKILL / "scripts"))

spec = importlib.util.spec_from_file_location("build_worksheet", SCRIPT)
bw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bw)


def example_bodies():
    text = (SKILL / "references" / "output-template.md").read_text(encoding="utf-8")
    blocks = re.findall(r"```html\n(.*?)```", text, re.S)
    assert len(blocks) >= 2, "output-template.md should have a primary and a secondary example"
    return blocks


def example_body():
    """The primary example (first block): used as the base for mutation tests."""
    return example_bodies()[0]


class ExampleBodyTest(unittest.TestCase):
    def test_every_documented_example_passes(self):
        for i, body in enumerate(example_bodies()):
            self.assertEqual(bw.check_body(body), [], "example %d" % i)


class CheckBodyTest(unittest.TestCase):
    def setUp(self):
        self.good = example_body()

    def problems_for(self, body):
        return "\n".join(bw.check_body(body))

    def test_empty(self):
        self.assertEqual(bw.check_body("   "), ["body is empty"])

    def test_missing_section(self):
        body = self.good.replace('id="diagnosis"', 'id="whatever"')
        self.assertIn('missing <section id="diagnosis">', self.problems_for(body))

    def test_dollar_math_flagged(self):
        body = self.good.replace("<p>Skill tested:", "<p>Area is $x^2$ here. Skill tested:")
        self.assertIn("uses $...$ for maths", self.problems_for(body))

    def test_double_dollar_flagged(self):
        body = self.good.replace("<p>Skill tested:", "<p>$$x+1$$ Skill tested:")
        self.assertIn("uses $$", self.problems_for(body))

    def test_money_next_to_maths_not_flagged(self):
        line = "<p>Ali paid $12 for \\(3\\) pens and $4 for \\(\\frac{1}{2}\\) kg of rice.</p>"
        body = self.good.replace("<p>Skill tested:", line + "<p>Skill tested:")
        self.assertEqual(bw.check_body(body), [])

    def test_unbalanced_delimiters(self):
        body = self.good.replace("<p>Skill tested:", "<p>\\( x + 1</p><p>Skill tested:")
        self.assertIn("unbalanced maths delimiters", self.problems_for(body))

    def test_malformed_svg(self):
        body = self.good.replace('<rect x="40" y="62" width="130" height="50" fill="#e6e6e6"/>',
                                 '<rect x="40" y="62" width="130" height="50" fill="#e6e6e6">')
        self.assertIn("not well-formed XML", self.problems_for(body))

    def test_svg_needs_viewbox_and_no_fixed_size(self):
        body = self.good.replace('<svg viewBox="0 0 600 190"', '<svg width="600" height="190"')
        out = self.problems_for(body)
        self.assertIn("has no viewBox", out)
        self.assertIn("sets width/height", out)

    def test_latex_inside_svg(self):
        body = self.good.replace(">remainder</text>", ">\\(r\\)</text>")
        self.assertIn("contains LaTeX", self.problems_for(body))

    def test_script_and_events_rejected(self):
        body = self.good.replace("<p>Skill tested:", "<script>alert(1)</script><p onclick=\"x()\">Skill tested:")
        out = self.problems_for(body)
        self.assertIn("forbidden tag", out)
        self.assertIn("on* event attribute", out)

    def test_external_link_rejected(self):
        body = self.good.replace("<p>Skill tested:", '<p><a href="https://example.com">x</a> Skill tested:')
        self.assertIn("external or javascript: URL", self.problems_for(body))

    def test_practice_needs_two_solutions(self):
        start = self.good.index('<article class="practice-q">', self.good.index("Practice 1") - 200)
        second = self.good.index('<article class="practice-q">', start + 10)
        end = self.good.index("</article>", second) + len("</article>")
        body = self.good[:second] + self.good[end:]
        self.assertIn("need exactly 2", self.problems_for(body))

    def test_three_practice_questions_rejected(self):
        start = self.good.index('<article class="practice-q">')
        end = self.good.index("</article>", start) + len("</article>")
        body = self.good[:end] + self.good[start:end] + self.good[end:]
        self.assertIn("need exactly 2", self.problems_for(body))

    def test_practice_solution_needs_answer(self):
        body = self.good.replace('<p class="answer">He had 240 stickers at first.</p>', "<p>He had 240.</p>")
        self.assertIn('practice 1 solution has no <p class="answer">', self.problems_for(body))

    def test_solution_needs_answer(self):
        body = self.good.replace('<p class="answer">She had $180 at first.</p>', "<p>She had $180 at first.</p>")
        self.assertIn('solution section has no <p class="answer">', self.problems_for(body))

    def test_percent_inside_maths_flagged(self):
        body = self.good.replace("<p>Skill tested:", "<p>\\(2.5% \\div 2\\) and \\(10\\%\\) Skill tested:")
        out = self.problems_for(body)
        self.assertIn("% inside maths", out)
        self.assertEqual(out.count("% inside maths"), 1, out)

    def test_raw_less_than_in_maths(self):
        body = self.good.replace("<p>Skill tested:", "<p>\\(a<b\\) and \\(a \\lt b\\) and \\(1 < 2\\). Skill tested:")
        out = self.problems_for(body)
        self.assertIn("raw < inside maths", out)
        self.assertEqual(out.count("raw < inside maths"), 1, out)

    def test_small_svg_font_flagged(self):
        body = self.good.replace('font-size="26"', 'font-size="14"', 1)
        self.assertIn("font-size 14", self.problems_for(body))

    def test_chinese_outside_parent_note(self):
        body = self.good.replace("<p>Skill tested:", "<p>这是分数题。Skill tested:")
        self.assertIn("Chinese text outside", self.problems_for(body))

    def test_unkind_words(self):
        body = self.good.replace("<p>Skill tested:", "<p>That was a careless slip. Skill tested:")
        self.assertIn("unkind or discouraging words for a child: careless", self.problems_for(body))

    def test_sections_out_of_order(self):
        body = self.good.replace('id="topic"', 'id="tmp"').replace('id="insight"', 'id="topic"').replace('id="tmp"', 'id="insight"')
        self.assertIn("sections are out of order", self.problems_for(body))

    def test_header_required(self):
        body = self.good.replace('<header class="sheet-meta">', "<header>")
        self.assertIn('missing <header class="sheet-meta">', self.problems_for(body))

    def test_svg_label_outside_viewbox(self):
        body = self.good.replace('<text x="365" y="166">remainder</text>', '<text x="365" y="260">remainder</text>')
        self.assertIn("outside its viewBox", self.problems_for(body))

    def test_check_box_rules(self):
        header_end = self.good.index("</header>") + len("</header>")
        good_check = '<div class="check"><p>\u26a0 For the adult: I read the last amount as $45.</p></div>'
        ok = self.good[:header_end] + good_check + self.good[header_end:]
        self.assertEqual(bw.check_body(ok), [])
        bad_prefix = ok.replace("\u26a0 For the adult:", "Note:")
        self.assertIn("must start with", self.problems_for(bad_prefix))
        misplaced = self.good.replace("</section>\n\n<section id=\"topic\">",
                                      "</section>\n" + good_check + "\n<section id=\"topic\">", 1)
        self.assertIn("must come before the question", self.problems_for(misplaced))

    def test_wrong_key_needs_child_line(self):
        header_end = self.good.index("</header>") + len("</header>")
        key_check = '<div class="check"><p>\u26a0 For the adult: the answer key says $540; it is wrong.</p></div>'
        body = self.good[:header_end] + key_check + self.good[header_end:]
        self.assertIn("add one calm line", self.problems_for(body))
        fixed = body.replace('<p class="answer">She had $180 at first.</p>',
                             '<p class="answer">She had $180 at first.</p><p>Your answer key says $540. That takes 2/3 of the whole, so it is not right.</p>')
        self.assertEqual(bw.check_body(fixed), [])

    def test_red_mark_in_question_figure(self):
        fig = '<figure class="diagram"><svg viewBox="0 0 600 200" xmlns="http://www.w3.org/2000/svg"><text x="300" y="100" font-size="26" fill="#b03a2e">?</text></svg></figure>'
        body = self.good.replace("</div>\n</section>", "</div>\n" + fig + "\n</section>", 1)
        self.assertIn('question figure has a red "?"', self.problems_for(body))

    def test_multi_part_needs_answer_per_part(self):
        sec = bw.check_body(example_bodies()[1])
        self.assertEqual(sec, [])
        body = example_bodies()[1].replace('<p class="answer">BC = 8.75 cm (3 s.f.)</p>', "<p>BC = 8.75 cm</p>")
        self.assertIn("has 2 parts but the solution has 1", "\n".join(bw.check_body(body)))

    def test_practice_parts_need_answer_each(self):
        sec = example_bodies()[1]
        body = sec.replace('<p class="answer">Area = 42.8 cm² (3 s.f.)</p>', "<p>Area = 42.8 cm²</p>")
        self.assertIn("practice 1 has 2 parts but 1", "\n".join(bw.check_body(body)))

    def test_overlapping_labels(self):
        body = self.good.replace('<text x="235" y="95">shoes</text>', '<text x="245" y="95">shoes</text><text x="250" y="97">bag</text>')
        self.assertIn("overlapping", self.problems_for(body))

    def test_forbidden_personal_details(self):
        body = self.good.replace("<p>Skill tested:", "<p>Tan Wei Ling, 6E. Skill tested:")
        out = "\n".join(bw.check_body(body, ["tan wei ling", " 6E", "Rosewood"]))
        self.assertIn('"tan wei ling"', out)
        self.assertIn('"6E"', out)
        self.assertNotIn("Rosewood", out)

    def test_unclosed_tag(self):
        body = self.good.replace("</details>", "", 1)
        out = self.problems_for(body)
        self.assertTrue("not closed" in out or "never closed" in out, out)


class BuildTest(unittest.TestCase):
    def test_build_writes_page_with_escaped_title(self):
        with tempfile.TemporaryDirectory() as tmp:
            body_path = Path(tmp) / "body.html"
            body_path.write_text(example_body(), encoding="utf-8")
            out = io.StringIO()
            with redirect_stdout(out):
                code = bw.main(["--title", "Fractions <of> a remainder", "--body", str(body_path), "--out-dir", tmp])
            self.assertEqual(code, 0)
            page = (Path(tmp) / "fractions-of-a-remainder.html").read_text(encoding="utf-8")
            self.assertIn("<title>Fractions &lt;of&gt; a remainder</title>", page)
            self.assertNotIn("{{", page)
            self.assertIn('id="question"', page)
            self.assertIn("renderMathInElement", page)

    def test_build_refuses_bad_body(self):
        with tempfile.TemporaryDirectory() as tmp:
            body_path = Path(tmp) / "body.html"
            body_path.write_text("<p>nothing</p>", encoding="utf-8")
            err = io.StringIO()
            with redirect_stderr(err):
                code = bw.main(["--title", "x", "--body", str(body_path), "--out-dir", tmp])
            self.assertEqual(code, 1)
            self.assertIn("NOT BUILT", err.getvalue())
            self.assertEqual([p.name for p in Path(tmp).iterdir()], ["body.html"])

    def test_check_only_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            body_path = Path(tmp) / "body.html"
            body_path.write_text(example_body(), encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                code = bw.main(["--title", "T", "--body", str(body_path), "--out-dir", tmp, "--check-only"])
            self.assertEqual(code, 0)
            self.assertEqual([p.name for p in Path(tmp).iterdir()], ["body.html"])

    def test_katex_dropped_when_no_maths(self):
        no_maths = bw.build_page("T", "<p>plain</p>")
        self.assertNotIn("cdnjs", no_maths)
        self.assertNotIn("renderMathInElement", no_maths)
        self.assertNotIn("no-katex\" id", no_maths)
        self.assertNotIn("<!--", no_maths)
        with_maths = bw.build_page("T", "<p>\\(x\\)</p>")
        self.assertIn("katex.min.js", with_maths)
        self.assertNotIn("<!--KATEX", with_maths)

    def test_preview_written_with_solutions_open(self):
        with tempfile.TemporaryDirectory() as tmp:
            body_path = Path(tmp) / "body.html"
            body_path.write_text(example_body(), encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                code = bw.main(["--title", "Pre view", "--body", str(body_path), "--out-dir", tmp, "--preview",
                                "--forbid", "Tan Wei Ling,6E"])
            self.assertEqual(code, 0)
            preview = (Path(tmp) / "pre-view.preview.html").read_text(encoding="utf-8")
            self.assertNotIn("<details>", preview)
            self.assertIn("<details open>", preview)
            self.assertIn("width: 390px", preview)
            self.assertIn(".sheet-panel[hidden] { display: block !important; }", preview)

    def test_general_statements_listed(self):
        found = bw.general_statements(example_body())
        self.assertTrue(any("of the remainder" in f.lower() for f in found), found)   # the key insight, always listed
        self.assertFalse(any("家长" in f or "错因" in f for f in found), found)  # parent note excluded

    def test_slug_fallback_for_non_ascii_title(self):
        self.assertTrue(bw.slugify("分数应用题").startswith("review-sheet-"))
        self.assertEqual(bw.slugify("Sec 3: Circle   properties!"), "sec-3-circle-properties.html")

    def test_build_page_inlines_theme_and_can_add_app_bar(self):
        page = bw.build_page(
            "T", example_body(),
            app_bar='<div class="study-bar" data-mistake-id="7"></div>',
        )
        self.assertIn('data-mistake-id="7"', page)
        self.assertIn("initSheetTabs", page)
        self.assertIn(".sheet-tabs", page)
        self.assertIn("--yellow", page)
        self.assertNotIn("{{", page)

    def test_build_can_record_to_sqlite(self):
        with tempfile.TemporaryDirectory() as tmp:
            body_path = Path(tmp) / "body.html"
            body_path.write_text(example_body(), encoding="utf-8")
            db_path = Path(tmp) / "mistakes.db"
            out = io.StringIO()
            with redirect_stdout(out):
                code = bw.main([
                    "--title", "Recorded sheet", "--body", str(body_path),
                    "--out-dir", tmp, "--record-student", "Child A", "--db", str(db_path),
                ])
            self.assertEqual(code, 0)
            self.assertIn("Recorded in mistake book", out.getvalue())
            import mistake_store as store
            rows = store.list_mistakes("Child A", db_path=db_path)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["title"], "Recorded sheet")


if __name__ == "__main__":
    unittest.main()
