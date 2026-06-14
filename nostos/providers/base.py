"""Provider interface shared by every LLM backend."""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable


class ProviderError(RuntimeError):
    """Raised when a provider call fails (network, auth, bad model, etc.)."""


@dataclass
class ChatMessage:
    role: str  # "system" | "user" | "assistant" | "tool"
    content: str

    def as_dict(self) -> dict[str, str]:
        return {"role": self.role, "content": self.content}


@runtime_checkable
class LLMProvider(Protocol):
    """An async, streaming chat-completion provider.

    Implementations must support both a one-shot `complete` and a token
    `stream`. `available()` lets the UI grey out providers that lack config
    (e.g. no API key) without raising.
    """

    name: str

    def available(self) -> bool: ...

    async def list_models(self) -> list[str]: ...

    async def complete(
        self, messages: list[ChatMessage], model: str, **kwargs: Any
    ) -> str: ...

    def stream(
        self, messages: list[ChatMessage], model: str, **kwargs: Any
    ) -> AsyncIterator[str]: ...
