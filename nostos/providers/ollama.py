"""Native Ollama provider.

Ollama exposes an OpenAI-compatible surface at /v1, but its native /api/tags
and /api/chat endpoints give richer local model info, so we talk to those.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

import httpx

from nostos.providers.base import ChatMessage, ProviderError


class OllamaProvider:
    name = "ollama"

    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")

    def available(self) -> bool:
        return bool(self.base_url)

    async def list_models(self) -> list[str]:
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                resp = await client.get(f"{self.base_url}/api/tags")
                resp.raise_for_status()
                data = resp.json()
                return sorted(m["name"] for m in data.get("models", []))
        except (httpx.HTTPError, KeyError, json.JSONDecodeError):
            return []

    async def complete(
        self, messages: list[ChatMessage], model: str, **kwargs: Any
    ) -> str:
        chunks = [c async for c in self.stream(messages, model, **kwargs)]
        return "".join(chunks)

    async def stream(
        self, messages: list[ChatMessage], model: str, **kwargs: Any
    ) -> AsyncIterator[str]:
        payload = {
            "model": model,
            "messages": [m.as_dict() for m in messages],
            "stream": True,
        }
        try:
            async with httpx.AsyncClient(timeout=300) as client:
                async with client.stream(
                    "POST", f"{self.base_url}/api/chat", json=payload
                ) as resp:
                    resp.raise_for_status()
                    async for line in resp.aiter_lines():
                        if not line.strip():
                            continue
                        try:
                            chunk = json.loads(line)
                            content = chunk.get("message", {}).get("content")
                            if content:
                                yield content
                        except json.JSONDecodeError:
                            continue
        except httpx.HTTPError as exc:
            raise ProviderError(f"Ollama stream failed: {exc}") from exc
