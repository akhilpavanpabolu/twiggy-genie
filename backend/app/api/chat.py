"""Chat, conversation history, and SSE streaming endpoints."""

import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from sse_starlette.sse import EventSourceResponse

from app.agent.genie import run_genie_turn
from app.auth.security import get_current_user
from app.database.session import get_db
from app.models.conversation import Conversation, Message
from app.models.user import User
from app.schemas.commerce import ChatRequest, ConversationOut, MessageOut

router = APIRouter(prefix="/api", tags=["chat"])


@router.get("/conversations", response_model=list[ConversationOut])
def list_conversations(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    convs = db.scalars(
        select(Conversation)
        .where(Conversation.user_id == user.id)
        .order_by(Conversation.updated_at.desc())
    ).all()
    return [
        ConversationOut(
            id=c.id, title=c.title, created_at=c.created_at, updated_at=c.updated_at
        )
        for c in convs
    ]


@router.post("/conversations", response_model=ConversationOut, status_code=201)
def create_conversation(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = Conversation(user_id=user.id, title="New Order Chat")
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return ConversationOut(
        id=conv.id, title=conv.title, created_at=conv.created_at, updated_at=conv.updated_at
    )


@router.get("/conversations/{conversation_id}/messages", response_model=list[MessageOut])
def get_messages(
    conversation_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = db.get(Conversation, conversation_id)
    if not conv or conv.user_id != user.id:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    msgs = db.scalars(
        select(Message)
        .where(Message.conversation_id == conv.id)
        .order_by(Message.created_at.asc())
    ).all()
    return [
        MessageOut(
            id=m.id,
            conversation_id=m.conversation_id,
            role=m.role,
            content=m.content,
            tool_trace=m.tool_trace,
            created_at=m.created_at,
        )
        for m in msgs
    ]


@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = db.get(Conversation, conversation_id)
    if not conv or conv.user_id != user.id:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    db.delete(conv)
    db.commit()
    return {"deleted": True}


def _get_or_create_conversation(
    db: Session, user: User, conversation_id: Optional[str]
) -> Conversation:
    if conversation_id:
        conv = db.get(Conversation, conversation_id)
        if not conv or conv.user_id != user.id:
            raise HTTPException(status_code=404, detail="Conversation not found.")
        return conv
    conv = Conversation(user_id=user.id, title="New Order Chat")
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv


@router.post("/chat/stream")
async def chat_stream(
    payload: ChatRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = _get_or_create_conversation(db, user, payload.conversation_id)

    async def event_generator():
        yield {
            "event": "conversation",
            "data": json.dumps({"conversation_id": conv.id, "title": conv.title}),
        }
        async for ev in run_genie_turn(db, user, conv, payload.message):
            yield {"event": ev["event"], "data": json.dumps(ev["data"])}

    return EventSourceResponse(event_generator())


@router.post("/chat")
async def chat_sync(
    payload: ChatRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Non-streaming JSON endpoint for automated evaluations and API clients."""
    conv = _get_or_create_conversation(db, user, payload.conversation_id)
    reply = ""
    tool_trace = []
    preview = None
    order_placed = None
    engine = "fallback"
    async for ev in run_genie_turn(db, user, conv, payload.message):
        if ev["event"] == "done":
            reply = ev["data"]["reply"]
            tool_trace = ev["data"]["tool_trace"]
            engine = ev["data"].get("engine", "fallback")
        elif ev["event"] == "preview":
            preview = ev["data"]
        elif ev["event"] == "order_placed":
            order_placed = ev["data"]

    return {
        "conversation_id": conv.id,
        "reply": reply,
        "tool_trace": tool_trace,
        "preview": preview,
        "order_placed": order_placed,
        "engine": engine,
    }
