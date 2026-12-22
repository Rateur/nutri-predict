"""Client Open Food Facts (réponses simulées, sans réseau) et profil de démonstration."""
from datetime import date

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import science
from app.bodyfat import BodyFatModel
from app.coach_service import build_summary
from app.db import engine, init_db
from app.kalman import DayLog, estimate_expenditure
from app.models import Food, MealEntry, Measurement, User
from app.off_client import fetch_product, valid_barcode
from app.seed_demo import DEMO_EMAIL, MEALS, seed
from pipeline.extract_off import resolve_cdn_url
from veille.benchmark_llm_local import build_cases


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


def test_resolve_cdn_url_follows_the_redirect_once(monkeypatch):
    # incident du 05/12 : les milliers de lectures partielles de DuckDB passaient par huggingface.co, qui répondait 429
    answers = {"redirige": httpx.Response(302, headers={"location": "https://cdn.test/f.parquet?sig=1"}),
               "direct": httpx.Response(200), "limite": httpx.Response(429)}
    seen = []

    def head(url, **options):
        seen.append((url, options["follow_redirects"]))
        response = answers[url.rsplit("/", 1)[-1]]
        response.request = httpx.Request("HEAD", url)
        return response

    monkeypatch.setattr("pipeline.extract_off.httpx.head", head)
    assert resolve_cdn_url("https://hf.test/redirige") == "https://cdn.test/f.parquet?sig=1"
    assert resolve_cdn_url("https://hf.test/direct") == "https://hf.test/direct"
    with pytest.raises(httpx.HTTPStatusError):
        resolve_cdn_url("https://hf.test/limite")
    assert [follow for _, follow in seen] == [False] * 3


def test_seed_demo_shows_the_same_numbers_on_any_day():
    # le 8 janvier, l'écran aurait affiché 2 882 et 2 632 au lieu des chiffres des diapositives : un an de plus au
    # 1er janvier, et des week-ends placés selon le vrai calendrier
    init_db()
    with Session(engine) as session:
        for index, keyword in enumerate({k for meal in MEALS for k, _ in meal}):
            session.merge(Food(id=9000 + index, source="ciqual", source_id=f"jour{index}", name=keyword, name_search=keyword,
                               group="test", kcal=150, protein_g=8, carbs_g=15, fat_g=6))
        session.commit()

        def snapshot(today: date) -> tuple:
            user = seed(session, "mot-de-passe-demo", days=40, today=today)
            measures = session.scalars(select(Measurement).where(Measurement.user_id == user.id)).all()
            meals = session.scalars(select(MealEntry).where(MealEntry.user_id == user.id)).all()
            return (today.year - user.profile.birth_year,
                    sorted(((today - m.day).days, m.weight_kg, m.waist_cm or 0) for m in measures),
                    sorted(((today - e.day).days, e.label, e.kcal) for e in meals))

        assert snapshot(date(2026, 12, 5)) == snapshot(date(2027, 1, 8))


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


def test_benchmark_compares_figures_to_the_coach_calculation():
    # QA du 21/12 : tout poids entre 60 et 90 kg passait pour exact, dont celui de la règle des 7 700 kcal
    init_db()
    with Session(engine) as session:
        user = seed(session, "mot-de-passe-demo", days=40)          # à la date du jour : le bilan ne garde que 120 jours
        model = BodyFatModel.load()
        cases = {case["q"]: case["ok"] for case in build_cases(session, user, model)}
        summary = build_summary(session, user, model)
        end = science.forecast_weight(summary["tendance"]["poids_tendance_kg"], -300, 90)[-1]
    forecast = next(ok for question, ok in cases.items() if "3 mois" in question)
    assert forecast(f"Environ {end['hall']:.1f} kg dans 3 mois.".replace(".", ",", 1))
    assert not forecast(f"Environ {end['regle_7700']} kg dans 3 mois.")
    fat = model.predict(sex="M", age=summary["profil"]["age"], weight_kg=summary["profil"]["poids_kg"], height_cm=178,
                        waist_cm=92).body_fat_pct
    waist = next(ok for question, ok in cases.items() if "tour de taille" in question)
    assert waist(f"Environ {fat} %.") and not waist(f"Environ {fat + 3:.1f} %, pour 92 cm.")
    rice = next(ok for question, ok in cases.items() if "riz" in question)   # 155 kcal pour 100 g, 232,5 pour 150 g
    assert rice("Environ 232,5 kcal (155 kcal pour 100 g).")
    assert not rice("150 g de riz blanc cuit contiennent environ 146 à 155 kcal.")
