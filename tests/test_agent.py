"""Tests for the agent loop and tools (no network — fake provider)."""

from pathlib import Path

import pytest

from nostos.agent.loop import AgentLoop
from nostos.agent.tools import build_toolset
from nostos.services.memory import MemoryStore


class ScriptedProvider:
    """A provider that returns a fixed sequence of replies, ignoring input."""

    name = "scripted"

    def __init__(self, replies):
        self._replies = list(replies)
        self._i = 0

    def available(self):
        return True

    async def list_models(self):
        return ["scripted-1"]

    async def complete(self, messages, model, **kwargs):
        reply = self._replies[min(self._i, len(self._replies) - 1)]
        self._i += 1
        return reply

    async def stream(self, messages, model, **kwargs):
        yield await self.complete(messages, model, **kwargs)


def _toolset(tmp_path: Path):
    return build_toolset(MemoryStore(tmp_path / "mem.json"))


async def test_agent_returns_final_when_no_tool_call(tmp_path):
    provider = ScriptedProvider(["Here is the final answer."])
    loop = AgentLoop(provider, "scripted-1", _toolset(tmp_path))
    result = await loop.run("say something")
    assert result.answer == "Here is the final answer."
    assert result.steps[-1].kind == "final"


async def test_agent_executes_tool_then_finishes(tmp_path):
    # First reply asks to remember; second reply is the final answer.
    provider = ScriptedProvider(
        [
            '{"tool": "remember", "args": {"text": "user likes the sea"}}',
            "Done — I saved that.",
        ]
    )
    loop = AgentLoop(provider, "scripted-1", _toolset(tmp_path))
    result = await loop.run("remember that I like the sea")
    kinds = [s.kind for s in result.steps]
    assert "tool_call" in kinds
    assert "tool_result" in kinds
    assert result.answer == "Done — I saved that."
    # the memory store actually got the fact
    store = MemoryStore(tmp_path / "mem.json")
    assert any("sea" in m.text for m in store.all())


async def test_agent_respects_step_limit(tmp_path):
    # Always asks for a tool → never finishes naturally.
    provider = ScriptedProvider(['{"tool": "recall", "args": {"query": "x"}}'])
    loop = AgentLoop(provider, "scripted-1", _toolset(tmp_path), max_steps=2)
    result = await loop.run("loop forever")
    assert "step limit" in result.answer.lower()


def test_shell_tool_blocks_non_allowlisted(tmp_path):
    toolset = _toolset(tmp_path)
    out = toolset["shell"].run(command="rm -rf /")
    assert "not in the allowlist" in out


def test_shell_tool_runs_allowlisted(tmp_path):
    toolset = _toolset(tmp_path)
    out = toolset["shell"].run(command="echo hello")
    assert "hello" in out


@pytest.mark.parametrize("text,expected", [
    ('{"tool": "x", "args": {}}', ("x", {})),
    ("no json here", None),
    ("prefix {\"tool\": \"y\", \"args\": {\"a\": 1}} suffix", ("y", {"a": 1})),
])
def test_parse_tool_call(text, expected):
    assert AgentLoop._parse_tool_call(text) == expected
