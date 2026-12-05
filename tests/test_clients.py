"""Client Open Food Facts (réponses simulées, sans réseau) et profil de démonstration."""
from datetime import date

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import engine, init_db
from app.kalman import DayLog, estimate_expenditure
from app.models import Food, MealEntry, Measurement, User
from app.off_client import fetch_product, valid_barcode
from app.seed_demo import DEMO_EMAIL, MEALS, seed


def _client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


@pytest.mark.parametrize("code, ok", [("3017620422003", True), ("12345678", True), ("1234567", False),
                                      ("12a45678", False), ("../../admin", False)])
def test_valid_barcode(code, ok):
    assert valid_barcode(code) is ok


def test_fetch_product_normalizes_fields():
    def handler(request: httpx.Request):
        assert request.url.host == "world.openfoodfacts.org"
        return httpx.Response(200, json={"status": 1, "product": {
            "product_name_fr": " Pâte à tartiner ", "brands": "Marque", "nutriscore_grade": "e",
            "nutriments": {"energy-kcal_100g": 539, "proteins_100g": "6.3", "fat_100g": "n/a"}}})
    product = fetch_product("3017620422003", _client(handler))
    assert product["name"] == "Pâte à tartiner" and product["kcal"] == 539
    assert product["protein_g"] == 6.3 and product["fat_g"] is None


def test_fetch_product_unknown_and_errors():
    assert fetch_product("12345678", _client(lambda r: httpx.Response(404))) is None
    assert fetch_product("12345678", _client(lambda r: httpx.Response(200, json={"status": 0}))) is None
    with pytest.raises(httpx.HTTPStatusError):
        fetch_product("12345678", _client(lambda r: httpx.Response(500)))
    with pytest.raises(ValueError):
        fetch_product("pas-un-code", _client(lambda r: httpx.Response(200)))


def test_seed_demo_creates_fictional_profile_usable_by_the_coach():
    init_db()
    with Session(engine) as session:
        for index, keyword in enumerate({k for meal in MEALS for k, _ in meal}):
            session.add(Food(source="ciqual", source_id=f"demo{index}", name=keyword, name_search=keyword,
                             group="test", kcal=150, protein_g=8, carbs_g=15, fat_g=6))
        session.commit()
        user = seed(session, "mot-de-passe-demo", days=40, today=date(2026, 12, 5))
        assert session.scalars(select(User).where(User.email == DEMO_EMAIL)).one().profile.goal == "perte"
        measures = session.scalars(select(Measurement).where(Measurement.user_id == user.id)).all()
        meals = session.scalars(select(MealEntry).where(MealEntry.user_id == user.id)).all()
        assert 25 < len(measures) <= 40 and len(meals) > 300
        seed(session, "mot-de-passe-demo", days=40, today=date(2026, 12, 5))   # relançable sans doublon
        assert len(session.scalars(select(User).where(User.email == DEMO_EMAIL)).all()) == 1
        weights = {m.day: m.weight_kg for m in measures}
        estimate = estimate_expenditure([DayLog(weights.get(d)) for d in sorted(weights)], prior_kcal=2500)
        assert estimate.weighings == len(measures)
