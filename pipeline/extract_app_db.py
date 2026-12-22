"""Extraction depuis la base de données de l'application (C1 « BDD », C2 requêtes SQL).

Exporte, pseudonymisés, les apports quotidiens et les entrées du modèle en production.
Ces exports servent à suivre la dérive des données (C11) et à préparer un futur réentraînement.
Les identifiants utilisateurs sont remplacés par un hachage salé : l'export ne permet pas
de revenir à un compte sans le sel, conservé hors du dépôt (variable EXPORT_SALT).

Lancement : python -m pipeline.extract_app_db --since 2026-11-01
"""
import argparse
import hashlib
import os
import sys
from datetime import date, timedelta

import pandas as pd
from sqlalchemy import text

from app.db import engine
from pipeline.common import RAW, get_logger

log = get_logger("extract_app_db")

# Apports par utilisateur et par jour.
# - La jointure sur utilisateur ne garde que des comptes existants (la clé étrangère le garantit déjà).
# - Le filtre porte sur la date seule : il s'appuie sur l'index ix_entree_journal_day. L'index composite (user_id, day),
#   qui commence par le compte, sert les écrans de l'application, pas cette extraction.
# - L'agrégation est faite par le SGBD : seules les lignes agrégées transitent vers Python.
DAILY_INTAKE = text("""
    SELECT j.user_id                AS user_id,
           j.day                    AS day,
           COUNT(*)                 AS n_entrees,
           ROUND(SUM(j.kcal))       AS kcal,
           ROUND(SUM(j.protein_g))  AS proteines_g,
           ROUND(SUM(j.carbs_g))    AS glucides_g,
           ROUND(SUM(j.fat_g))      AS lipides_g
    FROM entree_journal AS j
    JOIN utilisateur AS u ON u.id = j.user_id
    WHERE j.day >= :since
    GROUP BY j.user_id, j.day
    HAVING SUM(j.kcal) > 0
    ORDER BY j.user_id, j.day
""")

# Entrées du modèle en production, déjà anonymes (aucun identifiant dans journal_prediction).
PREDICTION_INPUTS = text("""
    SELECT created_at, model_version, sex, age, weight_kg, height_cm, waist_cm, body_fat_pct, latency_ms
    FROM journal_prediction
    WHERE created_at >= :since
    ORDER BY created_at
""")


def pseudonymize(user_id: int, salt: str) -> str:
    return hashlib.sha256(f"{salt}:{user_id}".encode()).hexdigest()[:16]


def extract(since: date, salt: str) -> dict[str, pd.DataFrame]:
    with engine.connect() as connection:
        intake = pd.read_sql(DAILY_INTAKE, connection, params={"since": since})
        predictions = pd.read_sql(PREDICTION_INPUTS, connection, params={"since": since})
    intake["user_id"] = intake["user_id"].map(lambda uid: pseudonymize(uid, salt))
    return {"apports_quotidiens": intake, "entrees_modele": predictions}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--since", type=date.fromisoformat, default=date.today() - timedelta(days=90))
    args = parser.parse_args()
    salt = os.getenv("EXPORT_SALT")
    if not salt:
        log.error("EXPORT_SALT doit être défini pour pseudonymiser l'export")
        return 1
    try:
        exports = extract(args.since, salt)
    except Exception as exc:
        log.error("extraction de la base échouée : %s", exc)
        return 1
    for name, frame in exports.items():
        path = RAW / f"app_{name}.parquet"
        frame.to_parquet(path, index=False)
        log.info("%s : %d lignes -> %s", name, len(frame), path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
