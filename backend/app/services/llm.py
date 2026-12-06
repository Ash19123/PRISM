"""Provider-agnostic LLM client (optional).

Configured by LLM_PROVIDER (anthropic | openai | openai-compatible), LLM_MODEL,
LLM_API_KEY and LLM_BASE_URL. Without a key the application still works; the UI shows
that no model is configured. Output from a model is *proposal only*: it must pass the
same deterministic gates (novelty, diversity, Docker/Harbor validation, mutation) as any
other candidate before it can be certified.
"""
from __future__ import annotations

import json
import re

import httpx

from ..core.config import settings


def status() -> dict:
    cfg = {
        "provider": settings.llm_provider or None, "model": settings.llm_model or None,
        "base_url": settings.llm_base_url or None, "api_key_configured": bool(settings.llm_api_key),
    }
    cfg["configured"] = bool(settings.llm_provider and settings.llm_model and settings.llm_api_key)
    cfg["message"] = ("LLM provider configured; model proposals are enabled (validated by deterministic gates)."
                      if cfg["configured"] else
                      "No LLM configured (set LLM_PROVIDER, LLM_MODEL, LLM_API_KEY). Repository analysis and "
                      "the deterministic validation pipeline still run; candidate bundles come from the "
                      "authored library only.")
    return cfg


def configured() -> bool:
    return status()["configured"]


def complete(prompt: str, system: str = "", max_tokens: int = 4000, timeout: float = 120) -> str:
    if not configured():
        raise RuntimeError("LLM is not configured")
    provider = settings.llm_provider.lower()
    if provider == "anthropic":
        url = (settings.llm_base_url or "https://api.anthropic.com").rstrip("/") + "/v1/messages"
        r = httpx.post(url, timeout=timeout, headers={"x-api-key": settings.llm_api_key,
                                                      "anthropic-version": "2023-06-01"},
                       json={"model": settings.llm_model, "max_tokens": max_tokens, "system": system,
                             "messages": [{"role": "user", "content": prompt}]})
        r.raise_for_status()
        return "".join(b.get("text", "") for b in r.json().get("content", []))
    base = (settings.llm_base_url or "https://api.openai.com/v1").rstrip("/")
    r = httpx.post(base + "/chat/completions", timeout=timeout,
                   headers={"Authorization": f"Bearer {settings.llm_api_key}"},
                   json={"model": settings.llm_model, "max_tokens": max_tokens,
                         "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]})
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


def complete_json(prompt: str, system: str = "", **kw) -> object:
    text = complete(prompt, system, **kw)
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    return json.loads(m.group(1) if m else text)
