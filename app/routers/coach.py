"""Exposition du modèle et du coach (C9) : masse grasse, bilan personnalisé, simulateur, fiche du modèle."""
from fastapi import APIRouter, HTTPException, Request, status

from app import science
from app.coach_service import build_summary, predict_bodyfat
from app.deps import CurrentUser, DbSession, Model, limiter
from app.schemas import BodyFatIn, BodyFatOut, ForecastIn

router = APIRouter(prefix="/api/v1/coach", tags=["Coach IA"])


@router.post("/bodyfat", response_model=BodyFatOut, summary="Estimer le % de masse grasse (modèle NHANES)")
@limiter.limit("30/minute")
def bodyfat(request: Request, body: BodyFatIn, user: CurrentUser, model: Model, session: DbSession):
    return predict_bodyfat(session, model, request.app.state.drift, **body.model_dump())


@router.get("/summary", summary="Bilan personnalisé : dépense réelle, objectif, prévision")
def summary(request: Request, user: CurrentUser, model: Model, session: DbSession):
    try:
        return build_summary(session, user, model, request.app.state.drift)
    except LookupError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc


@router.post("/forecast", summary="Simuler l'évolution du poids : modèle de Hall et règle des 7 700 kcal")
def forecast(body: ForecastIn, user: CurrentUser):
    return science.forecast_weight(body.weight_kg, body.energy_gap_kcal, body.days)


@router.get("/model-card", summary="Fiche du modèle : performances, limites, équité (transparence IA)")
def model_card(model: Model):
    card = model.card
    return {key: card[key] for key in ("version", "modele", "cible", "donnees", "test", "gain_vs_rfm",
                                       "interval_90", "couverture_test", "equite", "limites", "entraine_le")}
