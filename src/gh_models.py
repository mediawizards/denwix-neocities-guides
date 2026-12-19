"""Minimal client for the GitHub Models inference API (OpenAI-compatible).

Auth: a token with the `models: read` permission. In GitHub Actions the built-in
GITHUB_TOKEN works when the workflow grants `permissions: models: read` and the token is
exposed to the step as GITHUB_MODELS_TOKEN (or GITHUB_TOKEN). No separate secret or paid key.
"""
from __future__ import annotations

import json
import logging
import os
import time

import requests

log = logging.getLogger("gh_models")

ENDPOINT = "https://models.github.ai/inference/chat/completions"
# Free catalogue models, tried in order when one is rate-limited (429) or unavailable.
DEFAULT_MODELS = ["openai/gpt-4o-mini", "openai/gpt-4.1-mini", "meta/Llama-3.3-70B-Instruct"]
RETRYABLE = {408, 429, 500, 502, 503, 504}


class LLMError(RuntimeError):
    pass


def _token() -> str:
    for name in ("GITHUB_MODELS_TOKEN", "GH_MODELS_TOKEN", "GITHUB_TOKEN"):
        v = os.environ.get(name, "").strip()
        if v:
            return v
    raise LLMError("No GitHub token found (set GITHUB_MODELS_TOKEN or GITHUB_TOKEN with models:read)")


class GitHubModels:
    def __init__(self, models: list[str] | None = None, temperature: float = 0.8,
                 max_retries: int = 4, session: requests.Session | None = None,
                 sleep=time.sleep):
        self.models = models or DEFAULT_MODELS
        self.temperature = temperature
        self.max_retries = max_retries
        self.session = session or requests.Session()
        self.sleep = sleep
        self.last_model: str | None = None

    def complete(self, system: str, prompt: str, json_mode: bool = True, max_tokens: int = 4000) -> str:
        token = _token()
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                   "Accept": "application/json", "X-GitHub-Api-Version": "2022-11-28"}
        last_err: Exception | None = None
        for model in self.models:
            body = {
                "model": model,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                "temperature": self.temperature,
                "max_tokens": max_tokens,
            }
            # json_object response_format is reliable on openai/* models; other families may reject it.
            if json_mode and model.startswith("openai/"):
                body["response_format"] = {"type": "json_object"}
            for attempt in range(1, self.max_retries + 1):
                try:
                    r = self.session.post(ENDPOINT, headers=headers, json=body, timeout=90, allow_redirects=False)
                except requests.RequestException as exc:
                    last_err = exc
                    self._backoff(attempt, f"network {exc.__class__.__name__}")
                    continue
                log.info("GitHub Models HTTP %s model=%s url=%s ct=%s loc=%s len=%s",
                         r.status_code, model, r.url, r.headers.get("content-type"),
                         r.headers.get("location"), len(r.text or ""))
                if r.status_code in (301, 302, 307, 308):
                    raise LLMError(f"endpoint redirected to {r.headers.get('location')!r} (fix ENDPOINT)")
                if r.status_code == 200:
                    try:
                        text = r.json()["choices"][0]["message"]["content"]
                    except (ValueError, KeyError, IndexError) as exc:
                        snippet = (r.text or "")[:400]
                        log.error("200 but unparseable from %s: %s | body=%r", model, exc, snippet)
                        raise LLMError(f"Unexpected 200 response from {model}: {exc}; body[:400]={snippet!r}") from exc
                    if not text or not text.strip():
                        last_err = LLMError("empty completion")
                        self._backoff(attempt, "empty completion")
                        continue
                    self.last_model = model
                    log.info("GitHub Models %s answered (attempt %d)", model, attempt)
                    return text
                if r.status_code in (401, 403) and "rate" not in r.text.lower():
                    raise LLMError(f"GitHub Models rejected the token ({r.status_code}). "
                                   f"Check models:read permission. Body: {r.text[:300]}")
                if r.status_code == 404:
                    log.warning("Model %s not found (404); trying next model", model)
                    last_err = LLMError(f"{model} 404")
                    break  # next model
                if r.status_code in RETRYABLE:
                    last_err = LLMError(f"{model} {r.status_code}")
                    # 429 with another model waiting: move on quickly
                    if r.status_code == 429 and model != self.models[-1] and attempt >= 2:
                        log.warning("%s rate-limited; switching model", model)
                        break
                    self._backoff(attempt, f"{r.status_code}", r.headers.get("retry-after"))
                    continue
                raise LLMError(f"GitHub Models {model} failed: {r.status_code} {r.text[:300]}")
        raise LLMError(f"All models failed. Last: {last_err}")

    def _backoff(self, attempt: int, why: str, retry_after: str | None = None):
        if retry_after and retry_after.isdigit():
            pause = min(60, int(retry_after))
        else:
            pause = min(45, 5 * 2 ** (attempt - 1))
        log.warning("GitHub Models retry %d (%s) in %ds", attempt, why, pause)
        self.sleep(pause)
