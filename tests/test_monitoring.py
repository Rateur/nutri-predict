"""Tests du monitoring : dérive, webhook d'alertes, cohérence entre métriques, règles d'alerte et tableau de bord."""
import json
import random
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from prometheus_client import REGISTRY

from app.bodyfat import BodyFatModel
from app.db import SessionLocal
from app.deps import limiter
from app.main import app
from app.monitoring import DriftMonitor

ROOT = Path(__file__).resolve().parents[1]

DASHBOARD = ROOT / "monitoring" / "grafana" / "dashboards" / "nutripredict.json"
REFERENCE = BodyFatModel.load().card["reference"]


def _profiles(rng, n, drifted):
    for _ in range(n):
        yield {"sex": rng.choice("FM"), "age": rng.randint(60, 85) if drifted else rng.randint(20, 55),
               "weight_kg": rng.gauss(100 if drifted else 80, 12), "height_cm": rng.gauss(168, 9),
               "waist_cm": rng.gauss(115 if drifted else 96, 12)}


def test_drift_score_stays_low_on_training_like_inputs():
    monitor, rng = DriftMonitor(REFERENCE), random.Random(1)
    scores = {}
    for inputs in _profiles(rng, 60, drifted=False):
        scores = monitor.observe(inputs)
    assert scores and max(scores.values()) < 0.5


def test_drift_score_rises_on_shifted_inputs_and_counts_out_of_domain():
    monitor, rng = DriftMonitor(REFERENCE), random.Random(2)
    before = REGISTRY.get_sample_value("nutripredict_out_of_domain_total", {"feature": "age_hors_18_59"}) or 0
    for inputs in _profiles(rng, 60, drifted=True):
        scores = monitor.observe(inputs)
    assert scores["age"] > 1 and scores["waist_cm"] > 0.5
    after = REGISTRY.get_sample_value("nutripredict_out_of_domain_total", {"feature": "age_hors_18_59"})
    assert after - before == 60
    gauge = REGISTRY.get_sample_value("nutripredict_input_drift_score", {"feature": "age"})
    assert gauge == pytest.approx(scores["age"], abs=1e-3)


def test_no_score_before_minimum_samples():
    monitor = DriftMonitor(REFERENCE)
    assert monitor.observe({"sex": "F", "age": 30, "weight_kg": 60, "height_cm": 165, "waist_cm": 75}) == {}


ALERT = {"alerts": [{"status": "firing", "labels": {"alertname": "DeriveDesEntrees", "severity": "warning"},
                     "annotations": {"summary": "Les profils reçus s'éloignent des données d'entraînement"},
                     "startsAt": "2026-12-05T10:00:00Z"}]}


def test_alert_webhook_requires_its_token_and_is_listed_for_admins():
    limiter.reset()
    with TestClient(app) as client:
        assert client.post("/api/v1/ops/alerts", json=ALERT).status_code == 401
        assert client.post("/api/v1/ops/alerts", json=ALERT, headers={"Authorization": "Bearer faux"}).status_code == 401
        ok = client.post("/api/v1/ops/alerts", json=ALERT, headers={"Authorization": "Bearer jeton-webhook-test"})
        assert ok.status_code == 202 and ok.json() == {"recues": 1}
        tokens = client.post("/api/v1/auth/register", json={"email": "ops@test.fr", "password": "motdepasse-solide-42",
                                                            "health_consent": True}).json()
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}
        assert client.get("/api/v1/ops/alerts", headers=headers).status_code == 403
        with SessionLocal() as session:
            session.execute(__import__("sqlalchemy").text("UPDATE utilisateur SET role='admin' WHERE email='ops@test.fr'"))
            session.commit()
        alerts = client.get("/api/v1/ops/alerts", headers=headers).json()
        assert alerts[0]["alerte"] == "DeriveDesEntrees" and alerts[0]["statut"] == "firing"
        assert 'nutripredict_alerts_received_total{alertname="DeriveDesEntrees",status="firing"}' in client.get("/metrics").text


def _declared_metrics() -> set[str]:
    sources = "".join((ROOT / path).read_text(encoding="utf-8") for path in ("app/monitoring.py", "app/routers/ops.py"))
    return set(re.findall(r'"(nutripredict_\w+)"', sources))


def _base(name: str) -> str:
    return re.sub(r"_(bucket|count|sum)$", "", name)


def test_alert_rules_and_dashboard_only_use_existing_metrics():
    declared = _declared_metrics()
    rules = (ROOT / "monitoring" / "alerts.yml").read_text(encoding="utf-8")
    dashboard = DASHBOARD.read_text(encoding="utf-8")
    used = {_base(m) for m in re.findall(r"nutripredict_\w+", rules + dashboard)}
    assert used <= declared, f"métriques inconnues : {used - declared}"
    assert {"nutripredict_input_drift_score", "nutripredict_llm_errors_total"} <= used


def test_alert_jobs_exist_in_prometheus_config():
    """Une règle qui cite un job absent de prometheus.yml ne partirait jamais."""
    rules = (ROOT / "monitoring" / "alerts.yml").read_text(encoding="utf-8")
    jobs = set(re.findall(r"job_name: ([\w-]+)", (ROOT / "monitoring" / "prometheus.yml").read_text(encoding="utf-8")))
    cited = set(re.findall(r'job="([\w-]+)"', rules))
    assert {"nutripredict-api", "api-prete"} <= cited <= jobs, f"jobs inconnus : {cited - jobs}"



