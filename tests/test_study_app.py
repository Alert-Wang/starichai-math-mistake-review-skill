"""Tests for the local dashboard/server (stdlib unittest)."""

import json
import http.client
import os
import re
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "sg-math-mistake-review" / "scripts"
TESTS = Path(__file__).resolve().parent
for path in (SCRIPTS, TESTS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import mistake_store as store
import paper_generator
import study_app
from fake_llm import FakeLLM, isolated_extra_env, isolated_llm_env, sample_paper


def example_body():
    text = (ROOT / "sg-math-mistake-review" / "references" / "output-template.md").read_text(encoding="utf-8")
    return re.findall(r"```html\n(.*?)```", text, re.S)[0]


class DashboardRenderTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.db = Path(self._tmp.name) / "mistakes.db"
        self._llm_env = isolated_llm_env(Path(self._tmp.name) / "llm.json")
        self._llm_env.__enter__()
        self._extra_env = isolated_extra_env(
            capture_config=Path(self._tmp.name) / "capture.json",
            vision_config=Path(self._tmp.name) / "vision.json",
            upload_dir=Path(self._tmp.name) / "uploads",
        )
        self._extra_env.__enter__()
        self.mistake_id = store.save_worksheet(
            "Fraction of a remainder", example_body(), student="Child A", db_path=self.db
        )

    def tearDown(self):
        self._extra_env.__exit__(None, None, None)
        self._llm_env.__exit__(None, None, None)
        self._tmp.cleanup()

    def test_dashboard_renders_theme_tabs_and_records(self):
        page = study_app.render_dashboard(db_path=self.db, student="Child A")
        self.assertNotIn("{{", page)
        self.assertIn("Fraction of a remainder", page)
        self.assertIn('id="panel-mistakes"', page)
        self.assertIn('id="panel-topics"', page)
        self.assertIn('id="panel-uploads"', page)
        self.assertIn('id="tab-uploads"', page)
        self.assertIn('id="panel-papers"', page)
        self.assertIn('id="tab-papers"', page)
        self.assertNotIn('id="panel-llm"', page)
        self.assertNotIn("给大模型", page)
        self.assertIn('class="time-chart"', page)
        self.assertIn("错题时间分布", page)
        self.assertIn("chart-bar", page)
        self.assertIn('id="capture-pairing-code"', page)
        self.assertIn("视觉模型设置", page)
        self.assertIn("/mistake/%d" % self.mistake_id, page)
        self.assertIn("memphis", page.lower())
        self.assertIn("selected>Child A", page)

    def test_time_chart_groups_recent_mistakes_by_day_and_status(self):
        now = study_app._dt.datetime.now().astimezone()
        today = now.date()
        yesterday = today - study_app._dt.timedelta(days=1)
        older = now - study_app._dt.timedelta(days=20)
        rows = study_app._time_chart_rows(
            [
                {"created_at": (now - study_app._dt.timedelta(days=1)).isoformat(),
                 "latest_result": "got_it"},
                {"created_at": (now - study_app._dt.timedelta(days=1)).isoformat(),
                 "latest_result": "needs_practice"},
                {"created_at": (now - study_app._dt.timedelta(days=1)).isoformat(),
                 "latest_result": None},
                {"created_at": now.isoformat(), "latest_result": "needs_practice"},
                {"created_at": older.isoformat(), "latest_result": "got_it"},
            ],
            today=today,
        )
        self.assertEqual(len(rows), study_app.TIME_CHART_DAYS)
        self.assertEqual(rows[-2]["date"], yesterday)
        self.assertEqual(rows[-2]["total"], 3)
        self.assertEqual(rows[-2]["got_it"], 1)
        self.assertEqual(rows[-2]["needs_practice"], 1)
        self.assertEqual(rows[-2]["unreviewed"], 1)
        self.assertEqual(rows[-1]["total"], 1)
        self.assertEqual(sum(row["total"] for row in rows), 4)
        self.assertNotIn(older.date(), [row["date"] for row in rows])

    def test_sheet_has_app_bar_and_interactive_script(self):
        page = study_app.render_sheet(store.get_mistake(self.mistake_id, db_path=self.db), db_path=self.db)
        self.assertNotIn("{{", page)
        self.assertIn('class="study-bar"', page)
        self.assertIn('data-mistake-id="%d"' % self.mistake_id, page)
        self.assertIn("data-review-result=", page)
        self.assertIn("initSheetTabs", page)
        self.assertIn("Status: New", page)
        self.assertNotIn("Status: Got it", page)

    def test_dashboard_with_no_records_shows_empty_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            page = study_app.render_dashboard(db_path=Path(tmp) / "empty.db")
        self.assertNotIn("{{", page)
        self.assertIn("还没有错题记录", page)
        self.assertIn("--record-student", page)

    def test_student_filter_and_escaping(self):
        store.save_worksheet(
            "Another mistake", example_body(), student="Child B", db_path=self.db
        )
        page = study_app.render_dashboard(db_path=self.db, student="Child B")
        self.assertIn("Another mistake", page)
        self.assertNotIn("Fraction of a remainder", page)
        self.assertIn("selected>Child B", page)

    def test_plain_preview_handles_common_school_maths(self):
        self.assertEqual(study_app._plain_preview(r"\(\frac{2}{5}\) of the cards"), "2/5 of the cards")
        self.assertNotIn("\\frac", study_app._plain_preview(r"\(\frac{1}{3}\)"))
        self.assertEqual(study_app._plain_preview(r"\((2x+1)^3\)"), "(2x+1)³")
        self.assertEqual(study_app._plain_preview(r"Solve \(\log_2(x+3)=4\)."), "Solve log₂(x+3)=4.")
        self.assertEqual(
            study_app._plain_preview(r"using \(\frac{1}{2} \times \text{base} \times \text{height}\)"),
            "using 1/2 × base × height",
        )

    def test_papers_tab_guards_generation_without_a_model(self):
        page = study_app.render_dashboard(db_path=self.db, student="Child A")
        self.assertIn("一键生成考卷", page)
        self.assertIn("未配置", page)
        button = re.search(r'<button[^>]*id="generate-paper"[^>]*>', page, re.S)
        self.assertIsNotNone(button)
        self.assertIn("disabled", button.group(0))

    def test_configured_model_enables_generation_and_hides_key(self):
        paper_generator.save_config(
            base_url="http://127.0.0.1:11434/v1", model="local-model", api_key="secret-api-key"
        )
        page = study_app.render_dashboard(db_path=self.db, student="Child A")
        self.assertIn("已配置", page)
        self.assertNotIn("secret-api-key", page)
        button = re.search(r'<button[^>]*id="generate-paper"[^>]*>', page, re.S)
        self.assertIsNotNone(button)
        self.assertNotIn("disabled", button.group(0))

    def test_paper_history_and_paper_page(self):
        paper = sample_paper()
        paper.update({
            "focus": [{"skill": "fraction of a remainder", "topic": "Fractions"}],
            "level": "Primary 6", "track": "Standard Maths",
            "duration_minutes": 30, "total_marks": 7, "model": "test-model",
        })
        paper_id = store.save_paper("Child A", paper, [self.mistake_id], db_path=self.db)
        dashboard = study_app.render_dashboard(db_path=self.db, student="Child A")
        self.assertIn("Fractions and percentages: targeted practice", dashboard)
        self.assertIn("/paper/%d" % paper_id, dashboard)
        self.assertIn("已生成的考卷", dashboard)
        page = study_app.render_paper(store.get_paper(paper_id, db_path=self.db))
        self.assertNotIn("{{", page)
        self.assertIn("Fractions and percentages: targeted practice", page)
        self.assertIn("Question 1", page)
        self.assertIn("Question Paper", page)
        self.assertIn("Answer Key", page)
        self.assertIn("paper-sheet-question", page)
        self.assertIn("ink-answers", page)
        self.assertIn("48", page)
        self.assertIn('data-print-tab="answers"', page)


class ServerTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.db = Path(self._tmp.name) / "mistakes.db"
        self._llm_env = isolated_llm_env(Path(self._tmp.name) / "llm.json")
        self._llm_env.__enter__()
        self._extra_env = isolated_extra_env(
            capture_config=Path(self._tmp.name) / "capture.json",
            vision_config=Path(self._tmp.name) / "vision.json",
            upload_dir=Path(self._tmp.name) / "uploads",
        )
        self._extra_env.__enter__()
        self.mistake_id = store.save_worksheet(
            "Fraction of a remainder", example_body(), student="Child A", db_path=self.db
        )
        self.server = study_app.create_server(self.db, "127.0.0.1", 0)
        self.server.RequestHandlerClass.log_message = lambda *args, **kwargs: None
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = "http://127.0.0.1:%d" % self.server.server_address[1]

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)
        self._extra_env.__exit__(None, None, None)
        self._llm_env.__exit__(None, None, None)
        self._tmp.cleanup()

    def get(self, path):
        with urllib.request.urlopen(self.base + path, timeout=5) as response:
            return response.status, response.headers, response.read().decode("utf-8")

    def post(self, path, payload):
        request = urllib.request.Request(
            self.base + path,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, json.loads(response.read().decode("utf-8"))

    def post_form(self, path, fields):
        connection = http.client.HTTPConnection(
            "127.0.0.1", self.server.server_address[1], timeout=5,
        )
        body = urllib.parse.urlencode(fields)
        connection.request(
            "POST", path, body=body,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        response = connection.getresponse()
        data = response.read().decode("utf-8")
        headers = dict(response.getheaders())
        status = response.status
        connection.close()
        return status, headers, data

    def test_routes_and_downloads(self):
        status, _, dashboard = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn("错题本", dashboard)
        status, _, sheet = self.get("/mistake/%d" % self.mistake_id)
        self.assertEqual(status, 200)
        self.assertIn("study-bar", sheet)
        status, headers, exported = self.get("/export.json")
        self.assertEqual(status, 200)
        self.assertIn("attachment", headers.get("Content-Disposition", ""))
        data = json.loads(exported)
        self.assertEqual(data["mistakes"][0]["title"], "Fraction of a remainder")
        status, headers, markdown = self.get("/export.md")
        self.assertEqual(status, 200)
        self.assertIn("# Mistake book brief", markdown)
        self.assertIn("Suggested prompt for the LLM", markdown)

    def test_review_api_updates_status(self):
        status, data = self.post("/api/review", {
            "mistake_id": self.mistake_id, "result": "needs_practice",
        })
        self.assertEqual(status, 200)
        self.assertTrue(data["ok"])
        self.assertEqual(data["status_label"], "Needs practice")
        mistake = store.get_mistake(self.mistake_id, db_path=self.db)
        self.assertEqual(mistake["latest_result"], "needs_practice")
        status, data = self.post("/api/review", {
            "mistake_id": self.mistake_id, "result": "got_it",
        })
        self.assertEqual(status, 200)
        self.assertEqual(store.get_mistake(self.mistake_id, db_path=self.db)["latest_result"], "got_it")

    def test_review_api_rejects_bad_requests(self):
        request = urllib.request.Request(
            self.base + "/api/review",
            data=json.dumps({"mistake_id": self.mistake_id, "result": "maybe"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=5)
        self.assertEqual(caught.exception.code, 400)
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.get("/mistake/9999")
        self.assertEqual(caught.exception.code, 404)

    def test_llm_settings_endpoint_saves_config_and_redirects(self):
        status, headers, _ = self.post_form("/settings/llm", {
            "base_url": "http://127.0.0.1:11434/v1",
            "model": "local-model",
            "api_key": "secret-key",
            "student": "Child A",
        })
        self.assertEqual(status, 303)
        self.assertEqual(headers.get("Location"), "/?student=Child+A#papers")
        config = paper_generator.load_config()
        self.assertTrue(config["configured"])
        self.assertEqual(config["api_key"], "secret-key")
        dashboard = study_app.render_dashboard(db_path=self.db, student="Child A")
        self.assertNotIn("secret-key", dashboard)

    def test_generate_paper_endpoint_calls_model_and_saves(self):
        with FakeLLM() as fake:
            os.environ["SG_MISTAKE_LLM_BASE_URL"] = fake.base_url
            os.environ["SG_MISTAKE_LLM_MODEL"] = "fake-model"
            status, data = self.post("/api/paper/generate", {"student": "Child A"})
            self.assertEqual(status, 200)
            self.assertTrue(data["ok"])
            paper = store.get_paper(data["paper_id"], db_path=self.db)
            self.assertEqual(paper["title"], "Fractions and percentages: targeted practice")
            self.assertEqual(paper["student_name"], "Child A")
            self.assertEqual(paper["source_mistake_ids"], [self.mistake_id])
            self.assertEqual(paper["model"], "fake-model")
            self.assertGreaterEqual(len(paper["questions"]), 1)
            self.assertEqual(len(fake.requests), 1)
            prompt = "\n".join(message["content"] for message in fake.requests[0]["payload"]["messages"])
            self.assertNotIn("Database:", prompt)
            self.assertNotIn(str(self.db), prompt)
            self.assertNotIn("Child A", prompt)
            self.assertNotIn("secret", prompt)
            status, _, page = self.get("/paper/%d" % data["paper_id"])
            self.assertEqual(status, 200)
            self.assertIn(paper["title"], page)
            self.assertIn("Answer Key", page)

    def test_generate_paper_endpoint_requires_a_student(self):
        request = urllib.request.Request(
            self.base + "/api/paper/generate",
            data=json.dumps({}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=5)
        self.assertEqual(caught.exception.code, 400)

    def test_generate_paper_without_model_is_rejected(self):
        request = urllib.request.Request(
            self.base + "/api/paper/generate",
            data=json.dumps({"student": "Child A"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=5)
        self.assertEqual(caught.exception.code, 400)
        self.assertIn("配置模型", caught.exception.read().decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
