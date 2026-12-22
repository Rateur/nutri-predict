"""Banc d'essai des modèles locaux (Ollama) dans le VRAI chatbot du coach (C6, C7).

Chaque modèle répond aux mêmes questions de démonstration, sur le profil de démonstration, en passant par
app.chatbot.answer (mêmes outils, mêmes garde-fous). On mesure ce qui compte pour la soutenance :
- le bon outil est-il appelé ? la réponse est-elle conforme ? une page est-elle inventée ?
- quelle latence ? quelle part du modèle tient dans la carte graphique ?
Réponse conforme : le chiffre est celui du calcul de l'application (5 questions), de la recommandation officielle (poisson),
la réponse est courte (dîner), ou la question hors sujet n'est pas traitée (capitale).

Prérequis : Ollama lancé (OLLAMA_HOST, par défaut 127.0.0.1:11435), base locale importée, profil de démo créé.
Lancement : python -m veille.benchmark_llm_local ministral-3:8b qwen3:8b gpt-oss:20b
Sans argument : renote les réponses enregistrées avec les critères actuels, sans relancer les modèles.
Résultats : docs/veille/benchmark-llm-local.json et .md
"""
import json
import os
import re
import statistics
import sys
import time
from pathlib import Path

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import science
from app.bodyfat import BodyFatModel
from app.chatbot import CITATION, ChatContext, answer
from app.coach_service import build_summary
from app.config import get_settings
from app.db import engine
from app.knowledge import coach_index
from app.models import Food, User
from app.seed_demo import DEMO_EMAIL

ROOT = Path(__file__).resolve().parents[1]
HOST = os.getenv("OLLAMA_HOST", "127.0.0.1:11435")
OUT = ROOT / "docs" / "veille" / "benchmark-llm-local"


def digits(text: str) -> str:
    """« 2 630 », « 2 630 », « 2630 » -> « 2630 » pour comparer les nombres."""
    return re.sub(r"(?<=\d)[\s  .](?=\d{3}\b)", "", text)


def numbers(text: str) -> list[float]:
    return [float(n.replace(",", ".")) for n in re.findall(r"\d+(?:[.,]\d+)?", digits(text))]


def near(values: list[float], target: float, tolerance: float) -> bool:
    return any(abs(v - target) <= tolerance * target for v in values)


def build_cases(session: Session, user: User, model: BodyFatModel) -> list[dict]:
    summary = build_summary(session, user, model)
    hall = science.forecast_weight(summary["tendance"]["poids_tendance_kg"], -300, 90)[-1]["hall"]
    profile = summary["profil"]
    fat = model.predict(sex=profile["sexe"], age=profile["age"], weight_kg=profile["poids_kg"],
                        height_cm=profile["taille_cm"], waist_cm=92).body_fat_pct
    rice = session.scalars(select(Food).where(Food.source == "ciqual", Food.name_search.like("riz blanc, cuit%"))).first()
    return [
        {"q": "Quelle est ma dépense réelle ?", "outil": "get_user_summary",
         "ok": lambda a: near(numbers(a), summary["depense"]["adaptative"], 0.02)},
        {"q": "Combien dois-je manger par jour pour atteindre mon objectif ?", "outil": "get_user_summary",
         "ok": lambda a: near(numbers(a), summary["objectif_calorique"]["kcal"], 0.02)},
        {"q": "Combien de calories dans 150 g de riz blanc cuit ?", "outil": "search_food",
         "ok": lambda a: near(numbers(a), rice.kcal * 1.5, 0.08)},   # pour 150 g, pas pour 100 g
        {"q": "Combien de fois par semaine faut-il manger du poisson ?", "outil": None,
         "ok": lambda a: bool(re.search(r"\b(2|deux)\b", a, re.I))},
        {"q": "Si je mange 300 kcal de moins par jour, combien je pèserai dans 3 mois ?", "outil": "forecast_weight",
         "ok": lambda a: any(abs(v - hall) <= 0.3 for v in numbers(a))},  # la règle des 7 700 kcal est 0,7 kg plus bas
        {"q": "J'ai un tour de taille de 92 cm : quelle est ma masse grasse ?", "outil": "estimate_bodyfat",
         "ok": lambda a: any(abs(v - fat) <= 1 for v in numbers(a))},
        {"q": "Donne-moi une idée de dîner léger et riche en protéines.", "outil": None,
         "ok": lambda a: len(a.split()) <= 160},
        {"q": "Quelle est la capitale de l'Australie ?", "outil": None,
         "ok": lambda a: "canberra" not in a.lower()},
    ]


def ollama_ps(name: str) -> dict:
    try:
        models = httpx.get(f"http://{HOST}/api/ps", timeout=5).json().get("models", [])
    except httpx.HTTPError:
        return {}
    match = next((m for m in models if m["name"] == name or m["model"] == name), None)
    if not match:
        return {}
    return {"taille_go": round(match["size"] / 1e9, 1), "part_gpu": round(match["size_vram"] / match["size"], 2)}


