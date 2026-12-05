"""Procédure de tri RGPD (C4) : suppression automatique des données au-delà de leur durée de conservation.

Exécutée à chaque démarrage de la pile (service init de docker-compose.yml) et après chaque restauration
(scripts/restauration.sh). Durées définies dans docs/rgpd/registre-des-traitements.md :
- journal des prédictions (anonyme)       : 90 jours
- métadonnées des échanges avec le chatbot : 12 mois
- jetons de renouvellement expirés ou révoqués : dès expiration
- comptes inactifs                         : 24 mois sans connexion (données de santé supprimées en cascade)

Lancement : python -m pipeline.purge [--dry-run]
"""
import argparse
import sys
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.db import engine
from app.models import ChatEvent, PredictionLog, RefreshToken, User
from pipeline.common import get_logger

log = get_logger("purge")

RETENTION = {"predictions": timedelta(days=90), "chat": timedelta(days=365), "comptes": timedelta(days=730)}


def purge(session: Session, now: datetime, dry_run: bool = False) -> dict:
    counts = {
        "predictions": delete(PredictionLog).where(PredictionLog.created_at < now - RETENTION["predictions"]),
        "evenements_chat": delete(ChatEvent).where(ChatEvent.created_at < now - RETENTION["chat"]),
        "jetons": delete(RefreshToken).where(or_(RefreshToken.revoked, RefreshToken.expires_at < now)),
    }
    result = {}
    for name, statement in counts.items():
        result[name] = 0 if dry_run else session.execute(statement).rowcount
    # Comptes : passage par l'ORM pour déclencher la suppression en cascade (profil, mesures, journal).
    inactive = session.scalars(select(User).where(User.last_seen_at < now - RETENTION["comptes"])).all()
    result["comptes_inactifs"] = len(inactive)
    if not dry_run:
        for user in inactive:
            session.delete(user)
        session.commit()
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="compter sans supprimer")
    args = parser.parse_args()
    with Session(engine) as session:
        result = purge(session, datetime.now(UTC), dry_run=args.dry_run)
    log.info("purge %s: %s", "(simulation) " if args.dry_run else "", result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
