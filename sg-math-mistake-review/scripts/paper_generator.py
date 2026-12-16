#!/usr/bin/env python3
"""Generate a targeted practice paper through an OpenAI-compatible chat API.

The app never talks to the model unless the operator clicks the generate button.
Defaults target the DeepSeek API; any OpenAI-compatible base URL works.
"""

import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


DEFAULT_BASE_URL = "https://api.deepseek.com"
DEFAULT_MODEL = "deepseek-chat"
DEFAULT_TIMEOUT = 180
DEFAULT_QUESTION_COUNT = 5
DEFAULT_DURATION_MINUTES = 30
DEFAULT_INSTRUCTIONS = "Show all your working clearly and write your answers in the spaces provided."
DEFAULT_TITLE = "Targeted mathematics practice"
CONFIG_ENV = "SG_MISTAKE_LLM_CONFIG"
ENV_API_KEY = "SG_MISTAKE_LLM_API_KEY"
ENV_DEEPSEEK_API_KEY = "DEEPSEEK_API_KEY"
ENV_BASE_URL = "SG_MISTAKE_LLM_BASE_URL"
ENV_MODEL = "SG_MISTAKE_LLM_MODEL"
ENV_TIMEOUT = "SG_MISTAKE_LLM_TIMEOUT"
CONFIG_FILENAME = "llm.json"
MAX_QUESTIONS = 12


class LLMError(Exception):
    """An error the local UI can show to the operator."""


def config_path():
    configured = os.environ.get(CONFIG_ENV)
    if configured:
        return Path(configured).expanduser().resolve()
    return (Path.home() / ".sg-math-mistake-review" / CONFIG_FILENAME).resolve()


def _read_config_file(path):
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _is_local_url(base_url):
    try:
        host = (urllib.parse.urlsplit(base_url).hostname or "").lower()
    except ValueError:
        return False
    return host in {"localhost", "127.0.0.1", "::1"}


