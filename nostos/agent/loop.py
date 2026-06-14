"""The agent loop: give the model tools and let it run a task to completion.

This mirrors Odysseus's Agent pillar in miniature: a bounded reason→act→observe
loop. The model emits tool calls, we execute them against the toolset, feed the
results back, and repeat until it produces a final answer or hits the step cap.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from nostos.agent.tools import Tool
from nostos.providers.base import ChatMessage, LLMProvider

_SYSTEM = """\
You are Nostos, a capable local agent. You may call tools to gather information
or act. Think step by step. When you have enough information, reply to the user
directly without calling a tool. Never fabricate tool output.
"""


@dataclass
class AgentStep:
    kind: str  # "tool_call" | "tool_result" | "final"
    detail: str
    tool: str | None = None


@dataclass
class AgentResult:
    answer: str
    steps: list[AgentStep] = field(default_factory=list)


class AgentLoop:
    def __init__(
        self,
        provider: LLMProvider,
        model: str,
        toolset: dict[str, Tool],
        max_steps: int = 6,
    ) -> None:
        self.provider = provider
        self.model = model
        self.toolset = toolset
        self.max_steps = max_steps

    async def run(self, task: str) -> AgentResult:
        messages = [
            ChatMessage(role="system", content=_SYSTEM),
            ChatMessage(role="user", content=task),
        ]
        steps: list[AgentStep] = []

        for _ in range(self.max_steps):
            tools_schema = [t.schema() for t in self.toolset.values()]
            raw = await self.provider.complete(
                messages, self.model, tools=tools_schema
            )
            call = self._parse_tool_call(raw)
            if call is None:
                steps.append(AgentStep(kind="final", detail=raw))
                return AgentResult(answer=raw, steps=steps)

            tool_name, args = call
            steps.append(
                AgentStep(kind="tool_call", detail=json.dumps(args), tool=tool_name)
            )
            tool = self.toolset.get(tool_name)
            if tool is None:
                observation = f"error: unknown tool '{tool_name}'"
            else:
                try:
                    observation = tool.run(**args)
                except TypeError as exc:
                    observation = f"error: bad arguments for {tool_name}: {exc}"

            steps.append(
                AgentStep(kind="tool_result", detail=observation, tool=tool_name)
            )
            messages.append(ChatMessage(role="assistant", content=raw))
            messages.append(
                ChatMessage(role="tool", content=f"[{tool_name}] {observation}")
            )

        final = "Reached step limit before completing the task."
        steps.append(AgentStep(kind="final", detail=final))
        return AgentResult(answer=final, steps=steps)

    @staticmethod
    def _parse_tool_call(text: str) -> tuple[str, dict] | None:
        """Detect a tool call.

        We accept a JSON object of the form {"tool": "...", "args": {...}}
        anywhere in the model's reply. Providers with native tool-calling can
        be wired in by overriding this method; the JSON convention keeps the
        loop provider-agnostic and testable offline.
        """
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end < start:
            return None
        try:
            obj = json.loads(text[start : end + 1])
        except json.JSONDecodeError:
            return None
        if isinstance(obj, dict) and "tool" in obj:
            return obj["tool"], obj.get("args", {})
        return None
