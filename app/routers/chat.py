"""Chatbot du coach (C10 : intégration du service d'IA dans l'application)."""
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import Field

from app.chatbot import ChatContext, answer
from app.deps import CurrentUser, DbSession, Model, limiter
from app.schemas import Strict

router = APIRouter(prefix="/api/v1/chat", tags=["Coach IA"])


class ChatTurn(Strict):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=2000)


class ChatIn(Strict):
    message: str = Field(min_length=1, max_length=1000)
    history: list[ChatTurn] = Field(default_factory=list, max_length=10)


@router.post("", summary="Poser une question au coach (LLM outillé, garde-fous, sources citées)")
@limiter.limit("20/minute")
def chat(request: Request, body: ChatIn, user: CurrentUser, model: Model, session: DbSession):
    context = ChatContext(session, user, model, request.app.state.knowledge, request.app.state.drift)
    return answer(body.message, [turn.model_dump() for turn in body.history], context)
