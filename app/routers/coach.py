"""Exposition du modèle et du coach (C9) : masse grasse, bilan personnalisé, simulateur, fiche du modèle."""
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app import science
from app.bodyfat import BodyFatModel
from app.coach_service import build_summary, predict_bodyfat
from app.db import get_session
from app.deps import get_current_user, get_model, limiter
from app.models import User
from app.schemas import BodyFatIn, BodyFatOut, ForecastIn

router = APIRouter(prefix="/api/v1/coach", tags=["Coach IA"])


@router.post("/bodyfat", response_model=BodyFatOut, summary="Estimer le % de masse grasse (modèle NHANES)")
@limiter.limit("30/minute")
def bodyfat(request: Request, body: BodyFatIn, user: User = Depends(get_current_user),
            model: BodyFatModel = Depends(get_model), session: Session = Depends(get_session)):
    return predict_bodyfat(session, model, request.app.state.drift, **body.model_dump())


@router.get("/summary", summary="Bilan personnalisé : dépense réelle, objectif, prévision")
def summary(request: Request, user: User = Depends(get_current_user), model: BodyFatModel = Depends(get_model),
            session: Session = Depends(get_session)):
    try:
        return build_summary(session, user, model, request.app.state.drift)
    except LookupError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc


@router.post("/forecast", summary="Simuler l'évolution du poids : modèle de Hall et règle des 7 700 kcal")
def forecast(body: ForecastIn, user: User = Depends(get_current_user)):
    return science.forecast_weight(body.weight_kg, body.energy_gap_kcal, body.days)


@router.get("/model-card", summary="Fiche du modèle : performances, limites, équité (transparence IA)")
def model_card(model: BodyFatModel = Depends(get_model)):
    card = model.card
    return {key: card[key] for key in ("version", "modele", "cible", "donnees", "test", "gain_vs_rfm",
                                       "interval_90", "couverture_test", "equite", "limites", "entraine_le")}
