"""API REST de mise à disposition des jeux de données (C5).

Accès réservé : clé partenaire (en-tête X-API-Key) ou jeton d'un administrateur.
Toutes les listes sont paginées (100 éléments au plus par page, OWASP API4).
"""
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select

from app.deps import DbSession, limiter, require_data_access
from app.models import Food
from app.schemas import FoodOut, GuidelineOut, Page

router = APIRouter(prefix="/api/v1/data", tags=["API de données"], dependencies=[Depends(require_data_access)])
PageNumber = Annotated[int, Query(ge=1)]
PageSize = Annotated[int, Query(ge=1, le=100)]


@router.get("/foods", response_model=Page[FoodOut], summary="Référentiel d'aliments nettoyé (Ciqual + Open Food Facts)")
@limiter.limit("60/minute")
def list_foods(request: Request, session: DbSession, source: Literal["ciqual", "off"] | None = None,
               group: Annotated[str | None, Query(max_length=120)] = None,
               nutriscore: Literal["A", "B", "C", "D", "E"] | None = None,
               page: PageNumber = 1, page_size: PageSize = 50):
    query = select(Food)
    if source:
        query = query.where(Food.source == source)
    if group:
        query = query.where(Food.group == group)
    if nutriscore:
        query = query.where(Food.nutriscore == nutriscore)
    total = session.scalar(select(func.count()).select_from(query.subquery()))
    items = session.scalars(query.order_by(Food.id).offset((page - 1) * page_size).limit(page_size)).all()
    return Page[FoodOut](items=items, total=total, page=page, page_size=page_size)


@router.get("/foods/{food_id}", response_model=FoodOut, summary="Un aliment du référentiel")
@limiter.limit("60/minute")
def get_food(request: Request, food_id: int, session: DbSession):
    food = session.get(Food, food_id)
    if food is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "aliment inconnu")
    return food


@router.get("/guidelines", response_model=Page[GuidelineOut], summary="Recommandations officielles (Santé publique France)")
@limiter.limit("60/minute")
def list_guidelines(request: Request, page: PageNumber = 1, page_size: PageSize = 20):
    passages = request.app.state.guidelines
    start = (page - 1) * page_size
    return Page[GuidelineOut](items=passages[start:start + page_size], total=len(passages), page=page, page_size=page_size)


@router.get("/bodyfat", summary="Jeu d'entraînement NHANES nettoyé (domaine public)")
@limiter.limit("60/minute")
def list_bodyfat(request: Request, cycle: Literal["2011-2012", "2013-2014", "2015-2016", "2017-2018"] | None = None,
                 page: PageNumber = 1, page_size: PageSize = 100):
    frame = request.app.state.bodyfat_dataset
    if cycle:
        frame = frame[frame["cycle"] == cycle]
    start = (page - 1) * page_size
    return {"items": frame.iloc[start:start + page_size].to_dict(orient="records"), "total": len(frame),
            "page": page, "page_size": page_size}
