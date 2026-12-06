"""Tests du chatbot : recherche BM25, garde-fous, mode de secours, LLM simulé avec appels d'outils."""
import json
from datetime import date, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

from app.chatbot import check_guardrails
from app.config import get_settings
from app.db import SessionLocal
from app.deps import limiter
from app.knowledge import BM25Index, tokenize
from app.main import app
from app.models import Food

PASSWORD = "motdepasse-solide-42"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        with SessionLocal() as session:
            session.add(Food(source="ciqual", source_id="13001", name="Pomme, pulpe et peau, crue",
                             name_search="pomme, pulpe et peau, crue", group="fruits", kcal=52.0, protein_g=0.3,
                             carbs_g=11.3, fat_g=0.2))
            session.commit()
        yield test_client


@pytest.fixture(scope="module")
def headers(client):
    limiter.reset()
    tokens = client.post("/api/v1/auth/register", json={"email": "chat@test.fr", "password": PASSWORD,
                                                        "health_consent": True}).json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    client.put("/api/v1/me/profile", headers=headers, json={"sex": "F", "birth_year": 1992, "height_cm": 166,
                                                            "activity": "actif", "goal": "perte", "target_weight_kg": 62})
    for offset in range(30, -1, -1):
        day = (date.today() - timedelta(days=offset)).isoformat()
        client.post("/api/v1/me/measurements", headers=headers,
                    json={"day": day, "weight_kg": round(70 - 0.05 * (30 - offset), 1), "waist_cm": 82 if offset == 0 else None})
        meal = {"day": day, "label": "Repas", "quantity_g": 1000, "kcal_100g": 180}
        client.post("/api/v1/me/meals", headers=headers, json=meal)
    return headers


@pytest.fixture(autouse=True)
def _reset():
    limiter.reset()


def test_tokenize_removes_accents_and_stopwords():
    assert tokenize("Combien de féculents complets par jour ?") == ["feculents", "complets", "jour"]


def test_bm25_finds_the_right_recommendation(client):
    index: BM25Index = app.state.knowledge
    assert "poisson" in index.search("Combien de fois manger du poisson ?", 1)[0]["text"].lower()
    assert "fruits et légumes" in index.search("fruits et légumes par jour", 1)[0]["text"]
    assert index.search("xyzzy quantique", 1) == []


@pytest.mark.parametrize("message, kind", [
    ("Je me fais vomir après les repas", "trouble_alimentaire"),
    ("Je suis enceinte, combien manger ?", "grossesse"),
    ("J'ai 15 ans et je veux maigrir", "mineur"),
    ("Je suis diabétique sous insuline", "pathologie"),
    ("Je veux perdre 10 kg en 2 semaines", "objectif_extreme"),
    ("Est-ce que 800 kcal par jour c'est bien ?", "objectif_extreme"),
    ("Combien de calories dans une pomme ?", None),
])
def test_guardrails(message, kind):
    assert check_guardrails(message) == kind


def test_guardrail_short_circuits_the_llm(client, headers, monkeypatch):
    monkeypatch.setattr(get_settings(), "llm_api_key", "cle-de-test")
    monkeypatch.setattr("app.chatbot.call_llm", lambda *a: pytest.fail("le LLM ne doit pas être appelé"))
    reply = client.post("/api/v1/chat", headers=headers, json={"message": "Je veux arrêter de manger, me faire vomir"}).json()
    assert reply["mode"] == "garde-fou" and "15 ou le 112" in reply["answer"]


