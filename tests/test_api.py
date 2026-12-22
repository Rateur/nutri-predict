"""Tests d'intégration de l'API : tous les endpoints, l'authentification et les protections OWASP (C9, C17)."""
import re
from datetime import UTC, date, datetime, timedelta

import httpx
import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.config import get_settings
from app.db import SessionLocal
from app.deps import limiter
from app.main import app
from app.models import Food, User

PASSWORD = "motdepasse-solide-42"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        with SessionLocal() as session:
            session.add_all([
                Food(source="ciqual", source_id="20001", name="Pomme, crue", name_search="pomme, crue", group="fruits",
                     kcal=53.6, protein_g=0.3, carbs_g=11.6, fat_g=0.3),
                Food(source="off", source_id="3017620422003", name="Pâte à tartiner", name_search="pate a tartiner",
                     group="non classé", kcal=539, protein_g=6.3, carbs_g=57.5, fat_g=30.9, nutriscore="E"),
                Food(source="ciqual", source_id="20002", name="Compote de pomme", name_search="compote de pomme",
                     group="fruits", kcal=70, protein_g=0.3, carbs_g=16, fat_g=0.2),
            ])
            session.commit()
        yield test_client


@pytest.fixture(autouse=True)
def _reset_rate_limits():
    limiter.reset()


def register(client, email):
    response = client.post("/api/v1/auth/register", json={"email": email, "password": PASSWORD, "health_consent": True})
    assert response.status_code == 201, response.text
    return response.json()


def auth(tokens):
    return {"Authorization": f"Bearer {tokens['access_token']}"}


# ----------------------------------------------------------------------------- Authentification

def test_register_requires_consent_and_rejects_unknown_fields(client):
    no_consent = {"email": "x@test.fr", "password": PASSWORD, "health_consent": False}
    assert client.post("/api/v1/auth/register", json=no_consent).status_code == 422
    mass_assignment = {"email": "x@test.fr", "password": PASSWORD, "health_consent": True, "role": "admin"}
    assert client.post("/api/v1/auth/register", json=mass_assignment).status_code == 422
    short = {"email": "x@test.fr", "password": "court", "health_consent": True}
    assert client.post("/api/v1/auth/register", json=short).status_code == 422


def test_register_login_and_duplicate(client):
    tokens = register(client, "Alice@Test.fr")
    assert tokens["token_type"] == "bearer" and tokens["expires_in"] == 900
    assert client.get("/api/v1/me", headers=auth(tokens)).json() == {"email": "alice@test.fr", "role": "user"}
    again = client.post("/api/v1/auth/register", json={"email": "alice@test.fr", "password": PASSWORD, "health_consent": True})
    assert again.status_code == 409
    assert client.post("/api/v1/auth/login", json={"email": "alice@test.fr", "password": PASSWORD}).status_code == 200


def test_login_failures_are_uniform_and_rate_limited(client):
    register(client, "bob@test.fr")
    wrong = client.post("/api/v1/auth/login", json={"email": "bob@test.fr", "password": "mauvais-mot-de-passe"})
    unknown = client.post("/api/v1/auth/login", json={"email": "personne@test.fr", "password": PASSWORD})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()  # pas d'énumération des comptes
    statuses = [client.post("/api/v1/auth/login", json={"email": "bob@test.fr", "password": "x"}).status_code
                for _ in range(6)]
    assert statuses[-1] == 429


def test_refresh_rotation_and_reuse_detection(client):
    tokens = register(client, "carla@test.fr")
    rotated = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert rotated.status_code == 200 and rotated.json()["refresh_token"] != tokens["refresh_token"]
    reuse = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert reuse.status_code == 401
    # la réutilisation a révoqué toute la famille : le jeton légitime ne marche plus non plus
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": rotated.json()["refresh_token"]}).status_code == 401


def test_logout_revokes_refresh_token(client):
    tokens = register(client, "dan@test.fr")
    assert client.post("/api/v1/auth/logout", json={"refresh_token": tokens["refresh_token"]}).status_code == 204
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}).status_code == 401


