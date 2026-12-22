"""Modèle physique de données (MPD), issu du MCD Merise de docs/donnees/merise.md.

Données de santé (poids, tour de taille, taille, poids visé, antécédents) chiffrées en AES-256-GCM (EncryptedFloat).
Les journaux techniques (prédictions, chatbot) ne contiennent ni contenu de conversation ni lien
direct vers une personne identifiable au-delà de l'identifiant interne.
"""
import unicodedata
from datetime import UTC, date, datetime

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, Float, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.security import EncryptedFloat, EncryptedText


def search_key(text: str) -> str:
    """Minuscules sans accents : « Pâtes complètes » -> « pates completes »."""
    normalized = unicodedata.normalize("NFKD", text.lower().replace("œ", "oe").replace("æ", "ae"))
    return "".join(c for c in normalized if not unicodedata.combining(c))[:300]


def _now() -> datetime:
    return datetime.now(UTC)


class User(Base):
    __tablename__ = "utilisateur"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(10), default="user")
    health_consent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    profile: Mapped["Profile | None"] = relationship(back_populates="user", cascade="all, delete-orphan", passive_deletes=True)
    measurements: Mapped[list["Measurement"]] = relationship(cascade="all, delete-orphan", passive_deletes=True)
    meals: Mapped[list["MealEntry"]] = relationship(cascade="all, delete-orphan", passive_deletes=True)
    refresh_tokens: Mapped[list["RefreshToken"]] = relationship(cascade="all, delete-orphan", passive_deletes=True)
    __table_args__ = (CheckConstraint("role in ('user', 'admin')", name="ck_utilisateur_role"),)


class Profile(Base):
    __tablename__ = "profil"
    user_id: Mapped[int] = mapped_column(ForeignKey("utilisateur.id", ondelete="CASCADE"), primary_key=True)
    sex: Mapped[str] = mapped_column(String(1))
    birth_year: Mapped[int] = mapped_column(Integer)
    height_cm: Mapped[float] = mapped_column(EncryptedFloat)
    activity: Mapped[str] = mapped_column(String(12))
    goal: Mapped[str] = mapped_column(String(10))
    target_weight_kg: Mapped[float | None] = mapped_column(EncryptedFloat, nullable=True)
    # Antécédents déclarés (codes de app.science.CONDITIONS séparés par des virgules), chiffrés : donnée de santé.
    conditions_raw: Mapped[str | None] = mapped_column("antecedents", EncryptedText, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    user: Mapped[User] = relationship(back_populates="profile")

    @property
    def conditions(self) -> list[str]:
        return [c for c in (self.conditions_raw or "").split(",") if c]

    @conditions.setter
    def conditions(self, values: list[str]) -> None:
        self.conditions_raw = ",".join(sorted(set(values))) or None
    __table_args__ = (
        CheckConstraint("sex in ('F', 'M')", name="ck_profil_sexe"),
        CheckConstraint("activity in ('sedentaire', 'peu_actif', 'actif', 'tres_actif')", name="ck_profil_activite"),
        CheckConstraint("goal in ('perte', 'maintien', 'prise')", name="ck_profil_objectif"),
    )


class Measurement(Base):
    """Une pesée par jour et par utilisateur (la dernière saisie du jour remplace la précédente)."""
    __tablename__ = "mesure"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("utilisateur.id", ondelete="CASCADE"), index=True)
    day: Mapped[date] = mapped_column(Date)
    weight_kg: Mapped[float] = mapped_column(EncryptedFloat)
    waist_cm: Mapped[float | None] = mapped_column(EncryptedFloat, nullable=True)
    __table_args__ = (UniqueConstraint("user_id", "day", name="uq_mesure_jour"),)


class Food(Base):
    """Référentiel d'aliments : Ciqual (aliments génériques) + Open Food Facts (produits avec code-barres)."""
    __tablename__ = "aliment"
    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(10))
    source_id: Mapped[str] = mapped_column(String(20))
    name: Mapped[str] = mapped_column(String(300))
    name_search: Mapped[str] = mapped_column(String(300), index=True)
    brand: Mapped[str | None] = mapped_column(String(200), nullable=True)
    group: Mapped[str] = mapped_column("groupe", String(120))
    kcal: Mapped[float] = mapped_column(Float)
    protein_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    carbs_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    fat_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    sugars_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    fiber_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    sat_fat_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    salt_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    nutriscore: Mapped[str | None] = mapped_column(String(1), nullable=True)
    __table_args__ = (
        UniqueConstraint("source", "source_id", name="uq_aliment_source"),
        CheckConstraint("source in ('ciqual', 'off')", name="ck_aliment_source"),
        CheckConstraint("kcal >= 0 and kcal <= 900", name="ck_aliment_energie"),
    )


class MealEntry(Base):
    """Ligne du journal alimentaire. Les valeurs sont recopiées au moment de la saisie :
    une correction ultérieure du référentiel ne réécrit pas l'historique de l'utilisateur."""
    __tablename__ = "entree_journal"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("utilisateur.id", ondelete="CASCADE"))
    food_id: Mapped[int | None] = mapped_column(ForeignKey("aliment.id", ondelete="SET NULL"), nullable=True)
    day: Mapped[date] = mapped_column(Date, index=True)  # extraction par date, tous comptes (pipeline/extract_app_db.py)
    label: Mapped[str] = mapped_column(String(300))
    quantity_g: Mapped[float] = mapped_column(Float)
    kcal: Mapped[float] = mapped_column(Float)
    protein_g: Mapped[float] = mapped_column(Float, default=0)
    carbs_g: Mapped[float] = mapped_column(Float, default=0)
    fat_g: Mapped[float] = mapped_column(Float, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    __table_args__ = (Index("ix_journal_user_day", "user_id", "day"),
                      CheckConstraint("quantity_g > 0 and quantity_g <= 3000", name="ck_journal_quantite"))


class RefreshToken(Base):
    """Jetons de renouvellement émis : permet la rotation et la révocation (déconnexion)."""
    __tablename__ = "jeton_renouvellement"
    jti: Mapped[str] = mapped_column(String(32), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("utilisateur.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)


class PredictionLog(Base):
    """Journal anonyme des prédictions du modèle : sert au monitoring de la dérive (C11).
    Aucun identifiant utilisateur, âge et mesures arrondis ; purgé après 90 jours."""
    __tablename__ = "journal_prediction"
    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, index=True)
    model_version: Mapped[str] = mapped_column(String(40))
    sex: Mapped[str] = mapped_column(String(1))
    age: Mapped[int] = mapped_column(Integer)
    weight_kg: Mapped[int] = mapped_column(Integer)
    height_cm: Mapped[int] = mapped_column(Integer)
    waist_cm: Mapped[int] = mapped_column(Integer)
    body_fat_pct: Mapped[float] = mapped_column(Float)
    latency_ms: Mapped[float] = mapped_column(Float)


class ChatEvent(Base):
    """Métadonnées d'un échange avec le chatbot : latence, jetons, outils, repli. Jamais le texte, ni le garde-fou
    déclenché : « trouble_alimentaire » relié à un compte serait une donnée de santé (seul Prometheus le compte)."""
    __tablename__ = "evenement_chat"
    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("utilisateur.id", ondelete="SET NULL"), nullable=True)
    provider: Mapped[str] = mapped_column(String(20))
    latency_ms: Mapped[float] = mapped_column(Float)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0)
    tools: Mapped[str] = mapped_column(String(200), default="")
    fallback: Mapped[bool] = mapped_column(Boolean, default=False)
