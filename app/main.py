"""Point d'entrée de l'application NutriPredict (API + interface web).

Lancement : uvicorn app.main:app --reload     Documentation OpenAPI : /docs
"""
import json
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

import pandas as pd
import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from prometheus_fastapi_instrumentator import Instrumentator
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from sqlalchemy import text
from structlog.tracebacks import ExceptionDictTransformer

from app.bodyfat import BodyFatModel
from app.config import get_settings
from app.db import SessionLocal, init_db
from app.deps import limiter
from app.knowledge import ADVICE_PAGES, BM25Index
from app.monitoring import DriftMonitor
from app.routers import auth, chat, coach, data, foods, me, ops

ROOT = Path(__file__).resolve().parents[1]
STATIC = Path(__file__).resolve().parent / "static"

# Pile d'appels dans le journal, sans les variables locales : par défaut, structlog les écrit, mot de passe et question compris.
structlog.configure(processors=[structlog.processors.add_log_level, structlog.processors.TimeStamper(fmt="iso"),
                                structlog.processors.ExceptionRenderer(ExceptionDictTransformer(show_locals=False)),
                                structlog.processors.JSONRenderer()])
log = structlog.get_logger("nutripredict")

DESCRIPTION = """
Coach nutrition IA : estimation de la masse grasse par un modèle entraîné sur des mesures DXA réelles
(NHANES), dépense énergétique apprise à partir des pesées (filtre de Kalman), prévision de poids
(modèle de Hall) et chatbot outillé.

**Authentification** : `POST /api/v1/auth/login` renvoie un jeton d'accès (15 min) et un jeton de
renouvellement (7 jours, rotation à chaque usage). Envoyer `Authorization: Bearer <jeton>`.
L'API de données (`/api/v1/data`) accepte aussi une clé partenaire dans l'en-tête `X-API-Key`.

*Estimations à visée d'information, ne remplacent pas l'avis d'un professionnel de santé.*
"""


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    app.state.bodyfat = BodyFatModel.load()
    app.state.drift = DriftMonitor(app.state.bodyfat.card["reference"])
    app.state.guidelines = json.loads((ROOT / "data" / "processed" / "guidelines.json").read_text(encoding="utf-8"))
    app.state.knowledge = BM25Index([p for p in app.state.guidelines if p["page"] in ADVICE_PAGES])
    app.state.bodyfat_dataset = pd.read_parquet(ROOT / "data" / "processed" / "bodyfat.parquet")
    log.info("demarrage", modele=app.state.bodyfat.version, passages=len(app.state.guidelines))
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="NutriPredict API", version="2.3.3", description=DESCRIPTION, lifespan=lifespan,
                  docs_url=None, redoc_url=None,  # /docs est servi plus bas, sans CDN
                  openapi_tags=[{"name": "Authentification"}, {"name": "Mon compte"}, {"name": "Coach IA"},
                                {"name": "Aliments"}, {"name": "API de données"}, {"name": "Supervision"}])
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in settings.allowed_origins.split(",") if o.strip()],
                       allow_methods=["GET", "POST", "PUT", "DELETE"],
                       allow_headers=["Authorization", "Content-Type", "X-API-Key"])

    @app.middleware("http")
    async def security_and_logging(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            log.exception("erreur_non_geree", path=request.url.path, request_id=request_id)
            response = JSONResponse({"detail": "erreur interne", "request_id": request_id}, status_code=500)
        duration = round((time.perf_counter() - start) * 1000, 1)
        if request.url.path != "/metrics":
            log.info("requete", method=request.method, path=request.url.path, status=response.status_code,
                     duree_ms=duration, request_id=request_id)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
            "connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")
        return response

    for router in (auth.router, me.router, coach.router, chat.router, foods.router, data.router, ops.router):
        app.include_router(router)

    @app.get("/health", tags=["Supervision"], summary="Le processus répond")
    def health():
        return {"statut": "ok"}

    @app.get("/ready", tags=["Supervision"], summary="Base et modèle disponibles")
    def ready(request: Request):
        with SessionLocal() as session:
            session.execute(text("SELECT 1"))
        return {"statut": "pret", "modele": request.app.state.bodyfat.version}

    Instrumentator(excluded_handlers=["/metrics", "/health"]).instrument(app).expose(app, include_in_schema=False)

    if STATIC.exists():
        app.mount("/static", StaticFiles(directory=STATIC), name="static")

        @app.get("/", include_in_schema=False)
        def index():
            return FileResponse(STATIC / "index.html")

        @app.get("/docs", include_in_schema=False)
        def documentation():
            return FileResponse(STATIC / "docs" / "index.html")

    return app


app = create_app()
