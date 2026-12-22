"""Crée un profil de démonstration FICTIF avec 8 semaines de pesées et de repas.

Sert uniquement à la démonstration (aucune donnée réelle de personne, conformément au RGPD).
Les repas sont composés d'aliments réels du référentiel Ciqual ; les pesées suivent le bilan
énergétique avec un bruit quotidien réaliste (eau, glycogène). Aucun modèle n'est entraîné dessus.

Lancement : python -m app.seed_demo   (mot de passe lu dans DEMO_PASSWORD, sinon généré et affiché)
"""
import random
import secrets
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import engine, init_db
from app.models import Food, MealEntry, Measurement, Profile, User
from app.science import EPSILON_KCAL_PER_KG_DAY, RHO_KCAL_PER_KG
from app.security import hash_password

DEMO_EMAIL = "demo@nutripredict.local"
# Repas types : (mot-clé recherché dans Ciqual, grammes)
MEALS = [
    [("pain (aliment moyen)", 70), ("beurre ou assimile sans precision", 10), ("lait demi-ecreme (aliment moyen)", 200),
     ("muesli (aliment moyen)", 50)],
    [("poulet, filet sans peau grille", 150), ("riz blanc, cuit, sans sel", 200), ("haricot vert, cuit", 150),
     ("compote de pomme, preemballee", 100)],
    [("saumon, cuit, sans precision", 130), ("courgette, chair et peau, cuite", 200), ("emmental ou emmenthal", 30),
     ("pain (aliment moyen)", 50)],
    [("amande, avec peau", 25), ("banane, chair sans peau, crue", 120)],
]


def _find_food(session: Session, keyword: str) -> Food:
    food = session.scalars(select(Food).where(Food.source == "ciqual", Food.name_search.like(f"%{keyword}%"))
                           .order_by(Food.name).limit(1)).first()
    if food is None:
        raise LookupError(f"aliment introuvable dans le référentiel : {keyword} (lancer pipeline.import_db)")
    return food


def seed(session: Session, password: str, days: int = 56, today: date | None = None) -> User:
    today = today or date.today()
    rng = random.Random(2026)
    existing = session.scalars(select(User).where(User.email == DEMO_EMAIL)).first()
    if existing:
        session.delete(existing)
        session.flush()
        session.expunge_all()   # la base a supprimé les lignes liées : la session doit oublier ses copies
    user = User(email=DEMO_EMAIL, password_hash=hash_password(password), role="user",
                health_consent_at=datetime.now(UTC))
    # 29 ans et week-ends comptés depuis le jour du lancement : l'écran montre les chiffres des documents à toute date.
    user.profile = Profile(sex="M", birth_year=today.year - 29, height_cm=178.0, activity="peu_actif", goal="perte",
                           target_weight_kg=78.0)
    user.profile.conditions = ["hypertension"]  # antécédent fictif : montre l'adaptation des conseils
    session.add(user)
    session.flush()
    session.execute(delete(MealEntry).where(MealEntry.user_id == user.id))
    foods = [[(_find_food(session, k), g) for k, g in meal] for meal in MEALS]

    weight, start_weight, base_expenditure = 86.4, 86.4, 2650
    for offset in range(days, 0, -1):
        day = today - timedelta(days=offset)
        expenditure = base_expenditure + EPSILON_KCAL_PER_KG_DAY * (weight - start_weight) + rng.gauss(0, 120)
        scale = rng.uniform(0.85, 1.05) * (1.25 if offset % 7 in (0, 6) else 1.0)  # deux jours sur sept plus copieux
        intake = 0.0
        for meal in foods:
            if rng.random() < 0.08:  # repas oublié dans le journal
                continue
            for food, grams in meal:
                quantity = round(grams * scale * rng.uniform(0.8, 1.2))
                factor = quantity / 100
                entry = MealEntry(user_id=user.id, food_id=food.id, day=day, label=food.name, quantity_g=quantity,
                                  kcal=round(food.kcal * factor, 1), protein_g=round((food.protein_g or 0) * factor, 1),
                                  carbs_g=round((food.carbs_g or 0) * factor, 1), fat_g=round((food.fat_g or 0) * factor, 1))
                session.add(entry)
                intake += entry.kcal
        if rng.random() < 0.85:  # environ 6 pesées par semaine
            waist = 96 - (start_weight - weight) * 0.9 if offset % 7 == 5 else None
            session.add(Measurement(user_id=user.id, day=day, weight_kg=round(weight + rng.gauss(0, 0.6), 1),
                                    waist_cm=round(waist, 1) if waist else None))
        weight += (intake - expenditure) / RHO_KCAL_PER_KG
    session.commit()
    return user


def main() -> None:
    init_db()
    configured = get_settings().demo_password
    password = configured or secrets.token_urlsafe(12)
    with Session(engine) as session:
        seed(session, password)
    print(f"Profil de démonstration fictif créé : {DEMO_EMAIL}")
    if not configured:
        print(f"Mot de passe généré (à reporter dans .env sous DEMO_PASSWORD) : {password}")


if __name__ == "__main__":
    main()