def _validate_base_url(base_url):
    base_url = (base_url or "").strip().rstrip("/")
    parsed = urllib.parse.urlsplit(base_url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("base URL must start with http:// or https://")
    return base_url


def load_config():
    """Effective settings: environment variables override the local saved file."""
    path = config_path()
    saved = _read_config_file(path)
    api_key = (
        os.environ.get(ENV_API_KEY)
        or os.environ.get(ENV_DEEPSEEK_API_KEY)
        or saved.get("api_key", "")
    )
    base_url = (
        os.environ.get(ENV_BASE_URL)
        or saved.get("base_url")
        or DEFAULT_BASE_URL
    )
    model = (
        os.environ.get(ENV_MODEL)
        or saved.get("model")
        or DEFAULT_MODEL
    )
    try:
        timeout = int(os.environ.get(ENV_TIMEOUT, DEFAULT_TIMEOUT))
    except ValueError:
        timeout = DEFAULT_TIMEOUT
    return {
        "base_url": str(base_url).strip().rstrip("/"),
        "model": str(model).strip(),
        "api_key": str(api_key or "").strip(),
        "api_key_set": bool(str(api_key or "").strip()),
        "local_endpoint": _is_local_url(str(base_url)),
        "configured": bool(
            str(model or "").strip()
            and (
                str(api_key or "").strip()
                or _is_local_url(str(base_url))
            )
        ),
        "timeout": timeout,
        "config_path": str(path),
        "env_api_key": bool(os.environ.get(ENV_API_KEY) or os.environ.get(ENV_DEEPSEEK_API_KEY)),
        "env_base_url": bool(os.environ.get(ENV_BASE_URL)),
        "env_model": bool(os.environ.get(ENV_MODEL)),
    }


def public_config(config=None):
    config = config or load_config()
    return {
        "base_url": config["base_url"],
        "model": config["model"],
        "api_key_set": config["api_key_set"],
        "local_endpoint": config["local_endpoint"],
        "configured": config["configured"],
        "config_path": config["config_path"],
        "env_api_key": config["env_api_key"],
        "env_base_url": config["env_base_url"],
        "env_model": config["env_model"],
    }


def save_config(base_url=None, model=None, api_key=None, clear_key=False):
    """Persist local model settings. Leave api_key as None to keep the saved key."""
    path = config_path()
    saved = _read_config_file(path)
    if base_url is not None:
        saved["base_url"] = _validate_base_url(base_url)
    if model is not None:
        model = str(model).strip()
        if not model:
            raise ValueError("model name cannot be empty")
        saved["model"] = model
    if clear_key:
        saved.pop("api_key", None)
    elif api_key is not None:
        api_key = str(api_key).strip()
        if api_key:
            saved["api_key"] = api_key
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(saved, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    tmp.replace(path)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return public_config(load_config())


def _chat_endpoint(base_url):
    base = _validate_base_url(base_url)
    if base.endswith("/chat/completions"):
        return base
    return base + "/chat/completions"


def _error_message(exc):
    try:
        raw = exc.read().decode("utf-8", "replace")
    except Exception:
        raw = ""
    if raw:
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                error = parsed.get("error")
                if isinstance(error, dict) and error.get("message"):
                    raw = str(error["message"])
                elif parsed.get("message"):
                    raw = str(parsed["message"])
        except ValueError:
            pass
    raw = " ".join(str(raw).split())
    return raw[:400] or exc.reason or "request failed"


def _post_chat(config, messages, timeout, json_mode, max_tokens=6000):
    payload = {
        "model": config["model"],
        "messages": messages,
        "temperature": 0.4,
        "max_tokens": int(max_tokens),
        "stream": False,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "sg-math-mistake-review/1.0",
    }
    if config.get("api_key"):
        headers["Authorization"] = "Bearer " + config["api_key"]
    request = urllib.request.Request(
        _chat_endpoint(config["base_url"]),
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        raise LLMError("Model API returned HTTP %s: %s" % (exc.code, _error_message(exc)))
    except urllib.error.URLError as exc:
        raise LLMError("Could not reach the model API: %s" % exc.reason)
    except TimeoutError:
        raise LLMError("The model API request timed out")
    try:
        data = json.loads(body)
    except ValueError as exc:
        raise LLMError("Model API returned invalid JSON: %s" % exc)
    return data


def _extract_content(response):
    try:
        choice = response["choices"][0]
        message = choice["message"]
        content = message.get("content")
    except (KeyError, IndexError, TypeError):
        raise LLMError("Model API returned no message content")
    if choice.get("finish_reason") == "length":
        raise LLMError("The model output was cut off before the paper was complete")
    if not isinstance(content, str) or not content.strip():
        raise LLMError("The model returned an empty response")
    return content.strip()


def _extract_json_object(content):
    text = content.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.I)
        text = re.sub(r"\s*```$", "", text)
    try:
        parsed = json.loads(text)
    except ValueError:
        start = text.find("{")
        end = text.rfind("}")
        if start < 0 or end <= start:
            raise LLMError("The model did not return a JSON object")
        try:
            parsed = json.loads(text[start:end + 1])
        except ValueError as exc:
            raise LLMError("The model returned malformed JSON: %s" % exc)
    if not isinstance(parsed, dict):
        raise LLMError("The model returned JSON that is not an object")
    return parsed


def _focus_lines(focus):
    lines = []
    for item in focus:
        lines.append(
            "- %s (topic: %s) — needs practice: %d, not reviewed: %d, total: %d"
            % (
                item.get("skill", ""),
                item.get("topic", "") or "(not recorded)",
                int(item.get("needs_practice", 0)),
                int(item.get("unreviewed", 0)),
                int(item.get("total", 0)),
            )
        )
    return "\n".join(lines)


def build_messages(brief, focus, level, track, question_count, duration_minutes):
    level_line = " ".join(part for part in (level, track) if part) or "(not recorded)"
    system = (
        "You are an experienced Singapore MOE mathematics tutor and assessment writer. "
        "Create a short targeted practice paper in English for one student using only the "
        "mistake-book data supplied. Follow the student's level, track and Singapore methods "
        "and notation. Questions must be original, self-contained, unambiguous, and solvable "
        "without a diagram. Never copy a recorded question verbatim. Do not include personal "
        "data or the student's name. Use LaTeX delimiters \\( ... \\) for inline mathematics "
        "and \\[ ... \\] for display mathematics; $ means Singapore dollars. "
        "Return only a JSON object with no Markdown fences or preamble."
    )
    schema = (
        '{\n'
        '  "title": "short topic-based title",\n'
        '  "instructions": "one or two short sentences for the student",\n'
        '  "questions": [\n'
        '    {\n'
        '      "skill": "exact focus skill name from the list above",\n'
        '      "topic": "topic label",\n'
        '      "marks": 4,\n'
        '      "question": "question text, no answer",\n'
        '      "answer": "final answer",\n'
        '      "explanation": "short worked explanation in Singapore style"\n'
        '    }\n'
        '  ]\n'
        '}'
    )
    user = (
        "Write a targeted practice paper for the student.\n\n"
        "Level and track: %s\n"
        "Requested length: %d questions, about %d minutes, total 20 marks.\n\n"
        "Focus skills (weakest first):\n%s\n\n"
        "Rules:\n"
        "1. Write exactly %d questions. Cover every focus skill at least once; give any extra "
        "questions to the weakest focus skill(s).\n"
        "2. Keep every question inside the student's level and track. Use Singapore methods "
        "and notation. Do not use A-Math methods for a Mathematics student.\n"
        "3. Do not require a diagram. Put all labels, lengths, angles and other data in the text.\n"
        "4. Do not copy a question or its practice questions from the records. Use the same "
        "skill with fresh numbers and contexts. Keep the difficulty suitable for the level.\n"
        "5. Each question must have a single definite answer. If it has parts, put all parts "
        "and their answers in the same question and explanation strings.\n"
        "6. Use integer marks between 2 and 6 so the total is 20.\n"
        "7. Check every answer yourself before writing it. Write concise worked explanations.\n"
        "8. Do not use Markdown headings, bullet markers or code fences inside the JSON strings. "
        "Use plain text and LaTeX maths delimiters only.\n"
        "9. Do not put the student's name or alias anywhere in the paper.\n\n"
        "Mistake-book excerpt:\n%s\n\n"
        "Return only this JSON shape, filled in:\n%s"
    ) % (
        level_line,
        question_count,
        duration_minutes,
        _focus_lines(focus),
        question_count,
        brief.strip(),
        schema,
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def _clean_text(value, limit=0):
    text = str(value or "").strip()
    if limit:
        text = text[:limit].rstrip()
    return text


def normalize_paper(data, focus, level="", track="", duration_minutes=DEFAULT_DURATION_MINUTES, model=""):
    if not isinstance(data, dict):
        raise LLMError("Model response is not a JSON object")
    raw_questions = data.get("questions")
    if not isinstance(raw_questions, list):
        raise LLMError("Model response has no questions list")
    questions = []
    for item in raw_questions[:MAX_QUESTIONS]:
        if not isinstance(item, dict):
            continue
        question = _clean_text(item.get("question"))
        answer = _clean_text(item.get("answer"))
        if not question or not answer:
            continue
        try:
            marks = int(item.get("marks", 4))
        except (TypeError, ValueError):
            marks = 4
        if marks < 1:
            marks = 4
        questions.append({
            "number": len(questions) + 1,
            "skill": _clean_text(item.get("skill")),
            "topic": _clean_text(item.get("topic")),
            "marks": marks,
            "question": question,
            "answer": answer,
            "explanation": _clean_text(item.get("explanation")),
        })
    if not questions:
        raise LLMError("The model returned no usable questions")
    title = _clean_text(data.get("title"), 160) or DEFAULT_TITLE
    instructions = _clean_text(data.get("instructions"), 400) or DEFAULT_INSTRUCTIONS
    return {
        "title": title,
        "instructions": instructions,
        "focus": [dict(item) for item in focus],
        "level": level,
        "track": track,
        "duration_minutes": int(duration_minutes),
        "total_marks": sum(question["marks"] for question in questions),
        "questions": questions,
        "model": model,
    }


def generate_paper(
    brief,
    focus,
    level="",
    track="",
    question_count=DEFAULT_QUESTION_COUNT,
    duration_minutes=DEFAULT_DURATION_MINUTES,
    config=None,
    timeout=None,
):
    """Call the configured model and return a normalized paper dict."""
    config = config or load_config()
    if not config.get("configured"):
        raise LLMError("The model is not configured. Add an API key or a local endpoint first.")
    if not focus:
        raise LLMError("There are no focus skills to build a paper from.")
    messages = build_messages(
        brief=brief, focus=focus, level=level, track=track,
        question_count=question_count, duration_minutes=duration_minutes,
    )
    timeout = timeout or config.get("timeout") or DEFAULT_TIMEOUT
    try:
        response = _post_chat(config, messages, timeout, json_mode=True)
    except LLMError as exc:
        # Some OpenAI-compatible servers do not implement JSON mode. Retry once
        # without response_format; real authentication/connection errors are not
        # hidden by this fallback.
        if "HTTP 400" not in str(exc) and "HTTP 422" not in str(exc):
            raise
        response = _post_chat(config, messages, timeout, json_mode=False)
    except Exception as exc:
        raise LLMError("Could not call the model API: %s" % exc)
    content = _extract_content(response)
    data = _extract_json_object(content)
    paper = normalize_paper(
        data, focus=focus, level=level, track=track,
        duration_minutes=duration_minutes, model=config["model"],
    )
    return paper


if __name__ == "__main__":
    # A tiny self-check screen: show the effective config without printing the key.
    print(json.dumps(public_config(), ensure_ascii=False, indent=2))
