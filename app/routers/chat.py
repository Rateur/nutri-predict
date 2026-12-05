"""Chatbot du coach (C10 : intégration du service d'IA dans l'application)."""
from typing import Literal

from fastapi import APIRouter, Depends, Request
from pydantic import Field
from sqlalchemy.orm import Session

from app.bodyfat import BodyFatModel
from app.chatbot import ChatContext, answer
from app.db import get_session
from app.deps import get_current_user, get_model, limiter
from app.models import User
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
def chat(request: Request, body: ChatIn, user: User = Depends(get_current_user),
         model: BodyFatModel = Depends(get_model), session: Session = Depends(get_session)):
    context = ChatContext(session, user, model, request.app.state.knowledge, request.app.state.drift)
    return answer(body.message, [turn.model_dump() for turn in body.history], context)
