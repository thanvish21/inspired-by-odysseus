"""Chat sessions + streaming completions across any provider."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from nostos.core.database import ChatSession, Message, Role, User, get_db
from nostos.providers import ChatMessage, ProviderError, get_provider, list_providers
from nostos.routes.deps import current_user

router = APIRouter(prefix="/api/chat", tags=["chat"])


class NewSessionIn(BaseModel):
    title: str = "New voyage"
    model: str = ""


class SendIn(BaseModel):
    provider: str = "openai"
    model: str
    content: str
    stream: bool = True


@router.get("/providers")
def providers():
    return {
        "all": list_providers(),
        "available": list_providers(only_available=True),
    }


@router.get("/providers/{name}/models")
async def provider_models(name: str):
    try:
        provider = get_provider(name)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    return {"models": await provider.list_models()}


@router.get("/sessions")
def list_sessions(db: Session = Depends(get_db), user: User = Depends(current_user)):
    rows = db.scalars(
        select(ChatSession)
        .where(ChatSession.user_id == user.id)
        .order_by(ChatSession.updated_at.desc())
    ).all()
    return [
        {"id": s.id, "title": s.title, "model": s.model, "updated_at": s.updated_at}
        for s in rows
    ]


@router.post("/sessions")
def create_session(
    body: NewSessionIn, db: Session = Depends(get_db), user: User = Depends(current_user)
):
    session = ChatSession(user_id=user.id, title=body.title, model=body.model)
    db.add(session)
    db.commit()
    return {"id": session.id, "title": session.title}


@router.get("/sessions/{session_id}")
def get_session(
    session_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)
):
    session = _owned_session(db, session_id, user)
    return {
        "id": session.id,
        "title": session.title,
        "messages": [
            {"role": m.role.value, "content": m.content, "model": m.model}
            for m in session.messages
        ],
    }


@router.post("/sessions/{session_id}/send")
async def send(
    session_id: int,
    body: SendIn,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    session = _owned_session(db, session_id, user)
    try:
        provider = get_provider(body.provider)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc

    db.add(Message(session_id=session.id, role=Role.user, content=body.content))
    db.commit()

    history = [
        ChatMessage(role=m.role.value, content=m.content) for m in session.messages
    ]

    if not body.stream:
        try:
            reply = await provider.complete(history, body.model)
        except ProviderError as exc:
            raise HTTPException(502, str(exc)) from exc
        db.add(
            Message(
                session_id=session.id, role=Role.assistant, content=reply, model=body.model
            )
        )
        db.commit()
        return {"content": reply}

    async def token_stream():
        collected: list[str] = []
        try:
            async for token in provider.stream(history, body.model):
                collected.append(token)
                yield token
        except ProviderError as exc:
            yield f"\n[error: {exc}]"
        finally:
            full = "".join(collected)
            if full:
                db.add(
                    Message(
                        session_id=session.id,
                        role=Role.assistant,
                        content=full,
                        model=body.model,
                    )
                )
                db.commit()

    return StreamingResponse(token_stream(), media_type="text/plain")


@router.delete("/sessions/{session_id}")
def delete_session(
    session_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)
):
    session = _owned_session(db, session_id, user)
    db.delete(session)
    db.commit()
    return {"ok": True}


def _owned_session(db: Session, session_id: int, user: User) -> ChatSession:
    session = db.get(ChatSession, session_id)
    if session is None or session.user_id != user.id:
        raise HTTPException(404, "session not found")
    return session
