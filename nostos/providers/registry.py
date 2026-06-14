"""Provider registry — wires configured providers from settings."""

from __future__ import annotations

from functools import lru_cache

from nostos.config import get_settings
from nostos.providers.base import LLMProvider
from nostos.providers.ollama import OllamaProvider
from nostos.providers.openai_compatible import OpenAICompatibleProvider


@lru_cache
def _registry() -> dict[str, LLMProvider]:
    settings = get_settings()
    providers: dict[str, LLMProvider] = {}

    providers["openai"] = OpenAICompatibleProvider(
        name="openai",
        base_url=settings.openai_base_url,
        api_key=settings.openai_api_key,
        static_models=["gpt-4o", "gpt-4o-mini", "o3-mini"],
    )
    providers["ollama"] = OllamaProvider(base_url=settings.ollama_base_url)
    providers["openrouter"] = OpenAICompatibleProvider(
        name="openrouter",
        base_url="https://openrouter.ai/api/v1",
        api_key=settings.openrouter_api_key,
        static_models=["anthropic/claude-3.5-sonnet", "meta-llama/llama-3.1-70b-instruct"],
    )
    return providers


def list_providers(only_available: bool = False) -> list[str]:
    items = _registry()
    if only_available:
        return [name for name, p in items.items() if p.available()]
    return list(items.keys())


def get_provider(name: str) -> LLMProvider:
    providers = _registry()
    if name not in providers:
        raise KeyError(f"Unknown provider: {name}")
    return providers[name]
