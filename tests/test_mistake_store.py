"""Tests for the local SQLite mistake book (stdlib unittest).

Run: python3 -m unittest discover -s tests -v
"""

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "sg-math-mistake-review" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import mistake_store as store


def example_bodies():
    text = (ROOT / "sg-math-mistake-review" / "references" / "output-template.md").read_text(encoding="utf-8")
    blocks = re.findall(r"```html\n(.*?)```", text, re.S)
    assert len(blocks) >= 2
    return blocks


class MetadataTest(unittest.TestCase):
    def test_extracts_tags_topic_skill_and_answer(self):
        meta = store.worksheet_metadata(example_bodies()[0])
        self.assertEqual(meta["level"], "Primary 5–6")
        self.assertEqual(meta["track"], "Standard Maths")
        self.assertEqual(meta["strand"], "Number & Algebra")
        self.assertEqual(meta["topic"], "Fractions")
        self.assertEqual(meta["skill_tested"], "knowing which whole each fraction is taken of.")
        self.assertEqual(meta["answer_text"], "She had $180 at first.")
        self.assertIn("You wrote", meta["diagnosis_text"])
        self.assertNotIn("What went wrong", meta["diagnosis_text"])
        self.assertNotIn("The question", meta["question_text"])
        self.assertEqual(meta["practices"][0]["answer_text"], "He had 240 stickers at first.")
        self.assertEqual(meta["practices"][1]["answer_text"], "She sold 126 buns altogether.")

    def test_visible_text_leaves_svg_labels_out(self):
        text = store.visible_text(
            '<p>Question here.</p><svg><text x="1" y="1">? label</text></svg><p>Second line.</p>'
        )
        self.assertEqual(text, "Question here.\nSecond line.")


class StoreTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.db = Path(self._tmp.name) / "mistakes.db"
        self.body = example_bodies()[0]
        self.mistake_id = store.save_worksheet(
            "Fraction of a remainder", self.body, student="Child A", db_path=self.db
        )

    def tearDown(self):
        self._tmp.cleanup()

    def test_save_list_and_retrieve(self):
        mistake = store.get_mistake(self.mistake_id, db_path=self.db)
        self.assertEqual(mistake["title"], "Fraction of a remainder")
        self.assertEqual(mistake["student_name"], "Child A")
        self.assertEqual(mistake["level"], "Primary 5–6")
        self.assertEqual(len(mistake["reviews"]), 0)
        students = store.list_students(db_path=self.db)
        self.assertEqual(students[0]["name"], "Child A")
        self.assertEqual(students[0]["mistakes"], 1)
        self.assertEqual(store.list_mistakes("Child A", db_path=self.db)[0]["id"], self.mistake_id)
        self.assertEqual(store.list_mistakes("Other", db_path=self.db), [])

    def test_review_history_and_latest_status(self):
        store.record_review(self.mistake_id, "needs_practice", db_path=self.db)
        store.record_review(self.mistake_id, "got_it", db_path=self.db)
        mistake = store.get_mistake(self.mistake_id, db_path=self.db)
        self.assertEqual(mistake["latest_result"], "got_it")
        self.assertEqual(len(mistake["reviews"]), 2)
        totals = store.get_summary("Child A", db_path=self.db)["totals"]
        self.assertEqual(totals, {"total": 1, "got_it": 1, "needs_practice": 0, "unreviewed": 0})
        with self.assertRaises(ValueError):
            store.record_review(self.mistake_id, "maybe", db_path=self.db)
        with self.assertRaises(ValueError):
            store.record_review(999, "got_it", db_path=self.db)

    def test_summary_groups_topics_and_skills(self):
        other_id = store.save_worksheet(
            "Area with the sine rule", example_bodies()[1], student="Child B", db_path=self.db
        )
        store.record_review(other_id, "needs_practice", db_path=self.db)
        summary = store.get_summary(db_path=self.db)
        self.assertEqual(summary["totals"]["total"], 2)
        self.assertEqual(summary["totals"]["needs_practice"], 1)
        self.assertEqual(summary["totals"]["unreviewed"], 1)
        self.assertEqual(summary["topics"][0]["needs_practice"], 1)
        self.assertTrue(any(skill["skill"].startswith("choosing the right tool") for skill in summary["skills"]))
        self.assertEqual(summary["topics"][0]["strand"], "Geometry & Measurement")

    def test_export_and_brief_include_records_and_prompt(self):
        store.record_review(self.mistake_id, "needs_practice", db_path=self.db)
        data = store.export_data("Child A", db_path=self.db)
        self.assertEqual(data["student"], "Child A")
        self.assertEqual(len(data["mistakes"]), 1)
        self.assertEqual(data["mistakes"][0]["practices"][0]["answer_text"], "He had 240 stickers at first.")
        self.assertEqual(data["mistakes"][0]["latest_result"], "needs_practice")
        self.assertEqual(data["students"][0]["name"], "Child A")
        json.dumps(data, ensure_ascii=False)
        brief = store.brief_markdown("Child A", db_path=self.db)
        self.assertIn("Fraction of a remainder", brief)
        self.assertIn("Suggested prompt for the LLM", brief)
        self.assertIn("What went wrong:", brief)
        self.assertIn("Latest review: Needs practice", brief)
        self.assertIn("请根据上面的错题记录", brief)

    def test_save_list_and_get_generated_paper(self):
        paper = {
            "title": "Targeted fractions practice",
            "instructions": "Show your working.",
            "level": "Primary 6",
            "track": "Standard Maths",
            "duration_minutes": 30,
            "total_marks": 10,
            "focus": [{"skill": "fraction of a remainder", "topic": "Fractions"}],
            "model": "test-model",
            "questions": [{
                "number": 1, "skill": "fraction of a remainder", "topic": "Fractions",
                "marks": 10, "question": "New question", "answer": "42", "explanation": "Because.",
            }],
        }
        paper_id = store.save_paper("Child A", paper, source_mistake_ids=[self.mistake_id], db_path=self.db)
        listed = store.list_papers("Child A", db_path=self.db)
        self.assertEqual(listed[0]["id"], paper_id)
        self.assertEqual(listed[0]["question_count"], 1)
        self.assertEqual(listed[0]["total_marks"], 10)
        self.assertEqual(listed[0]["focus"][0]["skill"], "fraction of a remainder")
        saved = store.get_paper(paper_id, db_path=self.db)
        self.assertEqual(saved["instructions"], "Show your working.")
        self.assertEqual(saved["questions"][0]["question"], "New question")
        self.assertEqual(saved["source_mistake_ids"], [self.mistake_id])
        self.assertEqual(store.list_papers("Child B", db_path=self.db), [])

    def test_invalid_body_is_refused_by_default(self):
        with self.assertRaises(ValueError):
            store.save_worksheet("Broken", "<p>not a sheet</p>", student="Child A", db_path=self.db)
        with self.assertRaises(ValueError):
            store.save_worksheet("", self.body, student="Child A", db_path=self.db)


if __name__ == "__main__":
    unittest.main()
