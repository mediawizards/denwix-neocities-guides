"""Minimal client for the Groq chat-completions API (OpenAI-compatible).

Free and fast. Auth: a Groq API key (console.groq.com/keys) exposed to the job as
the GROQ_API_KEY environment variable (set as a GitHub Actions secret). No PC, no paid key.
"""
from __future__ import annotations

import logging
import os
import re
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
                 default_max_tokens: int = 8000, key: str | None = None, name: str = "groq"):
        self.key = key
        self.name = name
        self.models = models or DEFAULT_MODELS
        self.temperature = temperature
        self.max_retries = max_retries
        self.session = session or requests.Session()
        self.sleep = sleep
        self.default_max_tokens = default_max_tokens
        self.last_model: str | None = None
        self._working_models: list[str] | None = None  # cache once self-repair finds a live model
        self._all_404 = False

    def complete(self, system: str, prompt: str, json_mode: bool = True, max_tokens: int | None = None) -> str:
        max_tokens = max_tokens or self.default_max_tokens
        headers = {"Authorization": f"Bearer {self.key or _token()}", "Content-Type": "application/json"}
        models = list(self._working_models or self.models)
        try:
            return self._run(models, headers, system, prompt, json_mode, max_tokens)
        except LLMError as exc:
            # Self-repair: Groq retires model ids over time. If every configured model is gone
            # (404 model_not_found), discover the key's live chat models and retry automatically.
            if not self._all_404:
                raise
            found = [m for m in self._discover(headers) if m not in models][:3]
            if not found:
                raise LLMError("All configured Groq models are gone and no chat replacement was found") from exc
            log.warning("Self-repair: configured Groq models retired; switching to %s", found)
            self._working_models = found
            return self._run(found, headers, system, prompt, json_mode, max_tokens)

    def _run(self, models: list[str], headers: dict, system: str, prompt: str,
             json_mode: bool, max_tokens: int) -> str:
        self._all_404 = True  # cleared the moment any model gives a non-404 answer
        last = ""
        for model in models:
            body = {
                "model": model,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                "temperature": self.temperature,
                "max_tokens": max_tokens,
            }
            if json_mode:
                body["response_format"] = {"type": "json_object"}
            if "gpt-oss" in model:
                body["reasoning_effort"] = "medium"
            for attempt in range(1, self.max_retries + 1):
                try:
                    r = self.session.post(ENDPOINT, headers=headers, json=body, timeout=90)
                except requests.RequestException as exc:
                    self._all_404 = False
                    last = f"network {exc.__class__.__name__}"
                    self._backoff(attempt, last)
                    continue
                log.info("Groq HTTP %s model=%s len=%s", r.status_code, model, len(r.text or ""))
                if r.status_code == 200:
                    self._all_404 = False
                    try:
                        text = r.json()["choices"][0]["message"]["content"]
                    except (ValueError, KeyError, IndexError) as exc:
                        last = f"bad response from {model}: {exc}; body[:300]={str(r.text)[:300]!r}"
                        log.warning(last)
                        break  # next model
                    if text and text.strip():
                        self.last_model = model
                        self._working_models = [model]  # stick to a known-good model for the rest of the run
                        log.info("Groq OK model=%s (attempt %d)", model, attempt)
                        return text
                    last = "empty completion"
                    self._backoff(attempt, last)
                    continue
                if r.status_code in (401, 403):
                    self._all_404 = False
                    raise LLMError(f"Groq rejected the key ({r.status_code}). Body: {r.text[:300]}")
                if r.status_code == 404:
                    last = f"{model} 404: {r.text[:200]}"
                    log.warning(last)
                    break  # next model (keep _all_404 so self-repair can kick in)
                self._all_404 = False
                if r.status_code in RETRYABLE:
                    last = f"{model} {r.status_code}"
                    self._backoff(attempt, last, r.headers.get("retry-after"))
                    continue
                last = f"{model} {r.status_code}: {r.text[:300]}"
                log.warning(last)
                break  # next model
        raise LLMError(f"All Groq attempts failed. Last: {last}")

    # model ids that are not general chat models
    _NOT_CHAT = ("whisper", "orpheus", "tts", "guard", "embed", "rerank", "moderation", "safeguard")

    def _discover(self, headers: dict) -> list[str]:
        """Live chat models this key can use, best first. Lets the pipeline survive Groq model renames."""
        try:
            r = self.session.get("https://api.groq.com/openai/v1/models", headers=headers, timeout=30)
            ids = [m.get("id", "") for m in r.json().get("data", []) if m.get("id")]
        except Exception as exc:  # noqa: BLE001
            log.error("Could not list Groq models: %s", exc)
            return []
        chat = [i for i in ids if not any(bad in i.lower() for bad in self._NOT_CHAT)]

        def size(i: str) -> int:
            m = re.search(r"(\d+)\s*b\b", i.lower())
            return int(m.group(1)) if m else 15  # unknown-size models rank mid

        chat.sort(key=lambda i: (size(i), "instruct" in i.lower() or "versatile" in i.lower()), reverse=True)
        log.info("Groq chat models available to this key: %s", chat[:8])
        return chat

    def _backoff(self, attempt: int, why: str, retry_after: str | None = None):
        pause = min(60, int(float(retry_after))) if (retry_after and retry_after.replace(".", "", 1).isdigit()) \
            else min(45, 5 * 2 ** (attempt - 1))
        log.warning("Groq retry %d (%s) in %ds", attempt, why, pause)
        self.sleep(pause)


