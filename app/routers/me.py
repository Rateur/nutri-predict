"""Données de l'utilisateur connecté : profil, pesées, journal alimentaire, droits RGPD.

OWASP API1 (BOLA) : aucune route ne prend d'identifiant d'utilisateur, tout est lié au jeton.
Une entrée du journal d'un autre compte renvoie 404, comme une entrée inexistante.
"""
from datetime import UTC, date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_session
from app.deps import get_current_user
from app.models import Food, MealEntry, Measurement, Profile, User
from app.schemas import MealIn, MealOut, MeasurementIn, MeasurementOut, ProfileIn, ProfileOut, UserOut

router = APIRouter(prefix="/api/v1/me", tags=["Mon compte"])


@router.get("", response_model=UserOut, summary="Mon compte")
def me(user: User = Depends(get_current_user)):
    return user


@router.get("/profile", response_model=ProfileOut, summary="Mon profil")
def get_profile(user: User = Depends(get_current_user)):
    if user.profile is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "profil non renseigné")
    return user.profile


@router.put("/profile", response_model=ProfileOut, summary="Créer ou modifier mon profil")
def put_profile(body: ProfileIn, user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    if user.profile is None:
        user.profile = Profile(**body.model_dump())
    else:
        for field, value in body.model_dump().items():
            setattr(user.profile, field, value)
    session.commit()
    return user.profile


@router.post("/measurements", response_model=MeasurementOut, status_code=status.HTTP_201_CREATED,
             summary="Enregistrer une pesée (remplace celle du même jour)")
def add_measurement(body: MeasurementIn, user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    existing = session.scalar(select(Measurement).where(Measurement.user_id == user.id, Measurement.day == body.day))
    if existing:
        existing.weight_kg, existing.waist_cm = body.weight_kg, body.waist_cm
        measure = existing
    else:
        measure = Measurement(user_id=user.id, **body.model_dump())
        session.add(measure)
    session.commit()
    return measure


@router.get("/measurements", response_model=list[MeasurementOut], summary="Mes pesées")
def list_measurements(days: int = Query(90, ge=1, le=730), user: User = Depends(get_current_user),
                      session: Session = Depends(get_session)):
    since = date.today() - timedelta(days=days)
    return session.scalars(select(Measurement).where(Measurement.user_id == user.id, Measurement.day >= since)
                           .order_by(Measurement.day)).all()


@router.post("/meals", response_model=MealOut, status_code=status.HTTP_201_CREATED, summary="Ajouter un aliment au journal")
def add_meal(body: MealIn, user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    factor = body.quantity_g / 100
    if body.food_id is not None:
        food = session.get(Food, body.food_id)
        if food is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "aliment inconnu")
        label, per100 = food.name, (food.kcal, food.protein_g, food.carbs_g, food.fat_g)
    else:
        label, per100 = body.label, (body.kcal_100g, body.protein_100g, body.carbs_100g, body.fat_100g)
    kcal, protein, carbs, fat = (round((v or 0) * factor, 1) for v in per100)
    entry = MealEntry(user_id=user.id, food_id=body.food_id, day=body.day, label=label, quantity_g=body.quantity_g,
                      kcal=kcal, protein_g=protein, carbs_g=carbs, fat_g=fat)
    session.add(entry)
    session.commit()
    return entry


@router.get("/meals", response_model=list[MealOut], summary="Mon journal d'une journée")
def list_meals(day: date = Query(default_factory=date.today), user: User = Depends(get_current_user),
               session: Session = Depends(get_session)):
    return session.scalars(select(MealEntry).where(MealEntry.user_id == user.id, MealEntry.day == day)
                           .order_by(MealEntry.created_at)).all()


@router.delete("/meals/{entry_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Supprimer une ligne du journal")
def delete_meal(entry_id: int, user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    entry = session.get(MealEntry, entry_id)
    if entry is None or entry.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "entrée introuvable")
    session.delete(entry)
    session.commit()


@router.get("/export", summary="Exporter toutes mes données (droit d'accès et de portabilité)")
def export(user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    profile = ProfileOut.model_validate(user.profile).model_dump() if user.profile else None
    measures = session.scalars(select(Measurement).where(Measurement.user_id == user.id).order_by(Measurement.day))
    meals = session.scalars(select(MealEntry).where(MealEntry.user_id == user.id).order_by(MealEntry.day))
    return {"exporte_le": datetime.now(UTC).isoformat(timespec="seconds"),
            "compte": {"email": user.email, "cree_le": user.created_at.isoformat(),
                       "consentement_sante_le": user.health_consent_at.isoformat()},
            "profil": profile,
            "mesures": [MeasurementOut.model_validate(m).model_dump(mode="json") for m in measures],
            "journal": [MealOut.model_validate(m).model_dump(mode="json") for m in meals]}


@router.delete("", status_code=status.HTTP_204_NO_CONTENT, summary="Supprimer mon compte et mes données (droit à l'effacement)")
def delete_account(user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    # Profil, mesures, journal et jetons partent en cascade ; les événements de chat sont anonymisés
    # par la clé étrangère ON DELETE SET NULL (registre RGPD, traitement 4).
    session.delete(user)
    session.commit()
