"""Agent endpoint: run a task with the tool loop."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from nostos.agent.loop import AgentLoop
from nostos.agent.tools import build_toolset
from nostos.config import get_settings
from nostos.core.database import User
from nostos.providers import ProviderError, get_provider
from nostos.routes.deps import current_user
from nostos.services.memory import MemoryStore

router = APIRouter(prefix="/api/agent", tags=["agent"])


class RunIn(BaseModel):
    provider: str = "openai"
    model: str
    task: str
    max_steps: int = 6


@router.post("/run")
async def run(body: RunIn, user: User = Depends(current_user)):
    try:
        provider = get_provider(body.provider)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc

    settings = get_settings()
    memory = MemoryStore(settings.memory_path / "memory.json")
    toolset = build_toolset(memory)
    loop = AgentLoop(provider, body.model, toolset, max_steps=body.max_steps)

    try:
        result = await loop.run(body.task)
    except ProviderError as exc:
        raise HTTPException(502, str(exc)) from exc

    return {
        "answer": result.answer,
        "steps": [
            {"kind": s.kind, "tool": s.tool, "detail": s.detail} for s in result.steps
        ],
    }


@router.get("/tools")
def list_tools(user: User = Depends(current_user)):
    settings = get_settings()
    memory = MemoryStore(settings.memory_path / "memory.json")
    toolset = build_toolset(memory)
    return [
        {"name": t.name, "description": t.description} for t in toolset.values()
    ]