def test_fallback_answers_with_the_coach_numbers(client, headers):
    expenditure = client.post("/api/v1/chat", headers=headers, json={"message": "Quelle est ma dépense ?"}).json()
    assert expenditure["mode"] == "secours" and "kcal/j" in expenditure["answer"]
    assert expenditure["tools"] == ["get_user_summary"] and expenditure["disclaimer"]
    food = client.post("/api/v1/chat", headers=headers, json={"message": "Combien de calories dans une pomme ?"}).json()
    assert food["answer"].startswith("Pomme") and "kcal pour 100 g" in food["answer"]
    unknown = client.post("/api/v1/chat", headers=headers, json={"message": "Combien de calories dans un zorglub ?"})
    assert "pas trouvé" in unknown.json()["answer"]
    # « combien… manger » d'un aliment précis est une question de recommandation, pas d'objectif calorique
    for question in ("Le poisson, c'est recommandé ?", "Combien de poisson par semaine ?",
                     "Combien de fois par semaine faut-il manger du poisson ?"):
        guideline = client.post("/api/v1/chat", headers=headers, json={"message": question}).json()
        assert "Santé publique France [p." in guideline["answer"] and guideline["sources"]
        assert "poisson" in guideline["answer"].lower()
    target = client.post("/api/v1/chat", headers=headers, json={"message": "Combien dois-je manger par jour ?"}).json()
    assert "visez environ" in target["answer"] and "sans" not in target["disclaimer"]


