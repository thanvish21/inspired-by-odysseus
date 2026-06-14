"""LLM provider abstraction.

Every provider implements the same async streaming interface, so the rest of
Nostos never cares whether tokens come from OpenAI, a local Ollama model, or
OpenRouter. New providers are one small class + one registry entry.
"""

from nostos.providers.base import ChatMessage, LLMProvider, ProviderError
from nostos.providers.registry import get_provider, list_providers

__all__ = [
    "ChatMessage",
    "LLMProvider",
    "ProviderError",
    "get_provider",
    "list_providers",
]
