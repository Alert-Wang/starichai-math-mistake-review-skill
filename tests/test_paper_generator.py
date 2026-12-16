"""Tests for the model-backed targeted-paper generator."""

import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "sg-math-mistake-review" / "scripts"
TESTS = Path(__file__).resolve().parent
for path in (SCRIPTS, TESTS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import paper_generator as gen
from fake_llm import FakeLLM, isolated_llm_env


class ConfigTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.config = Path(self._tmp.name) / "llm.json"

    def tearDown(self):
        self._tmp.cleanup()

    def test_defaults_and_local_endpoint_need_no_key(self):
        with isolated_llm_env(self.config):
            config = gen.load_config()
            self.assertEqual(config["base_url"], "https://api.deepseek.com")
            self.assertEqual(config["model"], "deepseek-chat")
            self.assertFalse(config["configured"])
        with isolated_llm_env(self.config):
            saved = gen.save_config(base_url="http://127.0.0.1:11434/v1", model="qwen2.5")
            self.assertTrue(saved["local_endpoint"])
            self.assertTrue(saved["configured"])
            self.assertFalse(saved["api_key_set"])

    def test_saved_key_is_private_and_env_wins(self):
        with isolated_llm_env(self.config):
            gen.save_config(base_url="https://api.example.test", model="demo", api_key="saved-secret")
            config = gen.load_config()
            self.assertEqual(config["api_key"], "saved-secret")
            self.assertTrue(config["configured"])
        if os.name == "posix":
            mode = stat.S_IMODE(self.config.stat().st_mode)
            self.assertEqual(mode, 0o600)
        with isolated_llm_env(self.config, SG_MISTAKE_LLM_API_KEY="env-secret"):
            config = gen.load_config()
            self.assertEqual(config["api_key"], "env-secret")
            self.assertTrue(config["env_api_key"])

    def test_clear_key(self):
        with isolated_llm_env(self.config):
            gen.save_config(base_url="https://api.example.test", model="demo", api_key="saved-secret")
            gen.save_config(clear_key=True)
            self.assertFalse(gen.load_config()["api_key_set"])
            stored = json.loads(self.config.read_text(encoding="utf-8"))
            self.assertNotIn("api_key", stored)


class GenerateTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.config = Path(self._tmp.name) / "llm.json"
        self.focus = [
            {"skill": "fraction of a remainder", "topic": "Fractions",
             "needs_practice": 1, "unreviewed": 0, "total": 1},
            {"skill": "successive percentage", "topic": "Percentage",
             "needs_practice": 1, "unreviewed": 0, "total": 1},
        ]

    def tearDown(self):
        self._tmp.cleanup()

    def test_calls_openai_compatible_chat_endpoint(self):
        with FakeLLM() as fake:
            with isolated_llm_env(
                self.config,
                SG_MISTAKE_LLM_BASE_URL=fake.base_url,
                SG_MISTAKE_LLM_MODEL="fake-model",
                SG_MISTAKE_LLM_API_KEY="test-key",
            ):
                paper = gen.generate_paper(
                    brief="Student mistake brief here.",
                    focus=self.focus,
                    level="Primary 6",
                    track="Standard Maths",
                )
            self.assertEqual(paper["title"], "Fractions and percentages: targeted practice")
            self.assertEqual(len(paper["questions"]), 2)
            self.assertEqual(paper["questions"][0]["number"], 1)
            self.assertEqual(paper["total_marks"], 7)
            self.assertEqual(paper["model"], "fake-model")
            self.assertEqual(len(fake.requests), 1)
            request = fake.requests[0]
            self.assertEqual(request["path"], "/v1/chat/completions")
            self.assertEqual(request["headers"].get("Authorization"), "Bearer test-key")
            self.assertEqual(request["payload"]["model"], "fake-model")
            self.assertIn("Student mistake brief here.", request["payload"]["messages"][1]["content"])
            self.assertIn("fraction of a remainder", request["payload"]["messages"][1]["content"])
            self.assertNotIn("fraction of a remainder", request["payload"]["messages"][0]["content"])

    def test_retries_without_json_mode_on_http_400(self):
        with FakeLLM(reject_json_mode=True) as fake:
            with isolated_llm_env(
                self.config,
                SG_MISTAKE_LLM_BASE_URL=fake.base_url,
                SG_MISTAKE_LLM_MODEL="fake-model",
            ):
                paper = gen.generate_paper(brief="A brief", focus=self.focus)
            self.assertEqual(len(paper["questions"]), 2)
            self.assertEqual(len(fake.requests), 2)
            self.assertIn("response_format", fake.requests[0]["payload"])
            self.assertNotIn("response_format", fake.requests[1]["payload"])

    def test_parses_fenced_json(self):
        content = "```json\n%s\n```" % json.dumps({
            "title": "Fenced",
            "instructions": "Try it.",
            "questions": [{
                "skill": "fraction of a remainder", "topic": "Fractions", "marks": 2,
                "question": "Q?", "answer": "A", "explanation": "E",
            }],
        })
        with FakeLLM(response_content=content) as fake:
            with isolated_llm_env(
                self.config,
                SG_MISTAKE_LLM_BASE_URL=fake.base_url,
                SG_MISTAKE_LLM_MODEL="fake-model",
            ):
                paper = gen.generate_paper(brief="A brief", focus=self.focus)
            self.assertEqual(paper["title"], "Fenced")
            self.assertEqual(paper["questions"][0]["question"], "Q?")

    def test_bad_json_raises_a_clear_error(self):
        with FakeLLM(response_content="not json") as fake:
            with isolated_llm_env(
                self.config,
                SG_MISTAKE_LLM_BASE_URL=fake.base_url,
                SG_MISTAKE_LLM_MODEL="fake-model",
            ):
                with self.assertRaises(gen.LLMError) as caught:
                    gen.generate_paper(brief="A brief", focus=self.focus)
            self.assertIn("JSON", str(caught.exception))

    def test_unconfigured_model_raises_before_any_request(self):
        with isolated_llm_env(self.config):
            with self.assertRaises(gen.LLMError) as caught:
                gen.generate_paper(brief="A brief", focus=self.focus)
            self.assertIn("not configured", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