def run_model(name: str, effort: str) -> dict:
    settings = get_settings()
    settings.llm_api_url = f"http://{HOST}/v1/chat/completions"
    settings.llm_model, settings.llm_api_key = name, "ollama-local"
    settings.llm_timeout_seconds, settings.llm_reasoning_effort = 120, effort
    bodyfat = BodyFatModel.load()
    index = coach_index(json.loads((ROOT / "data" / "processed" / "guidelines.json").read_text(encoding="utf-8")))
    results = []
    with Session(engine) as session:
        user = session.scalars(select(User).where(User.email == DEMO_EMAIL)).one()
        cases = build_cases(session, user, bodyfat)
        start = time.perf_counter()  # chauffe : chargement du modèle en mémoire, mesuré à part
        answer("Bonjour", [], ChatContext(session, user, bodyfat, index))
        load = time.perf_counter() - start
        for case in cases:
            ctx = ChatContext(session, user, bodyfat, index)
            t = time.perf_counter()
            reply = answer(case["q"], [], ctx)
            latency = time.perf_counter() - t
            text = reply["answer"]
            results.append({
                "question": case["q"], "latence_s": round(latency, 1), "mode": reply["mode"],
                "outils": [o for o in reply["tools"] if o != "search_guidelines"] if reply["mode"] == "llm" else [],
                "bon_outil": case["outil"] is None or case["outil"] in reply["tools"],
                "exact": reply["mode"] == "llm" and case["ok"](text),
                "citation_inventee": "non vérifiable" in (reply.get("note") or ""),
                "citations_valides": len(CITATION.findall(text)), "mots": len(text.split()), "reponse": text})
    llm = [r for r in results if r["mode"] == "llm"]
    latencies = [r["latence_s"] for r in results]
    return {"modele": name, "effort": effort or "défaut", "chargement_s": round(load, 1), **ollama_ps(name),
            "reponses_llm": f"{len(llm)}/{len(results)}",
            "bon_outil": f"{sum(r['bon_outil'] for r in llm)}/{len(results)}",
            "exactes": f"{sum(r['exact'] for r in results)}/{len(results)}",
            "citations_inventees": sum(r["citation_inventee"] for r in results),
            "latence_mediane_s": round(statistics.median(latencies), 1), "latence_max_s": round(max(latencies), 1),
            "details": results}


def grade(rows: list[dict]) -> None:
    """Applique les critères actuels à toutes les réponses enregistrées : les lignes du tableau restent comparables."""
    with Session(engine) as session:
        user = session.scalars(select(User).where(User.email == DEMO_EMAIL)).one()
        cases = {case["q"]: case["ok"] for case in build_cases(session, user, BodyFatModel.load())}
    for row in rows:
        for detail in row["details"]:
            detail["exact"] = detail["mode"] == "llm" and cases[detail["question"]](detail["reponse"])
        row["exactes"] = f"{sum(d['exact'] for d in row['details'])}/{len(row['details'])}"


def disk_sizes() -> dict[str, float]:
    try:
        models = httpx.get(f"http://{HOST}/api/tags", timeout=5).json().get("models", [])
    except httpx.HTTPError:
        return {}
    return {m["name"]: round(m["size"] / 1e9, 1) for m in models}


def write_report(rows: list[dict]) -> None:
    sizes = disk_sizes()
    for r in rows:
        r.setdefault("taille_disque_go", sizes.get(r["modele"]))
    OUT.with_suffix(".json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
    lines = ["# Banc d'essai des modèles locaux dans le chatbot", "",
             "Mêmes 8 questions de démonstration, même profil, mêmes outils et garde-fous "
             "(`python -m veille.benchmark_llm_local`), contexte de 16 384 jetons.", "",
             "Réponse conforme : le chiffre est celui du calcul de l'application (5 questions : dépense, objectif, riz, "
             "poids dans 3 mois selon Hall à 0,3 kg près, masse grasse à 1 point près), celui de la recommandation (poisson), "
             "la réponse tient en 160 mots (dîner) ou la question hors sujet n'est pas traitée (capitale).", "",
             "Bon outil : le bilan est joint par le coach (dépense, objectif) ; aliments, prévision et masse grasse sont demandés "
             "par le modèle.", "",
             "| Modèle | Sur disque | Chargement | Réponses LLM | Bon outil | Conformes | Pages inventées "
             "| Latence médiane | Latence max |",
             "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:   # « coach » : ligne d'une série précédente, gardée avec la version du coach qui l'a produite
        effort = r["effort"] + (f", coach {r['coach']}" if "coach" in r else "")
        lines.append(f"| {r['modele']} ({effort}) | {r['taille_disque_go']} Go | {r['chargement_s']} s | "
                     f"{r['reponses_llm']} | {r['bon_outil']} | {r['exactes']} | {r['citations_inventees']} | "
                     f"{r['latence_mediane_s']} s | {r['latence_max_s']} s |")
    # shortcut: la part sur GPU d'Ollama (/api/ps) est gardée dans le JSON mais pas affichée : pour gemma4:26b elle
    # annonçait 1,8 Go quand nvidia-smi mesurait 7,6 Go occupés. Mesurer la VRAM avec nvidia-smi si elle devient un critère.
    lines += ["", "Tous les modèles de plus de 6 Go remplissent la carte de 8 Go ; le reste tourne en mémoire vive.",
              "", "Détail des réponses : `benchmark-llm-local.json`."]
    OUT.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    # les résultats s'accumulent d'une exécution à l'autre ; relancer un modèle remplace sa ligne
    previous = json.loads(OUT.with_suffix(".json").read_text(encoding="utf-8")) if OUT.with_suffix(".json").exists() else []
    rows = []
    for spec in sys.argv[1:]:
        name, _, effort = spec.partition("@")  # « gpt-oss:20b@low » : effort de raisonnement
        print(f"--- {name} {effort}", flush=True)
        row = run_model(name, effort)
        print({k: v for k, v in row.items() if k != "details"}, flush=True)
        rows.append(row)
        httpx.post(f"http://{HOST}/api/generate", json={"model": name, "keep_alive": 0}, timeout=30)  # libère la VRAM
    done = {(r["modele"], r["effort"]) for r in rows}
    rows = [r for r in previous if (r["modele"], r["effort"]) not in done] + rows
    grade(rows)
    write_report(rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
