# Spécifications techniques et preuve de concept (C15)

## Architecture

```mermaid
flowchart TB
    subgraph Sources["Sources ouvertes"]
        N[NHANES CDC<br/>fichiers XPT]
        C[Ciqual ANSES<br/>xlsx]
        O[Open Food Facts<br/>API REST + Parquet 4,8 M]
        S[Santé publique France<br/>page + PDF]
    end
    subgraph Pipeline["Pipeline de données (Python, DuckDB)"]
        E[extract_*] --> B[build_datasets<br/>règles de qualité]
    end
    subgraph ML["Entraînement (scikit-learn, MLflow)"]
        T[train_bodyfat<br/>barrière : battre RFM]
    end
    subgraph App["Conteneur API (FastAPI)"]
        R[Routes REST + JWT] --> CS[coach_service<br/>Kalman, Hall, formules]
        R --> CB[chatbot<br/>outils + BM25 + garde-fous]
        R --> M[modèle joblib]
        UI[Interface statique<br/>HTML/CSS/JS]
    end
    DB[(PostgreSQL<br/>données de santé chiffrées)]
    LLM[LLM compatible OpenAI<br/>Ollama local ou Mistral UE]
    P[Prometheus] --> AM[Alertmanager] --> R
    P --> G[Grafana]
    Sources --> E
    B -->|parquet versionnés| T
    B -->|foods| DB
    T -->|bodyfat.joblib + fiche| M
    R <--> DB
    CB <--> LLM
    R -->|/metrics| P
```

## Diagramme de flux de données

```mermaid
flowchart LR
    U((Utilisateur)) -- "profil, pesées, repas (HTTPS)" --> API
    API -- "valeurs chiffrées AES-256-GCM" --> DB[(PostgreSQL)]
    DB -- "pesées + apports" --> K[Filtre de Kalman]
    K -- "dépense réelle ± IC" --> API
    API -- "sexe, âge, mesures" --> MOD[Modèle masse grasse]
    MOD -- "% + intervalle" --> API
    MOD -- "entrées arrondies, sans identifiant" --> JP[(journal_prediction<br/>90 jours)]
    API -- "question, et bilan pseudonymisé si elle parle de la personne" --> LLM[LLM : local ou Mistral UE]
    LLM -- "réponse" --> API
    API -- "métadonnées (latence, jetons)" --> EC[(evenement_chat<br/>12 mois)]
    API -- "métriques agrégées" --> PR[Prometheus]
    API -- "bilan, réponses, sources" --> U
```

## Choix techniques

| Couche | Choix | Raison | Alternative écartée |
|---|---|---|---|
| API | FastAPI 0.165, Python 3.13 | OpenAPI généré, validation Pydantic, rapide à tester | Django REST (plus lourd pour une API) |
| Base | PostgreSQL 16 (SQLite en dev) | Intégrité, ACID, données de santé | MongoDB (données relationnelles) |
| ORM | SQLAlchemy 2 | Modèle unique pour les deux SGBD, chiffrement par type de colonne | requêtes SQL à la main partout |
| ML | scikit-learn (HistGradientBoosting) | Données tabulaires de 11 700 lignes, rapide, explicable par permutation | Réseau de neurones (pas de gain sur tabulaire) |
| Suivi ML | MLflow (SQLite local, registre) | Gratuit, standard, local | Weights & Biases (compte cloud) |
| Données massives | DuckDB | SQL directement sur Parquet distant, sans serveur | Spark (cluster disproportionné) |
| LLM | Modèle local via Ollama (démo) ; Mistral Small (hébergé) | Voir le [benchmark des services](../veille/benchmark-services-ia.md) et le [banc d'essai local](../veille/modeles-locaux.md) | Gemini gratuit (CGU), OpenAI (hors UE) |
| Interface | HTML, CSS, JS sans framework | Aucune étape de build, < 100 Ko, CSP stricte | React (dépendances, poids) ; Streamlit (montre mal l'API) |
| Supervision | Prometheus, Alertmanager, Grafana, sonde blackbox | Standard ouvert, gratuit | Datadog (payant, hors UE) |
| Livraison | Docker (2 étapes, non root), GHCR, GitHub Actions | Gratuit pour un dépôt public, intégré au code | Jenkins (serveur à maintenir) |

## Environnement d'exécution et dépendances

- Python 3.13, dépendances épinglées dans [`requirements.txt`](../../requirements.txt) (exécution) et
  [`requirements-dev.txt`](../../requirements-dev.txt) (pipeline, entraînement, tests).
- Conteneur `python:3.13-slim`, utilisateur non root, contrôle de santé `/health`.
- Configuration par variables d'environnement ([`.env.example`](../../.env.example)), aucun secret dans le dépôt.

## Éco-conception et services éco-responsables

- Interface : polices système, aucune bibliothèque JavaScript, graphiques SVG générés côté client, pas d'image lourde.
- Modèle : gradient boosting de quelques centaines d'arbres, inférence < 10 ms sur CPU, pas de GPU.
- LLM : modèle local sur la carte graphique du poste (aucun centre de données) ou petit modèle hébergé (Mistral Small),
  réponses limitées à 600 jetons, **mode de secours sans LLM** pour les questions
  qui n'en ont pas besoin, éditeur ayant publié une analyse de cycle de vie.
- Données : lecture colonnaire du Parquet Open Food Facts (on ne télécharge que les colonnes utiles), cache local.
- Hébergement envisagé en Europe (Francfort) pour limiter les transferts et respecter le RGPD.

## Preuve de concept (PoC)

**Question posée** : peut-on, avec des données ouvertes et sans GPU, (1) estimer la masse grasse mieux qu'une formule
publiée, et (2) mesurer la dépense réelle d'une personne à partir de ses pesées ?

| Hypothèse | Résultat mesuré | Verdict |
|---|---|---|
| Le modèle bat la formule RFM sur des personnes jamais vues | MAE 2,68 points contre 3,16 (−15 %), R² 0,84 ; meilleur dans **tous** les sous-groupes (sexe, âge, IMC, origine) | Validée |
| L'intervalle à 90 % est honnête | Couverture mesurée 89 % sur le test 2017-2018 | Validée |
| Le filtre de Kalman retrouve une dépense connue | Erreur < 150 kcal après 70 jours sur trajectoires simulées (tests) ; sur le profil de démonstration, la dépense passe de 2 890 kcal (formule) à 2 630 ± 208 kcal | Validée |
| Le chatbot reste utilisable sans LLM | Mode de secours testé : mêmes outils, mêmes chiffres | Validée |
| L'application tourne en conteneur | Image construite et démarrée en CI (`/ready`) | Validée en CI |

**Accessibilité de la PoC** : la démonstration est accessible en pré-production avec `docker compose up` (ou
`uvicorn app.main:app`) et le compte de démonstration fictif.

**Avis pour la suite du projet : poursuivre**, avec trois conditions :
1. valider le modèle sur une population française (la population NHANES est américaine) avant toute mise en production réelle ;
2. héberger chez un hébergeur certifié HDS si des données de vraies personnes sont traitées ;
3. mesurer la précision du filtre de Kalman sur des suivis réels de 6 à 8 semaines (testeurs volontaires et consentants).
