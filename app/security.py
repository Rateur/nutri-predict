"""Sécurité : chiffrement des données de santé, hachage des mots de passe, jetons JWT."""
import base64
import hashlib
import hmac
import os
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import String
from sqlalchemy.types import TypeDecorator

from app.config import get_settings

# --------------------------------------------------------------------------- Chiffrement AES-256-GCM


def _cipher() -> AESGCM:
    key = base64.urlsafe_b64decode(get_settings().encryption_key)
    if len(key) != 32:
        raise ValueError("ENCRYPTION_KEY doit faire 32 octets encodés en base64 URL-safe")
    return AESGCM(key)


def encrypt(value: str) -> str:
    nonce = os.urandom(12)
    return base64.urlsafe_b64encode(nonce + _cipher().encrypt(nonce, value.encode(), None)).decode()


def decrypt(token: str) -> str:
    blob = base64.urlsafe_b64decode(token)
    return _cipher().decrypt(blob[:12], blob[12:], None).decode()


class EncryptedFloat(TypeDecorator):
    """Colonne chiffrée de façon transparente : nombre en Python, texte AES-GCM en base."""
    impl = String(80)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return None if value is None else encrypt(repr(float(value)))

    def process_result_value(self, value, dialect):
        return None if value is None else float(decrypt(value))


class EncryptedText(TypeDecorator):
    """Texte court chiffré (antécédents médicaux) : lisible dans l'application, illisible en base."""
    impl = String(400)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return None if value is None else encrypt(value)

    def process_result_value(self, value, dialect):
        return None if value is None else decrypt(value)


# --------------------------------------------------------------------------- Mots de passe (scrypt)

# Un des réglages minimaux de l'OWASP (Password Storage Cheat Sheet). Gardés avec le hachage : on pourra les augmenter.
_SCRYPT = (2 ** 14, 8, 5)


def _scrypt(password: str, salt: bytes, n: int, r: int, p: int) -> str:
    return hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p, dklen=32).hex()


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    return "$".join(["scrypt", *map(str, _SCRYPT), salt.hex(), _scrypt(password, salt, *_SCRYPT)])


def verify_password(password: str, stored: str) -> bool:
    try:
        _, *cost, salt, digest = stored.split("$")
        n, r, p = map(int, cost or (2 ** 14, 8, 1))  # sans paramètres : compte créé avant la 2.3.3
        candidate = _scrypt(password, bytes.fromhex(salt), n, r, p)
    except ValueError:
        return False
    return hmac.compare_digest(candidate, digest)


# --------------------------------------------------------------------------- Jetons JWT

ALGORITHM = "HS256"


def create_access_token(user_id: int, role: str) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {"sub": str(user_id), "role": role, "type": "access", "iat": now,
               "exp": now + timedelta(minutes=settings.access_token_minutes)}
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)


def create_refresh_token(user_id: int) -> tuple[str, str, datetime]:
    """Retourne (jeton, identifiant unique jti, expiration). Le jti est stocké en base pour la révocation."""
    settings = get_settings()
    jti, expires = uuid.uuid4().hex, datetime.now(UTC) + timedelta(days=settings.refresh_token_days)
    payload = {"sub": str(user_id), "type": "refresh", "jti": jti, "exp": expires}
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM), jti, expires


def decode_token(token: str, expected_type: str) -> dict:
    payload = jwt.decode(token, get_settings().jwt_secret, algorithms=[ALGORITHM])
    if payload.get("type") != expected_type:
        raise jwt.InvalidTokenError("type de jeton inattendu")
    return payload


def constant_time_in(value: str, allowed: set[str]) -> bool:
    # En octets : compare_digest n'accepte que des chaînes ASCII, une clé accentuée donnait une erreur 500.
    return any(secrets.compare_digest(value.encode(), candidate.encode()) for candidate in allowed)
