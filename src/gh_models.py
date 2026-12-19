"""Minimal client for the GitHub Models inference API (OpenAI-compatible).

Auth: a token with the `models: read` permission. In GitHub Actions the built-in
GITHUB_TOKEN works when the workflow grants `permissions: models: read` and the token is
exposed to the step as GITHUB_MODELS_TOKEN (or GITHUB_TOKEN). No separate secret or paid key.

The exact inference URL has moved around, so the client probes a list of known endpoints and
uses the first one that returns a real chat completion. The winner is reused for the run.
"""
from __future__ import annotations

import logging
import os
import time

import requests

log = logging.getLogger("gh_models")

# (url, keep_openai_prefix, accept_header). Tried in order; first that returns choices wins.
ENDPOINTS = [
    ("https://models.github.ai/inference/chat/completions", True, "application/vnd.github+json"),
    ("https://models.github.ai/inference/v1/chat/completions", True, "application/vnd.github+json"),
    ("https://models.github.ai/v1/chat/completions", True, "application/vnd.github+json"),
    ("https://models.inference.ai.azure.com/chat/completions", False, "application/json"),
]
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
                 max_retries: int = 4, session: requests.Session | None = None, sleep=time.sleep):
        self.models = models or DEFAULT_MODELS
        self.temperature = temperature
        self.max_retries = max_retries
        self.session = session or requests.Session()
        self.sleep = sleep
        self.last_model: str | None = None
        self._endpoint: tuple | None = None  # (url, keep_prefix, accept) once discovered

    def _model_name(self, model: str, keep_prefix: bool) -> str:
        return model if keep_prefix else model.split("/", 1)[-1]

    def _post(self, url: str, accept: str, model: str, system: str, prompt: str,
              json_mode: bool, max_tokens: int):
        headers = {"Authorization": f"Bearer {_token()}", "Content-Type": "application/json",
                   "Accept": accept}
        body = {"model": model,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                "temperature": self.temperature, "max_tokens": max_tokens}
        if json_mode and ("gpt-4" in model or model.startswith("openai/")):
            body["response_format"] = {"type": "json_object"}
        r = self.session.post(url, headers=headers, json=body, timeout=90, allow_redirects=False)
        ct = r.headers.get("content-type", "")
        log.info("HTTP %s %s model=%s ct=%s len=%s", r.status_code, url.split("//")[-1], model, ct, len(r.text or ""))
        return r

    def complete(self, system: str, prompt: str, json_mode: bool = True, max_tokens: int = 4000) -> str:
        candidates = [self._endpoint] if self._endpoint else ENDPOINTS
        last = [""]
        for url, keep_prefix, accept in candidates:
            text = self._try_endpoint(url, keep_prefix, accept, system, prompt, json_mode, max_tokens, last)
            if text is not None:
                self._endpoint = (url, keep_prefix, accept)
                return text
        raise LLMError(f"All GitHub Models endpoints failed. Last: {last[0]}")

    def _try_endpoint(self, url, keep_prefix, accept, system, prompt, json_mode, max_tokens, last) -> str | None:
        """Return a completion from this endpoint, or None to move to the next endpoint."""
        for model in self.models:
            name = self._model_name(model, keep_prefix)
            for attempt in range(1, self.max_retries + 1):
                try:
                    r = self._post(url, accept, name, system, prompt, json_mode, max_tokens)
                except requests.RequestException as exc:
                    last[0] = f"network {exc.__class__.__name__}"
                    self._backoff(attempt, last[0])
                    continue
                ct = r.headers.get("content-type", "")
                if r.status_code == 200 and "json" in ct:
                    try:
                        text = r.json()["choices"][0]["message"]["content"]
                    except (ValueError, KeyError, IndexError) as exc:
                        last[0] = f"bad json at {url}: {exc}"
                        log.warning("%s 200 but no choices: %s", url, str(r.text)[:200])
                        break  # next model
                    if text and text.strip():
                        self.last_model = name
                        log.info("GitHub Models OK via %s model=%s", url, name)
                        return text
                    last[0] = "empty completion"
                    self._backoff(attempt, last[0])
                    continue
                if r.status_code == 200:
                    last[0] = f"200 non-json at {url}: {str(r.text)[:60]!r}"
                    log.warning(last[0])
                    return None  # wrong endpoint entirely -> skip it
                if r.status_code in (401, 403):
                    last[0] = f"{r.status_code} auth at {url}: {r.text[:200]}"
                    log.warning(last[0])
                    return None  # token not accepted here -> try the next endpoint
                if r.status_code == 404:
                    last[0] = f"404 {name} at {url}"
                    break  # next model
                if r.status_code in RETRYABLE:
                    last[0] = f"{r.status_code} at {url}"
                    if r.status_code == 429 and attempt >= 2:
                        break
                    self._backoff(attempt, last[0], r.headers.get("retry-after"))
                    continue
                last[0] = f"{r.status_code} at {url}: {r.text[:200]}"
                log.warning(last[0])
                break  # next model
        return None

    def _backoff(self, attempt: int, why: str, retry_after: str | None = None):
        pause = min(60, int(retry_after)) if (retry_after and retry_after.isdigit()) else min(45, 5 * 2 ** (attempt - 1))
        log.warning("GitHub Models retry %d (%s) in %ds", attempt, why, pause)
        self.sleep(pause)
