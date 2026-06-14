"""Long-term memory endpoints: remember, recall, list, forget, export/import."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from nostos.config import get_settings
from nostos.core.database import User
from nostos.routes.deps import current_user
from nostos.services.memory import MemoryStore

router = APIRouter(prefix="/api/memory", tags=["memory"])


def _store() -> MemoryStore:
    settings = get_settings()
    return MemoryStore(settings.memory_path / "memory.json")


class RememberIn(BaseModel):
    text: str
    tags: list[str] = []


class ImportIn(BaseModel):
    items: list[dict]


@router.get("")
def list_memory(user: User = Depends(current_user)):
    return [vars(m) for m in _store().all()]


@router.post("")
def remember(body: RememberIn, user: User = Depends(current_user)):
    item = _store().remember(body.text, body.tags)
    return vars(item)


@router.get("/recall")
def recall(q: str, top_k: int = 5, user: User = Depends(current_user)):
    return [vars(m) for m in _store().recall(q, top_k=top_k)]


@router.delete("/{item_id}")
def forget(item_id: str, user: User = Depends(current_user)):
    return {"ok": _store().forget(item_id)}


@router.get("/export")
def export(user: User = Depends(current_user)):
    return {"items": _store().export()}


@router.post("/import")
def import_items(body: ImportIn, user: User = Depends(current_user)):
    return {"added": _store().import_items(body.items)}
