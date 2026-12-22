# Image de l'application NutriPredict (API + interface). Construction en deux étapes :
# les dépendances sont compilées dans une image de build, seule la virtualenv est copiée dans l'image finale.
FROM python:3.13-slim AS build
WORKDIR /build
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
COPY requirements.txt .
RUN python -m venv /venv && /venv/bin/pip install -r requirements.txt

FROM python:3.13-slim
LABEL org.opencontainers.image.title="NutriPredict" \
      org.opencontainers.image.description="Coach nutrition IA : modèle de masse grasse, dépense adaptative, chatbot sourcé" \
      org.opencontainers.image.source="https://github.com/Rateur/nutri-predict"
ENV PATH="/venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
# Une prédiction porte sur une seule personne : un fil suffit. Avec un fil par cœur, elle attendait jusqu'à 15 s quand
# la machine était chargée (modèle de langage), contre 48 ms au pire avec un seul (mesures du 21/12/2026).
ENV OMP_NUM_THREADS=1
# Le jour courant est celui de l'utilisateur : en UTC, une pesée faite entre minuit et 1 h était refusée comme future.
ENV TZ=Europe/Paris
RUN useradd --create-home --uid 10001 nutri
WORKDIR /srv
COPY --from=build /venv /venv
# Seuls les fichiers nécessaires à l'exécution : code, modèle livré, jeux nettoyés.
COPY app ./app
COPY models ./models
COPY data/processed ./data/processed
COPY pipeline/__init__.py pipeline/common.py pipeline/import_db.py pipeline/purge.py ./pipeline/
USER nutri
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=20s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
