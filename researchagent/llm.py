"""LLM client for HermesResearch.

Backends:

- ``openrouter``: OpenAI-compatible Chat Completions API on openrouter.ai,
  giving access to Hermes 3 (NousResearch) and other open models with one key.
- ``openai``: direct OpenAI Chat Completions.
- ``anthropic``: direct Anthropic Messages API.
- ``dryrun``: deterministic local backend used for tests, offline demos, and
  reproducible application screenshots.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass


@dataclass
class LLMResponse:
    content: str
    prompt_tokens: int
    completion_tokens: int
    backend: str
    model: str

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


class LLMClient:
    DEFAULT_MODELS = {
        "openrouter": "nousresearch/hermes-3-llama-3.1-70b",
        "openai": "gpt-4o-mini",
        "anthropic": "claude-3-5-sonnet-latest",
        "dryrun": "hermes-dryrun-stub-1",
    }

    def __init__(self, backend: str = "dryrun", model: str | None = None):
        self.backend = backend
        self.model = model or self.DEFAULT_MODELS.get(backend, "hermes-dryrun-stub-1")

    def complete(self, system: str, messages: list[dict]) -> LLMResponse:
        if self.backend == "openrouter":
            return self._chat_completions(
                "https://openrouter.ai/api/v1/chat/completions",
                api_key=os.environ.get("OPENROUTER_API_KEY"),
                system=system,
                messages=messages,
                extra_headers={
                    "HTTP-Referer": "https://github.com/hirarano/research-agent",
                    "X-Title": "HermesResearch",
                },
                env_var_name="OPENROUTER_API_KEY",
            )
        if self.backend == "openai":
            return self._chat_completions(
                "https://api.openai.com/v1/chat/completions",
                api_key=os.environ.get("OPENAI_API_KEY"),
                system=system,
                messages=messages,
                env_var_name="OPENAI_API_KEY",
            )
        if self.backend == "anthropic":
            return self._call_anthropic(system, messages)
        return self._call_dryrun(system, messages)

    # ---- openai-compatible chat completions (used by openai + openrouter) ----

    def _chat_completions(
        self,
        endpoint: str,
        api_key: str | None,
        system: str,
        messages: list[dict],
        env_var_name: str,
        extra_headers: dict | None = None,
    ) -> LLMResponse:
        if not api_key:
            raise RuntimeError(f"{env_var_name} is not set")
        body = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, *messages],
            "temperature": 0.2,
        }
        headers = {
            "content-type": "application/json",
            "authorization": f"Bearer {api_key}",
        }
        if extra_headers:
            headers.update(extra_headers)
        request = urllib.request.Request(
            endpoint,
            data=json.dumps(body).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=120) as response:
            payload = json.loads(response.read().decode("utf-8"))
        usage = payload.get("usage", {})
        return LLMResponse(
            content=payload["choices"][0]["message"]["content"],
            prompt_tokens=usage.get("prompt_tokens", 0),
            completion_tokens=usage.get("completion_tokens", 0),
            backend=self.backend,
            model=self.model,
        )

    def _call_anthropic(self, system: str, messages: list[dict]) -> LLMResponse:
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise RuntimeError("ANTHROPIC_API_KEY is not set")
        body = {
            "model": self.model,
            "system": system,
            "messages": messages,
            "max_tokens": 1024,
        }
        request = urllib.request.Request(
            "https://api.anthropic.com/v1/messages",
            data=json.dumps(body).encode("utf-8"),
            headers={
                "content-type": "application/json",
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
            },
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=120) as response:
            payload = json.loads(response.read().decode("utf-8"))
        usage = payload.get("usage", {})
        text = "".join(b.get("text", "") for b in payload.get("content", []) if b.get("type") == "text")
        return LLMResponse(
            content=text,
            prompt_tokens=usage.get("input_tokens", 0),
            completion_tokens=usage.get("output_tokens", 0),
            backend="anthropic",
            model=self.model,
        )

    def _call_dryrun(self, system: str, messages: list[dict]) -> LLMResponse:
        last_user = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
        if "plan_query" in last_user:
            content = json.dumps({"tool": "search_web", "args": {"query": _extract_query(last_user)}})
        elif "fetch_top" in last_user:
            url = _extract_first_url(last_user)
            content = json.dumps({"tool": "fetch_url", "args": {"url": url}})
        elif "extract_facts" in last_user:
            content = json.dumps({"tool": "extract_facts", "args": {"focus": _extract_query(last_user)}})
        else:
            content = json.dumps({"tool": "finish", "args": {"summary": "report ready"}})
        prompt_chars = len(system) + sum(len(m["content"]) for m in messages)
        return LLMResponse(
            content=content,
            prompt_tokens=max(1, prompt_chars // 4),
            completion_tokens=max(1, len(content) // 4),
            backend="dryrun",
            model=self.model,
        )


def _extract_query(text: str) -> str:
    marker = "question:"
    idx = text.lower().find(marker)
    if idx == -1:
        return text.strip()[:120]
    return text[idx + len(marker):].split("\n")[0].strip()


def _extract_first_url(text: str) -> str:
    import re
    match = re.search(r"https?://\S+", text)
    return match.group(0) if match else "https://example.com"
