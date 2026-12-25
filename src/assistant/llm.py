"""
Thin wrapper around whichever LLM provider is configured in .env
(LLM_PROVIDER=ollama|openai). Both the chat assistant and the interview
question generator use this so there's a single place that knows how to talk
to a model. If no provider is reachable, `call_llm` raises — callers are
expected to catch that and fall back to a rule-based response, so the
features stay usable even with nothing configured.
"""

from __future__ import annotations

import os

import requests


class LLMUnavailable(RuntimeError):
    """Raised when no configured LLM provider could be reached."""


def _call_ollama(system_prompt: str, messages: list[dict]) -> str:
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/") 
    model = os.getenv("OLLAMA_MODEL", "llama3.1")

    payload_messages = [{"role": "system", "content": system_prompt}, *messages]
    response = requests.post(
        f"{base_url}/api/chat",
        json={"model": model, "messages": payload_messages, "stream": False},
        timeout=60,
    )
    response.raise_for_status()
    data = response.json()
    content = data.get("message", {}).get("content")
    if not content:
        raise LLMUnavailable("Ollama returned an empty response")
    return content


def _call_openai(system_prompt: str, messages: list[dict]) -> str:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise LLMUnavailable("OPENAI_API_KEY is not set")

    from openai import OpenAI  # imported lazily so it's an optional dependency

    client = OpenAI(api_key=api_key)
    model = os.getenv("OPENAI_MODEL", "gpt-5-mini")
    completion = client.chat.completions.create(
        model=model,
        messages=[{"role": "system", "content": system_prompt}, *messages],
    )
    content = completion.choices[0].message.content
    if not content:
        raise LLMUnavailable("OpenAI returned an empty response")
    return content


def call_llm(system_prompt: str, messages: list[dict]) -> str:
    """
    messages: list of {"role": "user"|"assistant", "content": str}, in order,
    ending with the newest user message.
    """
    provider = os.getenv("LLM_PROVIDER", "ollama").lower() # detect provider from env var, default to ollama

    try:
        if provider == "openai":
            return _call_openai(system_prompt, messages)
        return _call_ollama(system_prompt, messages)
    except LLMUnavailable:
        raise
    except Exception as exc:  # network errors, missing server, etc.
        raise LLMUnavailable(str(exc)) from exc
