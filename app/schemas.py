"""Schémas Pydantic : validation stricte des entrées (champs inconnus refusés) et réponses explicites.

OWASP API3 (exposition excessive / affectation de masse) : `extra="forbid"` en entrée, modèles de
réponse dédiés qui ne contiennent jamais le hachage du mot de passe ni un identifiant d'un autre compte.
"""
import math
import re
from datetime import date, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator, model_validator

from app.science import BMI_UNDERWEIGHT

Sex = Literal["F", "M"]
Activity = Literal["sedentaire", "peu_actif", "actif", "tres_actif"]
Goal = Literal["perte", "maintien", "prise"]
Condition = Literal["tca", "grossesse_allaitement", "diabete", "renale", "cardiaque", "hypertension", "thyroide",
                    "medicament_poids"]
EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,189}\.[a-zA-Z]{2,}$")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def _check_day(value: date) -> date:
    if value > date.today():
        raise ValueError("la date ne peut pas être dans le futur")
    if value < date.today() - timedelta(days=730):
        raise ValueError("la date est trop ancienne (plus de 2 ans)")
    return value


# ----------------------------------------------------------------------------- Authentification

class RegisterIn(Strict):
    email: str = Field(max_length=254)
    password: str = Field(min_length=10, max_length=128)
    health_consent: bool = Field(description="Consentement explicite au traitement des données de santé (art. 9 RGPD)")

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        if not EMAIL.match(value):
            raise ValueError("adresse e-mail invalide")
        return value.lower()

    @field_validator("health_consent")
    @classmethod
    def _consent(cls, value: bool) -> bool:
        if not value:
            raise ValueError("le consentement aux données de santé est obligatoire pour utiliser le coach")
        return value


class LoginIn(Strict):
    email: str = Field(max_length=254)
    password: str = Field(max_length=128)


class RefreshIn(Strict):
    refresh_token: str = Field(max_length=1000)


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"  # noqa: S105 (type de jeton OAuth2, pas un secret)
    expires_in: int = Field(description="Durée de validité du jeton d'accès, en secondes")


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    email: str
    role: str


# ----------------------------------------------------------------------------- Profil et journaux

class ProfileFields(Strict):
    sex: Sex
    birth_year: int = Field(ge=1925, le=date.today().year - 18)
    height_cm: float = Field(ge=120, le=230)
    activity: Activity
    goal: Goal
    target_weight_kg: float | None = Field(default=None, ge=30, le=300)
    conditions: list[Condition] = Field(default_factory=list, max_length=8,
                                        description="Antécédents et situations déclarés (facultatif, donnée de santé chiffrée)")


class ProfileIn(ProfileFields):
    """Contrôle à la saisie seulement : un profil déjà enregistré doit rester lisible (ProfileOut)."""
    @field_validator("target_weight_kg")
    @classmethod
    def _no_underweight_target(cls, value: float | None, info: ValidationInfo) -> float | None:
        height, goal = info.data.get("height_cm"), info.data.get("goal")
        if value and height and goal == "perte":
            lowest = math.ceil(BMI_UNDERWEIGHT * (height / 100) ** 2 * 10) / 10
            if value < lowest:
                raise ValueError("ce poids donnerait un IMC inférieur à 18,5 : pour votre taille, visez "
                                 f"{str(lowest).replace('.', ',')} kg ou plus")
        return value


class ProfileOut(ProfileFields):
    model_config = ConfigDict(from_attributes=True)


class MeasurementIn(Strict):
    day: date
    weight_kg: float = Field(ge=30, le=300)
    waist_cm: float | None = Field(default=None, ge=40, le=200)
    _day = field_validator("day")(_check_day)


class MeasurementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    day: date
    weight_kg: float
    waist_cm: float | None


class MealIn(Strict):
    """Soit un aliment du référentiel (`food_id`), soit une saisie libre (`label` + valeurs pour 100 g)."""
    day: date
    quantity_g: float = Field(gt=0, le=3000)
    food_id: int | None = None
    label: str | None = Field(default=None, max_length=300)
    kcal_100g: float | None = Field(default=None, ge=0, le=900)
    protein_100g: float | None = Field(default=None, ge=0, le=100)
    carbs_100g: float | None = Field(default=None, ge=0, le=100)
    fat_100g: float | None = Field(default=None, ge=0, le=100)
    _day = field_validator("day")(_check_day)

    @model_validator(mode="after")
    def _food_or_free_entry(self):
        if self.food_id is None and (not self.label or self.kcal_100g is None):
            raise ValueError("indiquer un aliment du référentiel, ou un libellé et ses calories pour 100 g")
        return self


class MealOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    day: date
    label: str
    quantity_g: float
    kcal: float
    protein_g: float
    carbs_g: float
    fat_g: float
    food_id: int | None


# ----------------------------------------------------------------------------- Modèle et coach

class BodyFatIn(Strict):
    sex: Sex
    age: int = Field(ge=18, le=90)
    weight_kg: float = Field(ge=35, le=250)
    height_cm: float = Field(ge=130, le=210)
    waist_cm: float = Field(ge=50, le=180)


class BodyFatOut(BaseModel):
    body_fat_pct: float = Field(description="Estimation du % de masse grasse")
    low: float = Field(description="Borne basse de l'intervalle à 90 %")
    high: float = Field(description="Borne haute de l'intervalle à 90 %")
    rfm_pct: float = Field(description="Formule de référence RFM, pour comparaison")
    model_version: str
    warnings: list[str] = []


class ForecastIn(Strict):
    weight_kg: float = Field(ge=35, le=250)
    energy_gap_kcal: float = Field(ge=-1500, le=1500, description="Apport − dépense, en kcal/jour")
    days: int = Field(default=180, ge=7, le=730)


# ----------------------------------------------------------------------------- Aliments et données

class FoodOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    source: str
    source_id: str
    name: str
    brand: str | None
    group: str
    kcal: float
    protein_g: float | None
    carbs_g: float | None
    fat_g: float | None
    sugars_g: float | None
    fiber_g: float | None
    sat_fat_g: float | None
    salt_g: float | None
    nutriscore: str | None


class Page[T](BaseModel):
    items: list[T]
    total: int
    page: int
    page_size: int


class GuidelineOut(BaseModel):
    id: str
    section: str
    page: int
    text: str
    source: str
    url: str
