"""Built-in agent tools.

Each tool is a plain callable with a JSON schema. The agent loop exposes these
to the model; the model decides when to call them. Tools are intentionally
safe-by-default: the shell tool runs in a restricted allowlist, never a raw
shell, so an agent can't wander off your machine.
"""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from nostos.services.memory import MemoryStore


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]
    run: Callable[..., str]

    def schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


# Commands the shell tool is permitted to run. Anything else is refused.
_SHELL_ALLOWLIST = {"ls", "cat", "echo", "pwd", "wc", "head", "tail", "grep", "find"}


def _shell(command: str) -> str:
    parts = command.split()
    if not parts:
        return "error: empty command"
    if parts[0] not in _SHELL_ALLOWLIST:
        return f"error: '{parts[0]}' is not in the allowlist {sorted(_SHELL_ALLOWLIST)}"
    if shutil.which(parts[0]) is None:
        return f"error: '{parts[0]}' not found on PATH"
    try:
        result = subprocess.run(
            parts, capture_output=True, text=True, timeout=15, check=False
        )
        return (result.stdout or result.stderr or "").strip()[:4000]
    except subprocess.TimeoutExpired:
        return "error: command timed out"


def _read_file(path: str, max_bytes: int = 8000) -> str:
    p = Path(path).expanduser()
    if not p.is_file():
        return f"error: not a file: {path}"
    try:
        return p.read_text(errors="replace")[:max_bytes]
    except OSError as exc:
        return f"error: {exc}"


def build_toolset(memory: MemoryStore) -> dict[str, Tool]:
    """Construct the default toolset, closing over the user's memory store."""

    def _remember(text: str, tags: str = "") -> str:
        tag_list = [t.strip() for t in tags.split(",") if t.strip()]
        item = memory.remember(text, tag_list)
        return f"remembered as {item.id}"

    def _recall(query: str) -> str:
        hits = memory.recall(query, top_k=5)
        if not hits:
            return "no relevant memories"
        return "\n".join(f"- ({h.score}) {h.text}" for h in hits)

    tools = [
        Tool(
            name="shell",
            description="Run a read-only shell command from a safe allowlist.",
            parameters={
                "type": "object",
                "properties": {"command": {"type": "string"}},
                "required": ["command"],
            },
            run=lambda command: _shell(command),
        ),
        Tool(
            name="read_file",
            description="Read the contents of a text file on the host.",
            parameters={
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
            },
            run=lambda path: _read_file(path),
        ),
        Tool(
            name="remember",
            description="Persist a fact to long-term memory for future sessions.",
            parameters={
                "type": "object",
                "properties": {
                    "text": {"type": "string"},
                    "tags": {"type": "string", "description": "comma-separated"},
                },
                "required": ["text"],
            },
            run=_remember,
        ),
        Tool(
            name="recall",
            description="Search long-term memory for relevant facts.",
            parameters={
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
            run=_recall,
        ),
    ]
    return {t.name: t for t in tools}
