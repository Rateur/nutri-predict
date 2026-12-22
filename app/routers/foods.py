"""Recherche d'aliments pour le journal, et code-barres via Open Food Facts avec mise en cache en base."""
import re
from typing import Annotated

import httpx
from fastapi import APIRouter, HTTPException, Path, Query, status
from sqlalchemy import and_, case, func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.deps import CurrentUser, DbSession
from app.models import Food, search_key
from app.monitoring import EXTERNAL_ERRORS
from app.off_client import fetch_product
from app.schemas import FoodOut

router = APIRouter(prefix="/api/v1/foods", tags=["Aliments"])


def search_foods(session: Session, q: str, limit: int) -> list[Food]:
    # Chaque mot doit apparaître, quelle que soit la ponctuation : « riz blanc cuit » trouve « riz blanc, cuit ».
    # Quantités et mots courts ignorés (« 150 g de riz » cherche « riz »).
    words = re.findall(r"\w+", search_key(q))
    words = [w for w in words if len(w) > 2 and not w.isdigit()] or words
    if not words:
        return []
    key = " ".join(words)
    # D'abord l'aliment de base (« banane, crue » avant « banane plantain »), puis les noms qui commencent par la
    # recherche, puis par son premier mot, puis les autres ; Ciqual (aliments génériques) avant les produits de marque.
    plain = func.replace(Food.name_search, ",", "")   # « riz blanc cuit » vise « riz blanc, cuit », pas « riz blanc étuvé, cuit »
    rank = case((Food.name_search.like(f"{key},%"), 0), (plain.like(f"{key}%"), 1),
                (Food.name_search.like(f"{words[0]}%"), 2), else_=3)
    return session.scalars(select(Food).where(and_(*(Food.name_search.like(f"%{w}%") for w in words)))
                           .order_by(rank, case((Food.source == "ciqual", 0), else_=1), Food.name).limit(limit)).all()


@router.get("/search", response_model=list[FoodOut], summary="Rechercher un aliment")
def search(user: CurrentUser, session: DbSession, q: Annotated[str, Query(min_length=2, max_length=80)],
           limit: Annotated[int, Query(ge=1, le=50)] = 15):
    return search_foods(session, q, limit)


@router.get("/barcode/{code}", response_model=FoodOut, summary="Trouver un produit par code-barres")
def by_barcode(user: CurrentUser, session: DbSession, code: Annotated[str, Path(pattern=r"^\d{8,14}$")]):
    food = session.scalar(select(Food).where(Food.source == "off", Food.source_id == code))
    if food:
        return food
    try:
        with httpx.Client(headers={"User-Agent": get_settings().off_user_agent}, timeout=8) as client:
            product = fetch_product(code, client)
    except httpx.HTTPError as exc:
        EXTERNAL_ERRORS.labels("open_food_facts").inc()
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Open Food Facts indisponible, réessayez plus tard") from exc
    if not product or not product["name"] or product["kcal"] is None or not 0 <= product["kcal"] <= 900:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "produit inconnu ou sans valeurs nutritionnelles")
    nutriscore = (product["nutriscore_grade"] or "").upper()
    food = Food(source="off", source_id=code, name=product["name"][:300], brand=(product["brands"] or None),
                name_search=search_key(f"{product['name']} {product['brands'] or ''}"), group="non classé",
                nutriscore=nutriscore if nutriscore in {"A", "B", "C", "D", "E"} else None,
                **{k: product[k] for k in ("kcal", "protein_g", "carbs_g", "fat_g", "sugars_g", "fiber_g",
                                           "sat_fat_g", "salt_g")})
    session.add(food)
    session.commit()
    return food


@router.get("/{food_id}", response_model=FoodOut, summary="Détail d'un aliment")
def get_food(food_id: int, user: CurrentUser, session: DbSession):
    food = session.get(Food, food_id)
    if food is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "aliment inconnu")
    return food