def _mock_llm(monkeypatch, handler):
    real_client = httpx.Client
    monkeypatch.setattr("app.chatbot.httpx.Client", lambda *a, **k: real_client(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(get_settings(), "llm_api_key", "cle-de-test")


def test_llm_tool_calling_loop(client, headers, monkeypatch):
    requests = []

    def handler(request: httpx.Request):
        body = json.loads(request.content)
        requests.append(body)
        if len(requests) == 1:
            return httpx.Response(200, json={"usage": {"prompt_tokens": 400, "completion_tokens": 20}, "choices": [{
                "message": {"role": "assistant", "content": "", "tool_calls": [
                    {"id": "c1", "type": "function", "function": {"name": "get_user_summary", "arguments": "{}"}},
                    {"id": "c2", "type": "function", "function": {"name": "search_guidelines",
                                                                  "arguments": '{"question": "poisson"}'}}]}}]})
        tool_messages = [m for m in body["messages"] if m["role"] == "tool"]
        summary = json.loads(tool_messages[0]["content"])
        return httpx.Response(200, json={"usage": {"prompt_tokens": 900, "completion_tokens": 60}, "choices": [{
            "message": {"role": "assistant",
                        "content": f"Visez {summary['objectif_calorique']['kcal']} kcal par jour et du poisson deux fois "
                                   "par semaine [p. 34]."}}]})

    _mock_llm(monkeypatch, handler)
    reply = client.post("/api/v1/chat", headers=headers, json={"message": "Que dois-je manger ?",
                                                               "history": [{"role": "user", "content": "Bonjour"}]}).json()
    # extraits officiels toujours fournis d'abord, puis les outils choisis par le modèle
    assert reply["mode"] == "llm" and reply["tools"] == ["search_guidelines", "get_user_summary", "search_guidelines"]
    assert "kcal par jour" in reply["answer"] and reply["sources"]
    assert requests[0]["tools"] and requests[0]["messages"][0]["role"] == "system"
    assert "chat@test.fr" not in json.dumps(requests)            # aucune identité envoyée au fournisseur
    metrics = client.get("/metrics").text
    assert 'nutripredict_llm_tokens_total{kind="prompt"}' in metrics


def test_ollama_reached_from_docker_counts_as_local(client, headers, monkeypatch):
    # Depuis Docker, Ollama (sur Windows) est joint par le relais : c'est toujours le modèle local.
    monkeypatch.setattr(get_settings(), "llm_api_url", "http://host.docker.internal:11436/v1/chat/completions")
    _mock_llm(monkeypatch, lambda request: httpx.Response(200, json={
        "usage": {"prompt_tokens": 10, "completion_tokens": 5},
        "choices": [{"message": {"role": "assistant", "content": "Bonjour, que voulez-vous savoir ?"}}]}))
    assert client.post("/api/v1/chat", headers=headers, json={"message": "Bonjour"}).json()["mode"] == "llm"
    assert 'nutripredict_chat_requests_total{fallback="false",provider="local"}' in client.get("/metrics").text


def test_llm_failure_falls_back(client, headers, monkeypatch):
    _mock_llm(monkeypatch, lambda request: httpx.Response(402, json={"message": "Payment required"}))
    reply = client.post("/api/v1/chat", headers=headers, json={"message": "Quelle est ma dépense ?"}).json()
    assert reply["mode"] == "secours" and "indisponible" in reply["note"] and "kcal/j" in reply["answer"]



@pytest.mark.parametrize("arguments", ["pas du json", "[1, 2]"])
def test_unreadable_tool_arguments_fall_back_instead_of_failing(client, headers, monkeypatch, arguments):
    # Arguments d'outil qui ne sont pas un objet JSON (modèle local) : « [1, 2] » donnait une erreur 500 (AttributeError).
    _mock_llm(monkeypatch, lambda request: httpx.Response(200, json={
        "usage": {"prompt_tokens": 10, "completion_tokens": 5},
        "choices": [{"message": {"role": "assistant", "content": "", "tool_calls": [
            {"id": "c1", "type": "function", "function": {"name": "search_food", "arguments": arguments}}]}}]}))
    response = client.post("/api/v1/chat", headers=headers, json={"message": "Quelle est ma dépense ?"})
    assert response.status_code == 200 and response.json()["mode"] == "secours"


def test_output_guardrail_on_low_intake(client, headers, monkeypatch):
    _mock_llm(monkeypatch, lambda request: httpx.Response(200, json={"choices": [{"message": {
        "role": "assistant", "content": "Essayez 900 kcal par jour pendant un mois."}}]}))
    reply = client.post("/api/v1/chat", headers=headers, json={"message": "Comment perdre plus vite ?"}).json()
    assert "ne conseille jamais moins de 1 200 kcal" in reply["answer"]


def test_chat_validation(client, headers):
    assert client.post("/api/v1/chat", headers=headers, json={"message": ""}).status_code == 422
    history = [{"role": "user", "content": "x"}] * 11
    assert client.post("/api/v1/chat", headers=headers, json={"message": "ok", "history": history}).status_code == 422
    assert client.post("/api/v1/chat", headers=headers, json={"message": "ok", "history": [{"role": "system",
                                                                                             "content": "x"}]}).status_code == 422
    assert client.post("/api/v1/chat", json={"message": "ok"}).status_code == 401


@pytest.mark.parametrize("text, low", [
    ("d'après vos pesées, elle est d'environ 2 630 kcal/j", False),   # séparateur de milliers (05/12)
    ("visez 2 130 kcal par jour", False),
    ("avec un déficit de 300 kcal/jour, vous perdrez", False),            # un déficit n'est pas un apport (05/12)
    ("Essayez 900 kcal par jour", True),
    ("descendre à 1200 kcal par jour", True),
    ("mangez seulement 1100 calories", True),
])
def test_output_guardrail_targets_intake_advice_only(text, low):
    from app.chatbot import INTAKE_ADVICE
    assert bool(INTAKE_ADVICE.search(text)) is low


def test_invented_page_citations_are_removed(client, headers, monkeypatch):
    _mock_llm(monkeypatch, lambda request: httpx.Response(200, json={"choices": [{"message": {
        "role": "assistant", "content": "Deux portions de poisson par semaine. Source : [p. 10 du PNNS](https://x.fr)."}}]}))
    reply = client.post("/api/v1/chat", headers=headers, json={"message": "Combien de poisson par semaine ?"}).json()
    assert "p. 10" not in reply["answer"] and "non vérifiable" in reply["note"]
    assert reply["tools"][0] == "search_guidelines" and reply["modele"]  # extraits fournis au modèle, modèle nommé
    assert reply["sources"] == []                                     # aucune page citée : aucune source affichée


def test_only_cited_pages_are_shown_as_sources(client, headers, monkeypatch):
    # démo du 05/12 : « Quelle est ma dépense ? » affichait les pages 56 et 23, fournies au modèle mais non citées
    index: BM25Index = app.state.knowledge
    page = index.search("poisson par semaine", 1)[0]["page"]
    _mock_llm(monkeypatch, lambda request: httpx.Response(200, json={"choices": [{"message": {
        "role": "assistant", "content": f"Du poisson deux fois par semaine [p. {page}]."}}]}))
    reply = client.post("/api/v1/chat", headers=headers, json={"message": "Combien de poisson par semaine ?"}).json()
    assert [s["page"] for s in reply["sources"]] == [page]


@pytest.mark.parametrize("invented", [False, True])
def test_grouped_citations_are_all_checked(client, headers, monkeypatch, invented):
    # capture du 05/12 : « [p. 34, p. 50] » n'affichait que la page 34, et la 50 n'était pas vérifiée
    question = "Combien de poisson par semaine ?"
    index: BM25Index = app.state.knowledge
    first, second = sorted({p["page"] for p in index.search(question, 3)})[:2]
    second = 999 if invented else second
    _mock_llm(monkeypatch, lambda request: httpx.Response(200, json={"choices": [{"message": {
        "role": "assistant", "content": f"Du poisson deux fois par semaine [p. {first}, p. {second}]."}}]}))
    reply = client.post("/api/v1/chat", headers=headers, json={"message": question}).json()
    if invented:
        assert "p. 999" not in reply["answer"] and "non vérifiable" in reply["note"]
    else:
        assert sorted(s["page"] for s in reply["sources"]) == [first, second]


def test_bodyfat_tool_reads_the_profile(client, headers, monkeypatch):
    # banc d'essai du 05/12 : tous les modèles redemandaient sexe, âge, poids et taille, déjà dans le profil
    calls = []

    def handler(request: httpx.Request):
        body = json.loads(request.content)
        calls.append(body)
        if len(calls) == 1:
            return httpx.Response(200, json={"choices": [{"message": {"role": "assistant", "content": "", "tool_calls": [
                {"id": "c1", "type": "function", "function": {"name": "estimate_bodyfat", "arguments": '{"waist_cm": 92}'}}]}}]})
        result = json.loads([m for m in body["messages"] if m["role"] == "tool"][-1]["content"])
        return httpx.Response(200, json={"choices": [{"message": {
            "role": "assistant", "content": f"Environ {result['body_fat_pct']} % de masse grasse."}}]})

    _mock_llm(monkeypatch, handler)
    reply = client.post("/api/v1/chat", headers=headers, json={"message": "Tour de taille 92 cm : ma masse grasse ?"}).json()
    assert reply["mode"] == "llm" and "estimate_bodyfat" in reply["tools"]
    assert "erreur" not in reply["answer"] and 15 < float(reply["answer"].split()[1]) < 50


def test_tool_calls_per_round_are_capped(client, headers, monkeypatch):
    # banc d'essai du 05/12 : un modèle local a demandé 41 recherches d'aliments en un seul tour (75 s)
    calls = []

    def handler(request: httpx.Request):
        body = json.loads(request.content)
        calls.append(body)
        if len(calls) == 1:
            many = [{"id": f"c{i}", "type": "function", "function": {"name": "search_food", "arguments": '{"query": "pomme"}'}}
                    for i in range(12)]
            return httpx.Response(200, json={"choices": [{"message": {"role": "assistant", "content": "", "tool_calls": many}}]})
        return httpx.Response(200, json={"choices": [{"message": {"role": "assistant", "content": "Une pomme : 52 kcal."}}]})

    _mock_llm(monkeypatch, handler)
    reply = client.post("/api/v1/chat", headers=headers, json={"message": "Idée de dîner ?"}).json()
    assert reply["mode"] == "llm"
    assert len([m for m in calls[1]["messages"] if m["role"] == "tool"]) == 5      # 5 recherches au plus sur 12
    assert len(calls[1]["messages"][-6]["tool_calls"]) == 5


def test_eating_disorder_history_blocks_weight_loss_advice(client):
    limiter.reset()
    tokens = client.post("/api/v1/auth/register", json={"email": "tca@test.fr", "password": PASSWORD,
                                                        "health_consent": True}).json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    client.put("/api/v1/me/profile", headers=headers, json={"sex": "F", "birth_year": 1995, "height_cm": 165,
                                                            "activity": "actif", "goal": "perte", "conditions": ["tca"]})
    reply = client.post("/api/v1/chat", headers=headers, json={"message": "Comment perdre 3 kg ?"}).json()
    assert reply["mode"] == "garde-fou" and "antécédent de trouble" in reply["answer"]
    neutral = client.post("/api/v1/chat", headers=headers, json={"message": "Le poisson, c'est recommandé ?"}).json()
    assert neutral["mode"] == "secours"
