"""Inscription, connexion, renouvellement et révocation des jetons (C9, C10, C17)."""
from datetime import UTC, datetime

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_session
from app.deps import limiter
from app.models import RefreshToken, User
from app.monitoring import LOGIN_FAILURES
from app.schemas import LoginIn, RefreshIn, RegisterIn, TokenOut
from app.security import create_access_token, create_refresh_token, decode_token, hash_password, verify_password

router = APIRouter(prefix="/api/v1/auth", tags=["Authentification"])
INVALID = HTTPException(status.HTTP_401_UNAUTHORIZED, "identifiants invalides", {"WWW-Authenticate": "Bearer"})
# Hachage factice : on vérifie un mot de passe même pour un e-mail inconnu, pour un temps de réponse identique.
_DUMMY_HASH = hash_password("compte-inexistant")


def _issue_tokens(session: Session, user: User) -> TokenOut:
    refresh, jti, expires = create_refresh_token(user.id)
    session.add(RefreshToken(jti=jti, user_id=user.id, expires_at=expires))
    user.last_seen_at = datetime.now(UTC)
    session.commit()
    return TokenOut(access_token=create_access_token(user.id, user.role), refresh_token=refresh,
                    expires_in=get_settings().access_token_minutes * 60)


@router.post("/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED,
             summary="Créer un compte (consentement santé obligatoire)")
@limiter.limit("5/minute")
def register(request: Request, body: RegisterIn, session: Session = Depends(get_session)):
    if session.scalar(select(User.id).where(User.email == body.email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "un compte existe déjà avec cette adresse")
    user = User(email=body.email, password_hash=hash_password(body.password), role="user",
                health_consent_at=datetime.now(UTC))
    session.add(user)
    session.flush()
    return _issue_tokens(session, user)


@router.post("/login", response_model=TokenOut, summary="Se connecter")
@limiter.limit("5/minute")
def login(request: Request, body: LoginIn, session: Session = Depends(get_session)):
    user = session.scalar(select(User).where(User.email == body.email.lower()))
    if not verify_password(body.password, user.password_hash if user else _DUMMY_HASH) or user is None:
        LOGIN_FAILURES.inc()
        raise INVALID
    return _issue_tokens(session, user)


@router.post("/refresh", response_model=TokenOut, summary="Renouveler le jeton d'accès (rotation)")
@limiter.limit("30/minute")
def refresh(request: Request, body: RefreshIn, session: Session = Depends(get_session)):
    try:
        payload = decode_token(body.refresh_token, "refresh")
    except jwt.PyJWTError as exc:
        raise INVALID from exc
    stored = session.get(RefreshToken, payload["jti"])
    if stored is None:
        raise INVALID
    if stored.revoked:
        # Réutilisation d'un jeton déjà échangé : signe de vol, on révoque toute la famille de jetons.
        session.execute(update(RefreshToken).where(RefreshToken.user_id == stored.user_id).values(revoked=True))
        session.commit()
        raise INVALID
    stored.revoked = True
    user = session.get(User, stored.user_id)
    return _issue_tokens(session, user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, summary="Se déconnecter (révoque le jeton)")
def logout(body: RefreshIn, session: Session = Depends(get_session)):
    try:
        payload = decode_token(body.refresh_token, "refresh")
    except jwt.PyJWTError:
        return None
    stored = session.get(RefreshToken, payload["jti"])
    if stored:
        stored.revoked = True
        session.commit()
    return None
