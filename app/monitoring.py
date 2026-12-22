"""Métriques Prometheus métier (C11, C20) et suivi de dérive des entrées du modèle.

Les métriques techniques HTTP (requêtes, latence, codes) sont ajoutées par prometheus-fastapi-instrumentator.
Seuils d'alerte : monitoring/alerts.yml, justifiés dans docs/monitoring.md.
"""
from collections import deque

from prometheus_client import Counter, Gauge, Histogram

PREDICTIONS = Counter("nutripredict_predictions_total", "Prédictions du modèle de masse grasse", ["model_version"])
PREDICTION_LATENCY = Histogram("nutripredict_prediction_latency_seconds", "Durée d'une prédiction du modèle",
                               buckets=(0.001, 0.0025, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5))
PREDICTED_BODYFAT = Histogram("nutripredict_bodyfat_predicted_pct", "Distribution des % de masse grasse prédits",
                              buckets=(10, 15, 20, 25, 30, 35, 40, 45, 50, 55))
INPUT_DRIFT = Gauge("nutripredict_input_drift_score",
                    "Écart de la moyenne récente d'une entrée à la moyenne d'entraînement, en écarts-types", ["feature"])
OUT_OF_DOMAIN = Counter("nutripredict_out_of_domain_total", "Entrées hors du domaine d'entraînement", ["feature"])
CHAT_REQUESTS = Counter("nutripredict_chat_requests_total", "Messages traités par le chatbot", ["provider", "fallback"])
CHAT_LATENCY = Histogram("nutripredict_chat_latency_seconds", "Temps de réponse du chatbot",
                         buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 4, 8, 16, 32, 64, 128))
LLM_TOKENS = Counter("nutripredict_llm_tokens_total", "Jetons consommés auprès du LLM", ["kind"])
LLM_ERRORS = Counter("nutripredict_llm_errors_total", "Erreurs d'appel au LLM", ["reason"])
GUARDRAILS = Counter("nutripredict_guardrail_triggers_total", "Garde-fous santé déclenchés", ["kind"])
EXTERNAL_ERRORS = Counter("nutripredict_external_api_errors_total", "Erreurs des services externes", ["service"])
LOGIN_FAILURES = Counter("nutripredict_login_failures_total", "Échecs de connexion")

# Raisons bornées (pas le nom de l'exception) et séries créées à 0 dès le démarrage. Sans cela, une rafale d'erreurs
# entre deux collectes fait naître la série directement à N : increase() y voit 0 et l'alerte ne part jamais
# (incident du 05/12, docs/incidents/2026-12-05-alerte-llm-muette.md).
LLM_ERROR_REASONS = ("connexion", "delai", "http", "reponse_invalide")
for _reason in LLM_ERROR_REASONS:
    LLM_ERRORS.labels(_reason)
EXTERNAL_ERRORS.labels("open_food_facts")
NUMERIC_INPUTS = ("age", "weight_kg", "height_cm", "waist_cm")
GUARDRAIL_KINDS = ("trouble_alimentaire", "grossesse", "mineur", "pathologie", "antecedent_trouble_alimentaire",
                   "objectif_extreme", "citation_non_verifiee", "sortie_apport_bas")
for _metric, _labels in ((GUARDRAILS, GUARDRAIL_KINDS), (LLM_TOKENS, ("prompt", "completion")),
                         (OUT_OF_DOMAIN, (*NUMERIC_INPUTS, "age_hors_18_59"))):
    for _label in _labels:
        _metric.labels(_label)


class DriftMonitor:
    """Compare une fenêtre glissante des entrées reçues à la distribution d'entraînement (fiche du modèle).

    Score = |moyenne récente − moyenne d'entraînement| / écart-type d'entraînement.
    Au-delà de 0,5 écart-type pendant 30 min, l'alerte DeriveDesEntrees se déclenche (monitoring/alerts.yml).
    """
    MIN_SAMPLES = 30

    def __init__(self, reference: dict, window: int = 200):
        self.reference = reference
        self.values = {feature: deque(maxlen=window) for feature in (*NUMERIC_INPUTS, "sex")}

    def observe(self, inputs: dict) -> dict[str, float]:
        scores = {}
        for feature in NUMERIC_INPUTS:
            value, ref = float(inputs[feature]), self.reference[feature]
            if value < ref["p05"] - ref["std"] or value > ref["p95"] + ref["std"]:
                OUT_OF_DOMAIN.labels(feature).inc()
            self.values[feature].append(value)
        if inputs["age"] > 59:  # le modèle a été entraîné sur les 18-59 ans
            OUT_OF_DOMAIN.labels("age_hors_18_59").inc()
        self.values["sex"].append(1.0 if inputs["sex"] == "F" else 0.0)
        if len(self.values["sex"]) < self.MIN_SAMPLES:
            return scores
        for feature in NUMERIC_INPUTS:
            window = self.values[feature]
            ref = self.reference[feature]
            scores[feature] = abs(sum(window) / len(window) - ref["mean"]) / ref["std"]
        share = self.reference["part_femmes"]
        scores["sex"] = abs(sum(self.values["sex"]) / len(self.values["sex"]) - share) / (share * (1 - share)) ** 0.5
        for feature, score in scores.items():
            INPUT_DRIFT.labels(feature).set(round(score, 3))
        return scores
