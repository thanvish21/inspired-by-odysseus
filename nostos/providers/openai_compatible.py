"""Provider for any OpenAI-compatible /chat/completions endpoint.

This single class covers OpenAI, OpenRouter, vLLM, LM Studio, llama.cpp's
server, and most local runtimes — they all speak the same wire format. We only
vary base URL, API key, and the default model list.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

import httpx

from nostos.providers.base import ChatMessage, ProviderError


class OpenAICompatibleProvider:
    def __init__(
        self,
        name: str,
        base_url: str,
        api_key: str | None,
        static_models: list[str] | None = None,
    ) -> None:
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self._static_models = static_models or []

    def available(self) -> bool:
        # Local runtimes (no key) are available if a base URL is set; hosted
        # providers require a key.
        if self.api_key:
            return True
        return "localhost" in self.base_url or "127.0.0.1" in self.base_url or self.base_url.startswith("http://host.docker.internal")

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    async def list_models(self) -> list[str]:
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(f"{self.base_url}/models", headers=self._headers())
                resp.raise_for_status()
                data = resp.json()
                return sorted(m["id"] for m in data.get("data", []))
        except (httpx.HTTPError, KeyError, json.JSONDecodeError):
            # Fall back to a configured static list when discovery isn't supported.
            return self._static_models

    async def complete(
        self, messages: list[ChatMessage], model: str, **kwargs: Any
    ) -> str:
        payload = {
            "model": model,
            "messages": [m.as_dict() for m in messages],
            "stream": False,
            **kwargs,
        }
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                resp = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers=self._headers(),
                    json=payload,
                )
                resp.raise_for_status()
                data = resp.json()
                return data["choices"][0]["message"]["content"]
        except httpx.HTTPError as exc:
            raise ProviderError(f"{self.name} request failed: {exc}") from exc
        except (KeyError, IndexError) as exc:
            raise ProviderError(f"{self.name} returned an unexpected payload") from exc

    async def stream(
        self, messages: list[ChatMessage], model: str, **kwargs: Any
    ) -> AsyncIterator[str]:
        payload = {
            "model": model,
            "messages": [m.as_dict() for m in messages],
            "stream": True,
            **kwargs,
        }
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                async with client.stream(
                    "POST",
                    f"{self.base_url}/chat/completions",
                    headers=self._headers(),
                    json=payload,
                ) as resp:
                    resp.raise_for_status()
                    async for line in resp.aiter_lines():
                        if not line.startswith("data:"):
                            continue
                        data = line[len("data:"):].strip()
                        if data == "[DONE]":
                            break
                        try:
                            chunk = json.loads(data)
                            delta = chunk["choices"][0]["delta"].get("content")
                            if delta:
                                yield delta
                        except (json.JSONDecodeError, KeyError, IndexError):
                            continue
        except httpx.HTTPError as exc:
            raise ProviderError(f"{self.name} stream failed: {exc}") from exc
