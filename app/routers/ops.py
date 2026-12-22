"""Réception des alertes d'Alertmanager (C20) : journalisation structurée et consultation par un administrateur.

Boucle complète : métrique → règle Prometheus → Alertmanager → ce webhook → journal JSON + compteur.
Le webhook est protégé par un jeton dédié (ALERT_WEBHOOK_TOKEN), distinct des jetons utilisateurs.
"""
from collections import deque
from datetime import UTC, datetime

import structlog
from fastapi import APIRouter, Depends, Header, HTTPException, status
from prometheus_client import Counter

from app.config import get_settings
from app.deps import require_admin
from app.models import User
from app.security import constant_time_in

router = APIRouter(prefix="/api/v1/ops", tags=["Supervision"])
log = structlog.get_logger("alertes")
ALERTS_RECEIVED = Counter("nutripredict_alerts_received_total", "Alertes reçues d'Alertmanager", ["alertname", "status"])
RECENT: deque[dict] = deque(maxlen=50)


@router.post("/alerts", status_code=status.HTTP_202_ACCEPTED, include_in_schema=False)
def receive_alerts(payload: dict, authorization: str | None = Header(default=None)):
    token = get_settings().alert_webhook_token
    if not token or not authorization or not constant_time_in(authorization.removeprefix("Bearer ").strip(), {token}):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "jeton du webhook invalide", {"WWW-Authenticate": "Bearer"})
    for alert in payload.get("alerts", [])[:100]:
        labels, annotations = alert.get("labels", {}), alert.get("annotations", {})
        entry = {"recue_le": datetime.now(UTC).isoformat(timespec="seconds"), "statut": alert.get("status", "firing"),
                 "alerte": labels.get("alertname", "inconnue"), "gravite": labels.get("severity", "info"),
                 "resume": annotations.get("summary", ""), "debut": alert.get("startsAt")}
        RECENT.appendleft(entry)
        ALERTS_RECEIVED.labels(entry["alerte"], entry["statut"]).inc()
        log.warning("alerte", **entry)
    return {"recues": len(payload.get("alerts", []))}


@router.get("/alerts", summary="Dernières alertes reçues (administrateurs)")
def list_alerts(admin: User = Depends(require_admin)):
    return list(RECENT)
