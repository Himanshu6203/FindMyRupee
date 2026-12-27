"""The only file that talks to Gemini. It adds a speed limit, retries and clear errors.

We use Google's generateContent API. Google now recommends its newer Interactions API for new projects,
but generateContent is still fully supported. If we switch later, only this file and ai_agents.py change.
"""
from __future__ import annotations

import re
import threading
import time
from collections import deque

from google import genai
from google.genai import errors, types

from .config import MODEL, REQUESTS_PER_MINUTE


class DailyLimitReached(Exception):
    """The free daily limit is used up. Try again tomorrow, or use a paid key."""


class AIUnavailable(Exception):
    """Gemini could not answer: wrong key, no internet, or an outage."""


class Gemini:
    def __init__(self, key: str, model: str = MODEL, per_minute: int = REQUESTS_PER_MINUTE, base_url: str | None = None):
        self.model = model
        self.recent = deque(maxlen=per_minute) if per_minute else None      # when the latest requests were sent
        self._this_thread = threading.local()
        self.max_wait = None        # the app sets this, so that a visitor never waits long. The evaluation waits as long as it takes.
        self.lock = threading.Lock()
        self.client = genai.Client(api_key=key, http_options=types.HttpOptions(
            base_url=base_url, timeout=60_000, retry_options=types.HttpRetryOptions(attempts=1)))

    def generate(self, system: str, contents: list[types.Content], tools: list[dict] | None = None, schema: dict | None = None):
        """One request. With tools, the model must call one of them. With a schema, it must return JSON in that shape."""
        config = types.GenerateContentConfig(system_instruction=system)
        if tools:
            config.tools = [types.Tool(function_declarations=[types.FunctionDeclaration(**t) for t in tools])]
            config.tool_config = types.ToolConfig(function_calling_config=types.FunctionCallingConfig(mode="ANY"))
            config.automatic_function_calling = types.AutomaticFunctionCallingConfig(disable=True)
        if schema:
            config.response_mime_type = "application/json"
            config.response_json_schema = schema

        for attempt in range(4):
            self._wait_for_turn()
            try:
                return self.client.models.generate_content(model=self.model, contents=contents, config=config)
            except errors.APIError as e:
                text = str(e)
                if e.code == 429 and re.search(r"per\s*day", text, re.I):
                    raise DailyLimitReached(f"The daily limit for {self.model} is used up.") from e
                if e.code in (429, 500, 502, 503, 504) and attempt < 3:
                    self._pause(_retry_after(text, attempt))
                    continue
                raise AIUnavailable(f"Gemini returned an error ({e.code}): {(e.message or text)[:300]}") from e
            except Exception as e:      # no internet, time-out
                raise AIUnavailable(f"Could not reach Gemini: {type(e).__name__}") from e

    def _wait_for_turn(self) -> None:
        """Keeps us under the per-minute limit. A few requests in a row are fine, so a single answer is not slowed down."""
        if self.recent is None:
            return
        with self.lock:
            now = time.monotonic()
            start = max(now, self.recent[0] + 61) if len(self.recent) == self.recent.maxlen else now
            if self.max_wait is None or start - now <= self.max_wait:
                self.recent.append(start)
        self._this_thread.waited = self.time_waited() + start - now
        self._pause(start - now)

    def time_waited(self) -> float:
        """Seconds this thread has waited for our own speed limit. Answer times leave this out."""
        return getattr(self._this_thread, "waited", 0.0)

    def _pause(self, seconds: float) -> None:
        if self.max_wait is not None and seconds > self.max_wait:
            raise AIUnavailable("too many questions at the moment")
        time.sleep(max(0, seconds))


def _retry_after(error_text: str, attempt: int) -> float:
    """Google often says how long to wait. If not, wait 2, 4, then 8 seconds."""
    asked = re.search(r"retryDelay\D+(\d+(?:\.\d+)?)s", error_text)
    return min(float(asked.group(1)) + 1, 60) if asked else 2 ** (attempt + 1)