# ---------------------------------------------------------------------------
# Self-repair across providers: if Groq is down, out of quota or the key is dead, the run falls through
# to other free OpenAI-compatible APIs whose secrets are present. Missing secrets are simply skipped.
FALLBACKS = [
    # (name, endpoint or callable(env)->endpoint, key env names, models)
    ("gemini", "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
     ("GEMINI_API_KEY", "GEMINI_API_KEYS"), ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-2.5-flash-lite"]),
    ("cloudflare", lambda: (f"https://api.cloudflare.com/client/v4/accounts/{os.environ.get('CLOUDFLARE_ACCOUNT_ID', '').strip()}"
                            "/ai/v1/chat/completions") if os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip() else "",
     ("CLOUDFLARE_API_TOKEN",), ["@cf/openai/gpt-oss-120b", "@cf/meta/llama-3.3-70b-instruct-fp8-fast"]),
    ("openrouter", "https://openrouter.ai/api/v1/chat/completions",
     ("OPENROUTER_API_KEY",), ["openai/gpt-oss-120b:free", "meta-llama/llama-3.3-70b-instruct:free"]),
]


class OpenAICompatLLM:
    """One fallback provider. A comma/newline separated key list rotates key by key."""

    def __init__(self, name: str, endpoint: str, keys: list[str], models: list[str],
                 temperature: float = 0.8, session: requests.Session | None = None):
        self.name, self.endpoint, self.keys, self.models = name, endpoint, keys, models
        self.temperature = temperature
        self.session = session or requests.Session()
        self.last_model: str | None = None

    def complete(self, system: str, prompt: str, json_mode: bool = True, max_tokens: int | None = None) -> str:
        last = ""
        for key in self.keys:
            for model in self.models:
                body = {"model": model, "temperature": self.temperature, "max_tokens": max_tokens or 8000,
                        "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}
                if json_mode and self.name != "cloudflare":
                    body["response_format"] = {"type": "json_object"}
                for attempt in range(2):
                    try:
                        r = self.session.post(self.endpoint, json=body, timeout=120,
                                              headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
                    except requests.RequestException as exc:
                        last = f"{self.name} network {exc.__class__.__name__}"
                        time.sleep(5)
                        continue
                    log.info("%s HTTP %s model=%s", self.name, r.status_code, model)
                    if r.status_code == 200:
                        try:
                            text = r.json()["choices"][0]["message"]["content"]
                        except (ValueError, KeyError, IndexError, TypeError):
                            text = ""
                        if text and text.strip():
                            self.last_model = f"{self.name}:{model}"
                            return text
                        last = f"{self.name} {model} empty"
                        break
                    last = f"{self.name} {model} {r.status_code}: {r.text[:160]}"
                    if r.status_code in (401, 403):
                        break  # this key is dead: next model won't help much, but cheap to try
                    if r.status_code in (429, 500, 502, 503, 504) and attempt == 0:
                        time.sleep(10)
                        continue
                    break
        raise LLMError(f"{self.name} failed. Last: {last}")


def _keys(names) -> list[str]:
    out = []
    for n in names:
        out += [k.strip() for k in re.split(r"[,\s]+", os.environ.get(n, "")) if k.strip()]
    return list(dict.fromkeys(out))


class ChainLLM:
    """Groq first (with its own model self-repair), then every configured fallback provider.
    Once a provider answers, it is tried first for the rest of the run."""

    def __init__(self, providers: list):
        self.providers = providers
        self.last_model: str | None = None

    def complete(self, system: str, prompt: str, json_mode: bool = True, max_tokens: int | None = None) -> str:
        errors = []
        for p in list(self.providers):
            try:
                text = p.complete(system, prompt, json_mode=json_mode, max_tokens=max_tokens)
            except LLMError as exc:
                errors.append(str(exc)[:200])
                log.warning("Provider failed, trying the next one: %s", str(exc)[:200])
                continue
            self.last_model = getattr(p, "last_model", None)
            if self.providers[0] is not p:
                self.providers.remove(p)
                self.providers.insert(0, p)
            return text
        raise LLMError("Every AI provider failed: " + " | ".join(errors))


def make_llm() -> ChainLLM:
    providers: list = []
    # every Groq key (GROQ_API_KEY may hold a comma list, plus GROQ_API_KEY_2/_3) is its own provider:
    # a second Groq account has its own free quota, so it is a real backup when the first runs out
    for i, key in enumerate(_keys(("GROQ_API_KEY", "GROQ_TOKEN", "GROQ_API_KEY_2", "GROQ_API_KEY_3")), 1):
        providers.append(GroqLLM(key=key, name=f"groq{i}"))
    for name, endpoint, key_names, models in FALLBACKS:
        ep = endpoint() if callable(endpoint) else endpoint
        keys = _keys(key_names)
        if ep and keys:
            providers.append(OpenAICompatLLM(name, ep, keys, models))
    if not providers:
        raise LLMError("No AI key configured (GROQ_API_KEY / GROQ_API_KEY_2 / GEMINI_API_KEY / OPENROUTER_API_KEY / Cloudflare)")
    log.info("AI providers in order: %s", [getattr(p, "name", "groq") for p in providers])
    return ChainLLM(providers)
