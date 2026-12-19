"""Minimal client for the Groq chat-completions API (OpenAI-compatible).

Free and fast. Auth: a Groq API key (console.groq.com/keys) exposed to the job as
the GROQ_API_KEY environment variable (set as a GitHub Actions secret). No PC, no paid key.
"""
from __future__ import annotations

import logging
import os
import time

import requests

log = logging.getLogger("llm")

ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"
# First that answers wins. 70b for quality, 8b-instant as a fast fallback.
DEFAULT_MODELS = ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"]
RETRYABLE = {408, 429, 500, 502, 503, 504}


class LLMError(RuntimeError):
    pass


def _token() -> str:
    for name in ("GROQ_API_KEY", "GROQ_TOKEN"):
        v = os.environ.get(name, "").strip()
        if v:
            return v
    raise LLMError("No Groq key found (set GROQ_API_KEY)")


class GroqLLM:
    def __init__(self, models: list[str] | None = None, temperature: float = 0.8,
                 max_retries: int = 4, session: requests.Session | None = None, sleep=time.sleep,
                 default_max_tokens: int = 8000):
        self.models = models or DEFAULT_MODELS
        self.temperature = temperature
        self.max_retries = max_retries
        self.session = session or requests.Session()
        self.sleep = sleep
        self.default_max_tokens = default_max_tokens
        self.last_model: str | None = None

    def complete(self, system: str, prompt: str, json_mode: bool = True, max_tokens: int | None = None) -> str:
        max_tokens = max_tokens or self.default_max_tokens
        headers = {"Authorization": f"Bearer {_token()}", "Content-Type": "application/json"}
        last = ""
        for model in self.models:
            body = {
                "model": model,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                "temperature": self.temperature,
                "max_tokens": max_tokens,
            }
            if json_mode:
                body["response_format"] = {"type": "json_object"}
            if model.startswith("openai/gpt-oss"):
                body["reasoning_effort"] = "medium"
            for attempt in range(1, self.max_retries + 1):
                try:
                    r = self.session.post(ENDPOINT, headers=headers, json=body, timeout=90)
                except requests.RequestException as exc:
                    last = f"network {exc.__class__.__name__}"
                    self._backoff(attempt, last)
                    continue
                log.info("Groq HTTP %s model=%s len=%s", r.status_code, model, len(r.text or ""))
                if r.status_code == 200:
                    try:
                        text = r.json()["choices"][0]["message"]["content"]
                    except (ValueError, KeyError, IndexError) as exc:
                        last = f"bad response from {model}: {exc}; body[:300]={str(r.text)[:300]!r}"
                        log.warning(last)
                        break  # next model
                    if text and text.strip():
                        self.last_model = model
                        log.info("Groq OK model=%s (attempt %d)", model, attempt)
                        return text
                    last = "empty completion"
                    self._backoff(attempt, last)
                    continue
                if r.status_code in (401, 403):
                    raise LLMError(f"Groq rejected the key ({r.status_code}). Body: {r.text[:300]}")
                if r.status_code == 404:
                    last = f"{model} 404: {r.text[:200]}"
                    log.warning(last)
                    break  # next model
                if r.status_code in RETRYABLE:
                    last = f"{model} {r.status_code}"
                    self._backoff(attempt, last, r.headers.get("retry-after"))
                    continue
                last = f"{model} {r.status_code}: {r.text[:300]}"
                log.warning(last)
                break  # next model
        try:
            lr = self.session.get("https://api.groq.com/openai/v1/models", headers=headers, timeout=30)
            ids = [m.get("id") for m in lr.json().get("data", [])]
            log.error("Groq available models for this key: %s", ids)
        except Exception as exc:  # noqa: BLE001
            log.error("Could not list Groq models: %s", exc)
        raise LLMError(f"All Groq attempts failed. Last: {last}")

    def _backoff(self, attempt: int, why: str, retry_after: str | None = None):
        pause = min(60, int(float(retry_after))) if (retry_after and retry_after.replace(".", "", 1).isdigit()) \
            else min(45, 5 * 2 ** (attempt - 1))
        log.warning("Groq retry %d (%s) in %ds", attempt, why, pause)
        self.sleep(pause)
