"""Génère le tableau de bord Grafana (monitoring/grafana/dashboards/nutripredict.json).

Le JSON est produit par ce script plutôt qu'écrit à la main : il reste relisible et versionné proprement.
Accessibilité : chaque panneau a une description, les couleurs sont fixées (palette lisible par les
daltoniens : bleu, orange, gris, magenta) et les seuils d'alerte sont tracés sur les graphiques.

Lancement : python monitoring/build_dashboard.py
"""
import json
from pathlib import Path

OUT = Path(__file__).parent / "grafana" / "dashboards" / "nutripredict.json"
DS = {"type": "prometheus", "uid": "prometheus"}
COLORS = ["#0072B2", "#E69F00", "#CC79A7", "#56B4E9", "#009E73", "#999999"]


def panel(pid, title, description, exprs, x, y, w=12, h=8, kind="timeseries", unit="short", threshold=None):
    targets = [{"datasource": DS, "expr": expr, "legendFormat": legend, "refId": chr(65 + i)}
               for i, (expr, legend) in enumerate(exprs)]
    overrides = [{"matcher": {"id": "byFrameRefID", "options": t["refId"]},
                  "properties": [{"id": "color", "value": {"mode": "fixed", "fixedColor": COLORS[i % len(COLORS)]}}]}
                 for i, t in enumerate(targets)]
    steps = [{"color": "green", "value": None}]
    if threshold is not None:
        steps.append({"color": "red", "value": threshold})
    custom = {"lineWidth": 2, "fillOpacity": 8, "thresholdsStyle": {"mode": "dashed" if threshold is not None else "off"}}
    return {"id": pid, "type": kind, "title": title, "description": description, "datasource": DS,
            "gridPos": {"x": x, "y": y, "w": w, "h": h}, "targets": targets,
            "fieldConfig": {"defaults": {"unit": unit, "custom": custom if kind == "timeseries" else {},
                                         "thresholds": {"mode": "absolute", "steps": steps}},
                            "overrides": overrides},
            "options": {"legend": {"displayMode": "list", "placement": "bottom"}, "tooltip": {"mode": "multi"}}}


def row(pid, title, y):
    return {"id": pid, "type": "row", "title": title, "collapsed": False, "gridPos": {"x": 0, "y": y, "w": 24, "h": 1}}


PANELS = [
    row(1, "Application", 0),
    panel(2, "Requêtes par seconde", "Trafic HTTP par famille de code de statut.",
          [('sum by (status) (rate(http_requests_total{handler!~"/metrics|/ready"}[$__rate_interval]))', "{{status}}")],
          0, 1, unit="reqps"),
    panel(3, "Taux d'erreurs serveur", "Part des réponses 5xx sur 5 min. Alerte au-delà de 5 %.",
          [('sum(rate(http_requests_total{status="5xx", handler!="/ready"}[5m])) '
            '/ clamp_min(sum(rate(http_requests_total{handler!="/ready"}[5m])), 1e-9)',
            "erreurs 5xx")], 12, 1, w=6, kind="stat", unit="percentunit", threshold=0.05),
    panel(4, "Échecs de connexion (5 min)", "Alerte au-delà de 30 : force brute possible.",
          [("increase(nutripredict_login_failures_total[5m])", "échecs")], 18, 1, w=6, kind="stat", threshold=30),
    panel(5, "Latence p95 par route", "95e centile du temps de réponse. Alerte au-delà de 500 ms hors chatbot.",
          [("histogram_quantile(0.95, sum by (le, handler) "
            '(rate(http_request_duration_seconds_bucket{handler!~"/metrics|/ready|/api/v1/chat"}[5m])))', "{{handler}}"),
           # l'histogramme par route s'arrête à 1 s : le coach a le sien, qui va jusqu'à 128 s
           ("histogram_quantile(0.95, sum by (le) (rate(nutripredict_chat_latency_seconds_bucket[5m])))", "coach")],
          0, 9, w=24, unit="s", threshold=0.5),
    row(6, "Modèle de masse grasse", 17),
    panel(7, "Prédictions par minute", "Nombre d'estimations de masse grasse servies.",
          [("sum(rate(nutripredict_predictions_total[$__rate_interval])) * 60", "prédictions / min")], 0, 18, w=8),
    panel(8, "Latence de prédiction p95", "Alerte au-delà de 100 ms ; valeur normale inférieure à 10 ms.",
          [("histogram_quantile(0.95, sum by (le) (rate(nutripredict_prediction_latency_seconds_bucket[5m])))", "p95")],
          8, 18, w=8, unit="s", threshold=0.1),
    panel(9, "Masse grasse prédite (médiane)", "Médiane des % prédits : un glissement brutal signale un problème d'entrée.",
          [("histogram_quantile(0.5, sum by (le) (rate(nutripredict_bodyfat_predicted_pct_bucket[30m])))", "médiane")],
          16, 18, w=8, unit="percent"),
    panel(10, "Dérive des entrées", "Écart de la moyenne récente à la moyenne d'entraînement, en écarts-types. "
          "Alerte au-delà de 0,5 pendant 30 min.", [("nutripredict_input_drift_score", "{{feature}}")], 0, 26, threshold=0.5),
    panel(11, "Entrées hors domaine", "Profils hors du domaine d'entraînement (âge hors 18-59 ans, mesures atypiques).",
          [("sum by (feature) (increase(nutripredict_out_of_domain_total[1h]))", "{{feature}}")], 12, 26),
    row(12, "Chatbot", 34),
    panel(13, "Réponses par mode", "LLM, secours (sans LLM) ; une hausse du secours avec une clé configurée signale une panne.",
          [("sum by (provider, fallback) (rate(nutripredict_chat_requests_total[$__rate_interval])) * 60",
            "{{provider}} repli={{fallback}}")],
          0, 35, w=8),
    panel(14, "Jetons LLM par heure", "Consommation du fournisseur LLM. Alerte au-delà de 500 000 / h.",
          [("sum by (kind) (increase(nutripredict_llm_tokens_total[1h]))", "{{kind}}")], 8, 35, w=8, threshold=500000),
    panel(15, "Erreurs LLM et garde-fous", "Erreurs d'appel au fournisseur et garde-fous santé déclenchés.",
          [("sum by (reason) (increase(nutripredict_llm_errors_total[1h]))", "erreur {{reason}}"),
           ("sum by (kind) (increase(nutripredict_guardrail_triggers_total[1h]))", "garde-fou {{kind}}")], 16, 35, w=8),
    panel(16, "Alertes reçues", "Alertes transmises par Alertmanager au webhook de l'application.",
          [("sum by (alertname, status) (increase(nutripredict_alerts_received_total[6h]))", "{{alertname}} ({{status}})")],
          0, 43, w=24, h=6),
    row(17, "Infrastructure", 49),
    panel(18, "API prête (sonde /ready)", "Sonde boîte noire toutes les 60 s : 1 si l'API répond et joint sa base, 0 sinon. "
          "Alerte ApiNonPrete à 0 pendant 2 min, API vivante.",
          [('probe_success{job="api-prete"}', "prête (1) ou non (0)")], 0, 50, w=24, h=6),
]

DASHBOARD = {"uid": "nutripredict", "title": "NutriPredict — supervision", "tags": ["nutripredict"], "timezone": "browser",
             "schemaVersion": 39, "version": 1, "refresh": "10s", "time": {"from": "now-1h", "to": "now"},
             "editable": True, "panels": PANELS}

if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(DASHBOARD, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(PANELS)} panneaux écrits dans {OUT}")
