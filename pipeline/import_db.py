"""Création de la base et import du référentiel d'aliments (C4).

Idempotent : relancer le script met à jour les aliments existants et ajoute les nouveaux,
sans doublon (contrainte d'unicité source + source_id) ni perte des journaux utilisateurs.

Lancement : python -m pipeline.import_db            (base définie par DATABASE_URL)
"""
import sys

import pandas as pd
from sqlalchemy import insert, or_, select, update
from sqlalchemy.orm import Session

from app.db import engine, init_db
from app.models import Food, search_key
from pipeline.common import PROCESSED, get_logger

log = get_logger("import_db")
COLUMNS = ["source", "source_id", "name", "brand", "group", "kcal", "protein_g", "carbs_g", "fat_g",
           "sugars_g", "fiber_g", "sat_fat_g", "salt_g", "nutriscore"]


def import_foods(session: Session, frame: pd.DataFrame) -> dict:
    rows = []
    for record in frame[COLUMNS].to_dict(orient="records"):
        clean = {k: (None if pd.isna(v) else v) for k, v in record.items()}
        clean["name"] = clean["name"][:300]
        clean["brand"] = clean["brand"][:200] if clean["brand"] else None
        clean["group"] = (clean["group"] or "non classé")[:120]
        clean["name_search"] = search_key(f"{clean['name']} {clean['brand'] or ''}")
        rows.append(clean)
    existing = {(s, sid): i for i, s, sid in session.execute(select(Food.id, Food.source, Food.source_id))}
    new = [r for r in rows if (r["source"], r["source_id"]) not in existing]
    changed = [{"id": existing[(r["source"], r["source_id"])], **r} for r in rows
               if (r["source"], r["source_id"]) in existing]
    if new:
        session.execute(insert(Food), new)
    if changed:
        session.execute(update(Food), changed)
    # Produits ajoutés par code-barres, hors du référentiel : leur clé d'avant la 2.4.0 gardait « œ », introuvable ensuite.
    for food in session.scalars(select(Food).where(or_(Food.name_search.like("%œ%"), Food.name_search.like("%æ%")))):
        food.name_search = search_key(food.name_search)
    session.commit()
    return {"ajoutes": len(new), "mis_a_jour": len(changed)}


def main() -> int:
    try:
        init_db()
        frame = pd.read_parquet(PROCESSED / "foods.parquet")
        with Session(engine) as session:
            result = import_foods(session, frame)
    except Exception as exc:
        log.error("import échoué : %s", exc)
        return 1
    log.info("aliments importés : %s", result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