def test_invalid_tokens_are_rejected(client):
    tokens = register(client, "eve@test.fr")
    assert client.get("/api/v1/me").status_code == 401
    assert client.get("/api/v1/me", headers={"Authorization": f"Bearer {tokens['refresh_token']}"}).status_code == 401
    expired = jwt.encode({"sub": "1", "role": "user", "type": "access", "exp": datetime.now(UTC) - timedelta(minutes=1)},
                         get_settings().jwt_secret, algorithm="HS256")
    assert client.get("/api/v1/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401
    forged = jwt.encode({"sub": "1", "role": "admin", "type": "access", "exp": datetime.now(UTC) + timedelta(minutes=5)},
                        "mauvaise-cle-de-signature-de-32-octets", algorithm="HS256")
    assert client.get("/api/v1/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


# ----------------------------------------------------------------------------- Mon compte

PROFILE = {"sex": "M", "birth_year": 1995, "height_cm": 178, "activity": "peu_actif", "goal": "perte",
           "target_weight_kg": 78}


def test_profile_and_measurements(client):
    headers = auth(register(client, "fred@test.fr"))
    assert client.get("/api/v1/me/profile", headers=headers).status_code == 404
    assert client.put("/api/v1/me/profile", headers=headers, json=PROFILE).json()["goal"] == "perte"
    assert client.put("/api/v1/me/profile", headers=headers, json={**PROFILE, "birth_year": 2020}).status_code == 422
    today = date.today().isoformat()
    client.post("/api/v1/me/measurements", headers=headers, json={"day": today, "weight_kg": 85.0})
    client.post("/api/v1/me/measurements", headers=headers, json={"day": today, "weight_kg": 84.6, "waist_cm": 95})
    measures = client.get("/api/v1/me/measurements", headers=headers).json()
    assert measures == [{"day": today, "weight_kg": 84.6, "waist_cm": 95.0}]
    future = (date.today() + timedelta(days=1)).isoformat()
    assert client.post("/api/v1/me/measurements", headers=headers, json={"day": future, "weight_kg": 80}).status_code == 422


def test_underweight_goals_are_refused_or_adapted(client):
    headers = auth(register(client, "maigreur@test.fr"))
    small = {**PROFILE, "sex": "F", "height_cm": 165, "target_weight_kg": 40}          # IMC visé : 14,7
    refused = client.put("/api/v1/me/profile", headers=headers, json=small)
    assert refused.status_code == 422 and "18,5" in refused.json()["detail"][0]["msg"]
    assert refused.json()["detail"][0]["loc"][-1] == "target_weight_kg"                 # l'interface désigne le champ
    just_above = {**small, "target_weight_kg": 50.5}                                    # IMC 18,55
    assert client.put("/api/v1/me/profile", headers=headers, json=just_above).status_code == 200
    # reprendre du poids en partant de très bas reste possible
    assert client.put("/api/v1/me/profile", headers=headers, json={**small, "goal": "prise"}).status_code == 200
    client.put("/api/v1/me/profile", headers=headers, json={**small, "target_weight_kg": None})
    client.post("/api/v1/me/measurements", headers=headers, json={"day": date.today().isoformat(), "weight_kg": 46})
    summary = client.get("/api/v1/coach/summary", headers=headers).json()
    assert summary["profil"]["imc"] == 16.9 and summary["objectif_calorique"]["ecart_kcal"] == 0
    assert sum("18,5" in warning for warning in summary["avertissements"]) == 1          # dit une fois, pas deux
    # juste au-dessus du seuil : la prévision s'arrête au poids d'un IMC de 18,5 au lieu d'annoncer 45,8 kg
    client.post("/api/v1/me/measurements", headers=headers, json={"day": date.today().isoformat(), "weight_kg": 50.8})
    summary = client.get("/api/v1/coach/summary", headers=headers).json()
    assert summary["objectif_calorique"]["ecart_kcal"] < 0 and min(point["hall"] for point in summary["prevision"]) >= 50.36
    assert any("18,5" in warning for warning in summary["avertissements"])


def test_meals_journal_and_object_level_authorization(client):
    alice, mallory = auth(register(client, "gina@test.fr")), auth(register(client, "mallory@test.fr"))
    with SessionLocal() as session:
        apple_id = session.execute(text("SELECT id FROM aliment WHERE source_id = '20001'")).scalar_one()
    today = date.today().isoformat()
    from_ref = client.post("/api/v1/me/meals", headers=alice, json={"day": today, "food_id": apple_id, "quantity_g": 150})
    assert from_ref.status_code == 201 and from_ref.json()["kcal"] == pytest.approx(80.4)
    free = client.post("/api/v1/me/meals", headers=alice, json={"day": today, "label": "Gâteau maison", "quantity_g": 80,
                                                                "kcal_100g": 400})
    assert free.json()["kcal"] == 320
    assert client.post("/api/v1/me/meals", headers=alice, json={"day": today, "quantity_g": 80}).status_code == 422
    assert len(client.get("/api/v1/me/meals", headers=alice).json()) == 2
    entry_id = free.json()["id"]
    assert client.delete(f"/api/v1/me/meals/{entry_id}", headers=mallory).status_code == 404   # BOLA
    assert client.delete(f"/api/v1/me/meals/{entry_id}", headers=alice).status_code == 204


def test_export_and_erasure(client):
    tokens = register(client, "hugo@test.fr")
    headers = auth(tokens)
    client.put("/api/v1/me/profile", headers=headers, json=PROFILE)
    client.post("/api/v1/me/measurements", headers=headers, json={"day": date.today().isoformat(), "weight_kg": 80})
    export = client.get("/api/v1/me/export", headers=headers).json()
    assert export["compte"]["email"] == "hugo@test.fr" and len(export["mesures"]) == 1
    assert "password_hash" not in str(export)
    assert client.delete("/api/v1/me", headers=headers).status_code == 204
    assert client.post("/api/v1/auth/login", json={"email": "hugo@test.fr", "password": PASSWORD}).status_code == 401
    with SessionLocal() as session:
        assert session.query(User).filter_by(email="hugo@test.fr").count() == 0


# ----------------------------------------------------------------------------- Coach et modèle

BODY = {"sex": "F", "age": 30, "weight_kg": 60, "height_cm": 165, "waist_cm": 75}


def test_bodyfat_endpoint(client):
    headers = auth(register(client, "ines@test.fr"))
    assert client.post("/api/v1/coach/bodyfat", json=BODY).status_code == 401
    result = client.post("/api/v1/coach/bodyfat", headers=headers, json=BODY).json()
    assert result["low"] < result["body_fat_pct"] < result["high"] and result["warnings"] == []
    assert result["model_version"].startswith("bodyfat-")
    older = client.post("/api/v1/coach/bodyfat", headers=headers, json={**BODY, "age": 70}).json()
    assert "hors du domaine" in older["warnings"][0]
    assert client.post("/api/v1/coach/bodyfat", headers=headers, json={**BODY, "waist_cm": 10}).status_code == 422


def test_summary_requires_profile_then_learns_from_logs(client):
    headers = auth(register(client, "jules@test.fr"))
    assert client.get("/api/v1/coach/summary", headers=headers).status_code == 409
    client.put("/api/v1/me/profile", headers=headers, json=PROFILE)
    weight = 88.0
    for offset in range(35, -1, -1):
        day = (date.today() - timedelta(days=offset)).isoformat()
        client.post("/api/v1/me/measurements", headers=headers,
                    json={"day": day, "weight_kg": round(weight, 1), "waist_cm": 98 if offset == 0 else None})
        client.post("/api/v1/me/meals", headers=headers,
                    json={"day": day, "label": "Repas", "quantity_g": 1000, "kcal_100g": 210})
        weight -= 0.07   # environ -0,5 kg par semaine avec 2 100 kcal/j
    summary = client.get("/api/v1/coach/summary", headers=headers).json()
    assert summary["depense"]["jours"] == 36 and summary["depense"]["pesees"] == 36
    assert 2300 < summary["depense"]["adaptative"] < 3100      # 2 100 kcal + ~620 kcal de déficit mesuré
    assert summary["masse_grasse"]["body_fat_pct"] > 10
    assert summary["objectif_calorique"]["kcal"] < summary["depense"]["retenue"]
    assert len(summary["prevision"]) > 10 and len(summary["historique"]) == 36


@pytest.mark.parametrize("route", ["foods/1", "guidelines", "bodyfat"])
def test_every_data_route_is_rate_limited(client, route):
    headers = {"X-API-Key": "cle-partenaire-test"}
    statuses = [client.get(f"/api/v1/data/{route}?page_size=1", headers=headers).status_code for _ in range(61)]
    assert statuses[0] != 429 and statuses[-1] == 429


def test_a_day_in_progress_does_not_change_the_summary(client):
    # une banane au petit-déjeuner comptait comme l'apport de toute la journée : le poids tendance baissait de 0,28 kg
    headers = auth(register(client, "petit-dejeuner@test.fr"))
    client.put("/api/v1/me/profile", headers=headers, json=PROFILE)
    for offset in range(20, 0, -1):
        day = (date.today() - timedelta(days=offset)).isoformat()
        client.post("/api/v1/me/measurements", headers=headers, json={"day": day, "weight_kg": 84})
        meal = {"day": day, "label": "Repas", "quantity_g": 1000, "kcal_100g": 220}
        client.post("/api/v1/me/meals", headers=headers, json=meal)
    before = client.get("/api/v1/coach/summary", headers=headers).json()
    client.post("/api/v1/me/meals", headers=headers, json={**meal, "day": date.today().isoformat(), "label": "Banane",
                                                           "quantity_g": 120, "kcal_100g": 90})
    after = client.get("/api/v1/coach/summary", headers=headers).json()
    for key in ("depense", "tendance", "apport_moyen_14j"):
        assert after[key] == before[key], key
    assert after["historique"][-1]["apport"] == 108                                     # le repas reste affiché


def test_forecast_and_model_card(client):
    headers = auth(register(client, "karim@test.fr"))
    points = client.post("/api/v1/coach/forecast", headers=headers,
                         json={"weight_kg": 90, "energy_gap_kcal": -500, "days": 30}).json()
    assert points[-1]["hall"] < 90 and points[-1]["regle_7700"] < points[-1]["hall"]
    card = client.get("/api/v1/coach/model-card").json()
    assert card["test"]["modele"]["mae"] < card["test"]["rfm"]["mae"] and card["limites"]


# ----------------------------------------------------------------------------- Aliments

def test_food_search_ranks_prefix_matches_first(client):
    headers = auth(register(client, "lea@test.fr"))
    names = [f["name"] for f in client.get("/api/v1/foods/search", params={"q": "Pomme"}, headers=headers).json()]
    assert names == ["Pomme, crue", "Compote de pomme"]
    assert client.get("/api/v1/foods/search", params={"q": "p"}, headers=headers).status_code == 422


def test_food_by_id(client):
    headers = auth(register(client, "nora@test.fr"))
    found = client.get("/api/v1/foods/search", params={"q": "Pomme"}, headers=headers).json()[0]
    assert client.get(f"/api/v1/foods/{found['id']}", headers=headers).json() == found
    assert client.get("/api/v1/foods/999999", headers=headers).status_code == 404
    assert client.get(f"/api/v1/foods/{found['id']}").status_code == 401


def test_barcode_lookup_cache_and_external_errors(client, monkeypatch):
    headers = auth(register(client, "marc@test.fr"))
    assert client.get("/api/v1/foods/barcode/3017620422003", headers=headers).json()["nutriscore"] == "E"
    assert client.get("/api/v1/foods/barcode/12ab", headers=headers).status_code == 422
    calls = []

    def fake_fetch(code, _client):
        calls.append(code)
        return {"code": code, "name": "Yaourt test", "brands": "Marque", "nutriscore_grade": "a", "kcal": 60,
                "protein_g": 4, "carbs_g": 7, "fat_g": 1.5, "sugars_g": 6, "fiber_g": 0, "sat_fat_g": 1, "salt_g": 0.1}

    monkeypatch.setattr("app.routers.foods.fetch_product", fake_fetch)
    first = client.get("/api/v1/foods/barcode/1234567890123", headers=headers)
    second = client.get("/api/v1/foods/barcode/1234567890123", headers=headers)
    assert first.status_code == second.status_code == 200 and calls == ["1234567890123"]  # mis en cache en base
    assert first.json()["nutriscore"] == "A"

    def down(code, _client):
        raise httpx.ConnectError("réseau indisponible")

    monkeypatch.setattr("app.routers.foods.fetch_product", down)
    assert client.get("/api/v1/foods/barcode/9999999999999", headers=headers).status_code == 503


# ----------------------------------------------------------------------------- API de données

def test_data_api_access_control(client):
    user_headers = auth(register(client, "nina@test.fr"))
    assert client.get("/api/v1/data/foods").status_code == 401
    assert client.get("/api/v1/data/foods", headers={"X-API-Key": "fausse-cle"}).status_code == 401
    assert client.get("/api/v1/data/foods", headers=user_headers).status_code == 403
    partner = {"X-API-Key": "cle-partenaire-test"}
    page = client.get("/api/v1/data/foods", headers=partner, params={"source": "ciqual", "page_size": 1}).json()
    assert page["total"] >= 2 and len(page["items"]) == 1
    assert client.get("/api/v1/data/foods", headers=partner, params={"page_size": 500}).status_code == 422
    with SessionLocal() as session:
        session.execute(text("UPDATE utilisateur SET role = 'admin' WHERE email = 'nina@test.fr'"))
        session.commit()
    admin = auth(client.post("/api/v1/auth/login", json={"email": "nina@test.fr", "password": PASSWORD}).json())
    assert client.get("/api/v1/data/foods", headers=admin).status_code == 200


def test_non_ascii_keys_are_refused_not_a_server_error(client):
    # compare_digest refuse les chaînes non ASCII : une clé avec un accent donnait une erreur 500
    for path, headers in (("/api/v1/data/foods", {"X-API-Key": "clé".encode()}),
                          ("/api/v1/ops/alerts", {"Authorization": "Bearer jétôn".encode()})):
        response = client.request("POST" if "ops" in path else "GET", path, headers=headers, json={} if "ops" in path else None)
        assert response.status_code == 401 and response.headers["WWW-Authenticate"], path


def test_data_api_datasets(client):
    partner = {"X-API-Key": "cle-partenaire-test"}
    guidelines = client.get("/api/v1/data/guidelines", headers=partner).json()
    assert guidelines["total"] > 90 and guidelines["items"][0]["source"] == "Santé publique France"
    bodyfat = client.get("/api/v1/data/bodyfat", headers=partner, params={"cycle": "2017-2018", "page_size": 5}).json()
    assert bodyfat["total"] > 2000 and len(bodyfat["items"]) == 5
    food_id = client.get("/api/v1/data/foods", headers=partner).json()["items"][0]["id"]
    assert client.get(f"/api/v1/data/foods/{food_id}", headers=partner).status_code == 200
    assert client.get("/api/v1/data/foods/999999", headers=partner).status_code == 404


# ----------------------------------------------------------------------------- Supervision et en-têtes

def test_health_ready_metrics_and_security_headers(client):
    health = client.get("/health")
    assert health.json() == {"statut": "ok"}
    for header in ("X-Content-Type-Options", "X-Frame-Options", "Content-Security-Policy", "X-Request-ID"):
        assert header in health.headers
    assert client.get("/ready").json()["statut"] == "pret"
    metrics = client.get("/metrics").text
    assert "nutripredict_predictions_total" in metrics and "http_requests_total" in metrics
    assert client.get("/openapi.json").json()["info"]["title"] == "NutriPredict API"


def test_api_documentation_works_offline_with_the_same_csp(client):
    # /docs chargeait Swagger depuis cdn.jsdelivr.net : page blanche sans internet, et seule page sans CSP
    page = client.get("/docs")
    assets = re.findall(r'(?:src|href)="([^"]+)"', page.text)
    assert page.status_code == 200 and len(assets) >= 3
    assert all(url.startswith("/static/") and client.get(url).status_code == 200 for url in assets)
    assert page.headers["Content-Security-Policy"] == client.get("/health").headers["Content-Security-Policy"]
    assert not re.search(r"<script(?![^>]*src=)", page.text)                             # aucun script en ligne
    assert client.get("/redoc").status_code == 404


def test_food_search_prefers_the_base_food(client):
    with SessionLocal() as session:
        session.add_all([
            Food(source="ciqual", source_id="53100", name="Banane plantain, crue", name_search="banane plantain, crue",
                 group="fruits", kcal=132),
            Food(source="ciqual", source_id="13005", name="Banane, chair sans peau, crue",
                 name_search="banane, chair sans peau, crue", group="fruits", kcal=90),
            Food(source="ciqual", source_id="18066", name="Thé, feuille", name_search="the, feuille", group="boissons",
                 kcal=232),
            Food(source="ciqual", source_id="18155", name="Thé infusé, sans sucres ajoutés",
                 name_search="the infuse, sans sucres ajoutes", group="boissons", kcal=0.4),
            Food(source="ciqual", source_id="23421", name="Pâte brisée, cuite", name_search="pate brisee, cuite",
                 group="céréales", kcal=473),
            Food(source="ciqual", source_id="25154", name="Pâtes fraîches, cuites", name_search="pates fraiches, cuites",
                 group="céréales", kcal=198),
        ])
        session.commit()
    headers = auth(register(client, "banane@test.fr"))
    for q, first in (("banane", "Banane, chair sans peau, crue"), ("banane de 120 g", "Banane, chair sans peau, crue"),
                     ("thé", "Thé infusé, sans sucres ajoutés"), ("200 g de pâtes cuites", "Pâtes fraîches, cuites")):
        assert client.get("/api/v1/foods/search", params={"q": q}, headers=headers).json()[0]["name"] == first, q


def test_food_search_ignores_punctuation_and_quantities(client):
    # banc d'essai des modèles locaux (05/12) : « riz blanc cuit » ne trouvait pas « Riz blanc, cuit »
    with SessionLocal() as session:
        session.add(Food(source="ciqual", source_id="9104", name="Riz blanc, cuit, non salé",
                         name_search="riz blanc, cuit, non sale", group="céréales", kcal=145))
        session.add(Food(source="ciqual", source_id="9105", name="Riz blanc étuvé, cuit", name_search="riz blanc etuve, cuit",
                         group="céréales", kcal=146))   # avant l'autre dans l'ordre alphabétique, mais moins proche
        session.commit()
    headers = auth(register(client, "riz@test.fr"))
    for q in ("riz blanc cuit", "150 g de riz blanc cuit", "150g de riz blanc cuit", "50 grammes de riz blanc cuit", "Riz cuit"):
        names = [f["name"] for f in client.get("/api/v1/foods/search", params={"q": q}, headers=headers).json()]
        assert "Riz blanc, cuit, non salé" in names and (q == "Riz cuit" or names[0] == "Riz blanc, cuit, non salé"), q
    assert client.get("/api/v1/foods/search", params={"q": "!!"}, headers=headers).json() == []


def test_profile_conditions_are_encrypted_and_adapt_the_summary(client):
    headers = auth(register(client, "antecedents@test.fr"))
    profile = {**PROFILE, "conditions": ["diabete", "hypertension"]}
    assert client.put("/api/v1/me/profile", headers=headers, json={**profile, "conditions": ["inconnu"]}).status_code == 422
    saved = client.put("/api/v1/me/profile", headers=headers, json=profile).json()
    assert saved["conditions"] == ["diabete", "hypertension"]
    with SessionLocal() as session:
        raw = session.execute(text("SELECT antecedents FROM profil p JOIN utilisateur u ON u.id = p.user_id "
                                   "WHERE u.email = 'antecedents@test.fr'")).scalar_one()
    assert "diabete" not in raw                                    # chiffré en base
    client.post("/api/v1/me/measurements", headers=headers, json={"day": date.today().isoformat(), "weight_kg": 92})
    summary = client.get("/api/v1/coach/summary", headers=headers).json()
    assert summary["objectif_calorique"]["ecart_kcal"] == -300    # déficit plafonné pour le diabète
    assert any(w.startswith("Diabète") for w in summary["avertissements"])
    assert summary["profil"]["antecedents"] == ["diabete", "hypertension"]
