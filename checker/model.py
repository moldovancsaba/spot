"""Client for the one local model. Separates "the system is broken" from "this answer is bad"."""

from __future__ import annotations

import http.client
import json
import socket
import time
import urllib.error
import urllib.request

from .config import ModelSettings
from .prompt import CONDENSE_SCHEMA, SCHEMA, condense_prompt
from .taxonomy import CATEGORIES


class ModelUnavailable(Exception):
    """Server down, timeout, crash or missing model: not the fault of the row."""


class ModelOutputError(Exception):
    """The server answered, but not with a usable answer to this prompt."""


def parse_answer(response_text: str) -> dict:
    try:
        answer = json.loads(response_text)
    except (json.JSONDecodeError, TypeError):
        raise ModelOutputError("answer is not valid JSON") from None
    if not isinstance(answer, dict):
        raise ModelOutputError("answer is not a JSON object")
    if answer.get("category") not in CATEGORIES:
        raise ModelOutputError("category missing or not one of the seven")
    if not isinstance(answer.get("quote"), str):
        raise ModelOutputError("quote missing")
    if not isinstance(answer.get("reason"), str) or not answer["reason"].strip():
        raise ModelOutputError("reason missing")
    if not isinstance(answer.get("unsure"), bool):
        raise ModelOutputError("unsure is not true or false")
    return {key: answer[key] for key in ("quote", "reason", "category", "unsure")}


class OllamaModel:
    def __init__(self, settings: ModelSettings) -> None:
        self.settings = settings
        # No proxy: these calls must never leave this machine.
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    @property
    def name(self) -> str:
        return self.settings.name

    @property
    def think(self) -> bool | None:
        return False if self.settings.name.startswith("qwen3") else None

    def options(self) -> dict:
        options = self.settings.options()
        if self.think is not None:
            options["think"] = self.think
        return options

    def _request(self, path: str, body: dict | None = None, timeout: float = 10) -> dict:
        data = None if body is None else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(self.settings.url + path, data=data,
                                         headers={"Content-Type": "application/json"})
        try:
            with self._opener.open(request, timeout=timeout) as response:
                return json.loads(response.read())
        except urllib.error.HTTPError as exc:
            if exc.code == 400:
                raise ModelOutputError("the model server rejected this request (HTTP 400)") from None
            raise ModelUnavailable(f"model server returned HTTP {exc.code}") from None
        except (urllib.error.URLError, ConnectionError, socket.timeout, TimeoutError,
                http.client.HTTPException, json.JSONDecodeError) as exc:
            raise ModelUnavailable(f"model server unreachable or broke off ({type(exc).__name__})") from None

    def digest(self) -> str:
        for model in self._request("/api/tags").get("models", []):
            if model.get("name") == self.settings.name:
                return str(model.get("digest", ""))
        raise ModelUnavailable(f"model '{self.settings.name}' is not installed")

    def healthy(self) -> bool:
        try:
            self.digest()
            return True
        except (ModelUnavailable, ModelOutputError):
            return False

    def _ask(self, prompt: str, schema: dict) -> tuple[str, float]:
        body = {"model": self.settings.name, "prompt": prompt, "stream": False, "format": schema,
                "keep_alive": self.settings.keep_alive, "options": self.settings.options()}
        if self.think is not None:
            body["think"] = self.think
        started = time.monotonic()
        raw = self._request("/api/generate", body, timeout=self.settings.timeout_s)
        seconds = time.monotonic() - started
        if raw.get("done_reason") == "length":
            raise ModelOutputError("answer was cut off before it finished")
        used = raw.get("prompt_eval_count") or 0
        if used + self.settings.num_predict > self.settings.num_ctx:
            raise ModelOutputError("post too long for the model context; part of it may have been dropped")
        return raw.get("response", ""), seconds

    def reset(self, fixed_part: str) -> float:
        """Send only the fixed instructions, so the next post does not start from the previous post's cache.

        Without this the same post could get another category depending on what was judged before it. On
        10 posts that had flipped, word-for-word identical answers across two orders rose from 3 to 8. It
        reduces the variation; it does not remove it. Costs about 0.3 s.
        """
        body = {"model": self.settings.name, "prompt": fixed_part, "stream": False,
                "keep_alive": self.settings.keep_alive,
                "options": {**self.settings.options(), "num_predict": 1}}
        if self.think is not None:
            body["think"] = self.think
        started = time.monotonic()
        self._request("/api/generate", body, timeout=self.settings.timeout_s)
        return time.monotonic() - started

    def generate(self, prompt: str) -> tuple[dict, float]:
        text, seconds = self._ask(prompt, SCHEMA)
        return parse_answer(text), seconds

    def condense(self, post: str, category: str, notes: str) -> tuple[str, float]:
        """A short explanation of an already decided category. It returns text only; it cannot re-judge."""
        text, seconds = self._ask(condense_prompt(post, category, notes), CONDENSE_SCHEMA)
        try:
            short = json.loads(text)["reason"].strip()
        except (json.JSONDecodeError, KeyError, TypeError, AttributeError):
            raise ModelOutputError("short explanation is not usable") from None
        if not short:
            raise ModelOutputError("short explanation is empty")
        return short, seconds

    def suggest_json(self, prompt: str, schema: dict) -> tuple[dict, float]:
        """Structured local-only JSON completion (used by candidate draft; never leaves this machine)."""
        text, seconds = self._ask(prompt, schema)
        try:
            parsed = json.loads(text)
        except (json.JSONDecodeError, TypeError):
            raise ModelOutputError("suggestion output is not valid JSON") from None
        if not isinstance(parsed, dict):
            raise ModelOutputError("suggestion output is not a JSON object")
        return parsed, seconds

    def unload(self) -> None:
        try:
            self._request("/api/generate", {"model": self.settings.name, "keep_alive": 0}, timeout=60)
        except (ModelUnavailable, ModelOutputError):
            pass

    def other_loaded(self) -> list[str]:
        try:
            loaded = self._request("/api/ps").get("models", [])
        except (ModelUnavailable, ModelOutputError):
            return []
        return [m.get("name", "?") for m in loaded if m.get("name") != self.settings.name]
