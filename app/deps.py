"""Dépendances FastAPI : authentification (JWT, clé d'API), autorisation par rôle, limitation de débit."""
import jwt
from fastapi import Depends, HTTPException, Request, Security, status
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.orm import Session

from app.bodyfat import BodyFatModel
from app.config import get_settings
from app.db import get_session
from app.models import User
from app.security import constant_time_in, decode_token

limiter = Limiter(key_func=get_remote_address)
bearer = HTTPBearer(auto_error=False, description="Jeton d'accès obtenu par /api/v1/auth/login")
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False, description="Clé partenaire de l'API de données")

UNAUTHORIZED = HTTPException(status.HTTP_401_UNAUTHORIZED, "authentification requise ou jeton invalide",
                             headers={"WWW-Authenticate": "Bearer"})


def _user_from_token(credentials: HTTPAuthorizationCredentials | None, session: Session) -> User:
    if credentials is None:
        raise UNAUTHORIZED
    try:
        payload = decode_token(credentials.credentials, "access")
    except jwt.PyJWTError as exc:
        raise UNAUTHORIZED from exc
    user = session.get(User, int(payload["sub"]))
    if user is None:
        raise UNAUTHORIZED
    return user


def get_current_user(credentials: HTTPAuthorizationCredentials | None = Security(bearer),
                     session: Session = Depends(get_session)) -> User:
    return _user_from_token(credentials, session)


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "réservé aux administrateurs")
    return user


def require_data_access(api_key: str | None = Security(api_key_header),
                        credentials: HTTPAuthorizationCredentials | None = Security(bearer),
                        session: Session = Depends(get_session)) -> str:
    """API de données (C5) : clé partenaire OU jeton d'un administrateur."""
    if api_key:
        if constant_time_in(api_key, get_settings().data_api_key_set):
            return "partenaire"
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "clé d'API invalide", {"WWW-Authenticate": "APIKey"})
    user = _user_from_token(credentials, session)
    if user.role != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "clé partenaire ou rôle administrateur requis")
    return "admin"


def get_model(request: Request) -> BodyFatModel:
    return request.app.state.bodyfat