def test_exception_logs_keep_the_stack_trace(capsys):
    """Sans dict_tracebacks, log.exception n'écrivait que « exc_info »: true : la pile d'appels était perdue."""
    import structlog
    try:
        raise ValueError("panne simulée")
    except ValueError:
        structlog.get_logger("test").exception("erreur")
    line = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert line["exception"][0]["exc_type"] == "ValueError" and line["exception"][0]["frames"]


def test_error_logs_never_contain_what_the_person_typed(capsys, monkeypatch):
    """structlog écrit par défaut les variables locales : une base arrêtée au moment d'une connexion journalisait le mot de
    passe, et une question au coach se retrouvait en clair (relecture du 22/12)."""
    from fastapi.testclient import TestClient

    from app.main import app
    from app.routers import auth
    monkeypatch.setattr(auth, "verify_password", lambda *a: 1 / 0)
    account = {"email": "journal@test.fr", "password": "motdepasse-solide-42"}
    with TestClient(app, raise_server_exceptions=False) as client:
        client.post("/api/v1/auth/register", json={**account, "health_consent": True})
        response = client.post("/api/v1/auth/login", json=account)
    log = capsys.readouterr().out
    assert response.status_code == 500 and "ZeroDivisionError" in log
    assert "motdepasse-solide-42" not in log and "journal@test.fr" not in log


def test_dashboard_panels_are_described():
    panels = json.loads(DASHBOARD.read_text(encoding="utf-8"))["panels"]
    data_panels = [p for p in panels if p["type"] != "row"]
    assert len(data_panels) >= 12
    assert all(p["description"] for p in data_panels)
    assert all(t["datasource"]["uid"] == "prometheus" for p in data_panels for t in p["targets"])


def test_dashboard_views_do_not_inflate_predictions_or_drift():
    """Non-régression de l'incident du 05/12/2026 : 40 affichages du bilan par un même utilisateur
    comptaient 40 prédictions identiques et faisaient dépasser le seuil de dérive."""
    from datetime import date, timedelta

    from sqlalchemy import func, select

    from app.models import PredictionLog

    limiter.reset()
    with TestClient(app) as client:
        tokens = client.post("/api/v1/auth/register", json={"email": "refresh@test.fr", "password": "motdepasse-solide-42",
                                                            "health_consent": True}).json()
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}
        client.put("/api/v1/me/profile", headers=headers, json={"sex": "M", "birth_year": 1997, "height_cm": 191,
                                                                "activity": "actif", "goal": "maintien"})
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        client.post("/api/v1/me/measurements", headers=headers, json={"day": yesterday, "weight_kg": 90, "waist_cm": 95})
        with SessionLocal() as session:
            before = session.scalar(select(func.count(PredictionLog.id)))
        counter = REGISTRY.get_sample_value("nutripredict_predictions_total", {"model_version": app.state.bodyfat.version}) or 0
        for _ in range(40):
            assert client.get("/api/v1/coach/summary", headers=headers).status_code == 200
        with SessionLocal() as session:
            assert session.scalar(select(func.count(PredictionLog.id))) == before + 1
        assert REGISTRY.get_sample_value("nutripredict_predictions_total",
                                         {"model_version": app.state.bodyfat.version}) == counter + 1
        # une nouvelle mesure change le profil : elle compte de nouveau
        client.post("/api/v1/me/measurements", headers=headers,
                    json={"day": date.today().isoformat(), "weight_kg": 89, "waist_cm": 94})
        client.get("/api/v1/coach/summary", headers=headers)
        with SessionLocal() as session:
            assert session.scalar(select(func.count(PredictionLog.id))) == before + 2


def test_alerted_counters_exist_at_zero_before_the_first_error():
    # incident du 05/12 (test de la stack Docker) : 8 erreurs LLM entre deux collectes ont fait naître la série
    # directement à 8, increase() y voyait 0 et l'alerte ErreursLLM ne partait jamais
    import httpx

    from app.chatbot import LLMError, llm_error_reason
    from app.monitoring import LLM_ERROR_REASONS
    for reason in LLM_ERROR_REASONS:
        assert REGISTRY.get_sample_value("nutripredict_llm_errors_total", {"reason": reason}) is not None, reason
    assert REGISTRY.get_sample_value("nutripredict_external_api_errors_total", {"service": "open_food_facts"}) is not None
    # même cause, trouvée le 22/12 : le premier garde-fou et la première entrée hors domaine n'apparaissaient pas dans Grafana
    from app.chatbot import GUARDRAIL_ANSWERS
    for kind in (*GUARDRAIL_ANSWERS, "citation_non_verifiee", "sortie_apport_bas"):
        assert REGISTRY.get_sample_value("nutripredict_guardrail_triggers_total", {"kind": kind}) is not None, kind
    assert REGISTRY.get_sample_value("nutripredict_out_of_domain_total", {"feature": "age_hors_18_59"}) is not None
    request = httpx.Request("POST", "http://llm.test")
    assert llm_error_reason(httpx.ConnectError("refus", request=request)) == "connexion"
    assert llm_error_reason(httpx.ReadTimeout("délai", request=request)) == "delai"
    assert llm_error_reason(httpx.HTTPStatusError("402", request=request, response=httpx.Response(402))) == "http"
    assert llm_error_reason(LLMError("vide")) == "reponse_invalide"
    rules = (ROOT / "monitoring" / "alerts.yml").read_text(encoding="utf-8")
    assert "sum(increase(nutripredict_llm_errors_total[10m])) > 5" in rules
