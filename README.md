# NutriPredict — le coach nutrition qui apprend de vos pesées

[![CI](https://github.com/Rateur/nutri-predict/actions/workflows/ci.yml/badge.svg)](https://github.com/Rateur/nutri-predict/actions/workflows/ci.yml)
[![MLOps](https://github.com/Rateur/nutri-predict/actions/workflows/mlops.yml/badge.svg)](https://github.com/Rateur/nutri-predict/actions/workflows/mlops.yml)

Les formules donnent une estimation de votre dépense calorique. Vos pesées quotidiennes disent la vraie.
NutriPredict corrige l'une par l'autre, estime votre masse grasse avec un modèle entraîné sur des **mesures réelles**,
prévoit l'évolution de votre poids de façon réaliste et répond à vos questions en citant les recommandations officielles.

![Bilan : dépense estimée jour après jour, objectif, masse grasse, prévision](docs/captures/02-bilan.png)

Projet du titre RNCP 37827 « Développeur en intelligence artificielle » (Simplon). La correspondance avec les
21 compétences est détaillée dans [`docs/competences.md`](docs/competences.md).

## Ce qui est mesuré, pas simulé

| Brique | Données | Résultat |
|---|---|---|
| **Masse grasse** | 11 707 adultes de l'enquête NHANES (CDC), masse grasse mesurée par DXA | Erreur moyenne **2,68 points** sur des personnes jamais vues, contre 3,16 pour la formule publiée RFM (**−15 %**), meilleur dans chaque sous-groupe ; intervalle à 90 % qui couvre 89 % des cas |
| **Dépense réelle** | Les pesées et le journal de l'utilisateur | Filtre de Kalman : la formule annonçait 2 890 kcal, les pesées du profil de démonstration disent **2 630 ± 208 kcal** |
| **Antécédents** | Diabète, hypertension, thyroïde, trouble alimentaire, grossesse… (facultatifs, chiffrés) | Ils **adaptent les recommandations** (déficit supprimé ou plafonné, conseils) ; ajoutés au modèle, ils ne réduisent pas l'erreur ([étude](docs/parametres-pris-en-compte.md)) |
| **Prévision** | Modèle dynamique de Hall (NIH) | La perte ralentit avec l'adaptation du corps, là où la règle des 7 700 kcal promet une perte linéaire |
| **Aliments** | Ciqual 2025 (ANSES) + 27 000 produits Open Food Facts | 30 222 aliments nettoyés, recherche par nom ou code-barres |
| **Conseils** | Recommandations de Santé publique France (PNNS) | Chatbot qui cite la page, garde-fous santé, aucun chiffre inventé |

## Fonctionnalités

- **Bilan** : dépense réelle avec son incertitude, objectif calorique sûr (plancher, perte limitée à 1 % du poids par
  semaine), masse grasse, tendance du poids, prévision à 6 mois.
- **Journal** : pesées, recherche d'aliments (Ciqual, Open Food Facts) ou code-barres, totaux du jour.
- **Coach** : chatbot avec appels d'outils, sur un modèle local (Ollama) ou Mistral ; sans LLM, un mode de secours
  répond avec les mêmes chiffres.
- **Le modèle** : performances, erreur par groupe de personnes, limites ; transparence exigée par l'AI Act.
- **Mon compte** : export de toutes ses données et suppression du compte (RGPD).

| Journal | Coach | Le modèle |
|---|---|---|
| ![Journal](docs/captures/03-journal.png) | ![Coach](docs/captures/04-coach.png) | ![Le modèle](docs/captures/05-modele.png) |

## Démarrer

### En local (Python 3.12)

```bash
python -m venv .venv && source .venv/bin/activate      # Windows : .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                                    # remplir ENCRYPTION_KEY, JWT_SECRET, DEMO_PASSWORD…
python -m pipeline.import_db                            # crée la base et importe les aliments
python -m app.seed_demo                                 # profil de démonstration fictif (8 semaines)
uvicorn app.main:app --reload                           # http://localhost:8000 — API : /docs
```

### Démonstration avec un modèle de langage local (Windows, carte graphique)

```powershell
.\scripts\demo.ps1          # Ollama + Gemma 4 26B préchargé, application sur http://localhost:8010
.\scripts\demo.ps1 -SansIA  # sans modèle de langage : le coach répond en mode secours
```

Choix du modèle : [banc d'essai de 7 modèles locaux](docs/veille/modeles-locaux.md). Déroulé de la démo :
[guide](docs/soutenance/guide-demo.md).

### Avec Docker (PostgreSQL, Prometheus, Alertmanager, Grafana)

```bash
cp .env.example .env
docker compose up -d --build
docker compose exec api python -m pipeline.import_db
docker compose exec api python -m app.seed_demo
```

Application : http://localhost:8000 · Grafana : http://127.0.0.1:3000 · Prometheus : http://127.0.0.1:9090

### Reconstruire les données et le modèle

```bash
python -m pipeline.extract_nhanes && python -m pipeline.extract_ciqual
python -m pipeline.extract_off bigdata --limit 30000 && python -m pipeline.scrape_guidelines
python -m pipeline.build_datasets        # règles de qualité : data/processed/quality_report.json
python -m ml.train_bodyfat               # validation croisée, MLflow, barrière : battre la formule RFM
```

## Architecture

```mermaid
flowchart LR
    S["NHANES · Ciqual · Open Food Facts<br/>Santé publique France"] --> P[Pipeline<br/>DuckDB, pandas]
    P --> D[(Jeux nettoyés)]
    D --> T[Entraînement<br/>scikit-learn, MLflow]
    T --> M[Modèle]
    D --> DB[(PostgreSQL<br/>chiffré)]
    subgraph API["FastAPI"]
        M
        K[Kalman, Hall]
        C[Chatbot outillé]
    end
    DB <--> API
    C <--> L[LLM local ou Mistral]
    API --> UI[Interface web]
    API --> PR[Prometheus] --> G[Grafana]
    PR --> AM[Alertmanager] --> API
```

| Dossier | Contenu |
|---|---|
| `pipeline/` | Extraction (fichiers, API REST, scraping, big data, base), nettoyage, import, purge RGPD |
| `ml/` | Entraînement et évaluation du modèle de masse grasse |
| `app/` | API FastAPI, science (formules, Kalman, Hall), chatbot, interface web statique |
| `monitoring/` | Prometheus, règles d'alerte, Alertmanager, tableau de bord Grafana, bac à sable |
| `veille/` | Agrégateur RSS de veille |
| `tests/` | 105 tests (89 % de couverture, seuil 80 %) |
| `docs/` | Conception, Merise, RGPD, veille, benchmark, monitoring, incidents, tests, gestion de projet |

## Qualité et sécurité

- **Tests** : 105 tests, exécutés sur PostgreSQL en CI ; seuil de couverture bloquant à 80 %. Voir [`docs/tests.md`](docs/tests.md).
- **CI/CD** : lint, tests, vérification des règles d'alerte, image construite et démarrée ; chaîne MLOps avec rapport
  d'évaluation en commentaire de PR ; livraison sur tag vers GHCR puis release.
- **Sécurité** : JWT court avec rotation, contrôle d'accès par objet, validation stricte, limitation de débit, CSP sans
  exception, données de santé chiffrées en AES-256-GCM, image Docker non root.
- **RGPD** : consentement explicite, registre des traitements, purge automatique, export et effacement en libre-service.
- **Accessibilité** : critères RGAA dans les user stories, contrastes ≥ 6,5:1, navigation au clavier, graphiques décrits.

## Documentation

[Besoin](docs/conception/besoins.md) · [Spécifications et PoC](docs/conception/specifications-techniques.md) ·
[Merise](docs/donnees/merise.md) · [RGPD](docs/rgpd/registre-des-traitements.md) · [Veille](docs/veille/organisation.md) ·
[Benchmark LLM](docs/veille/benchmark-services-ia.md) · [Service IA](docs/service-ia.md) ·
[Monitoring](docs/monitoring.md) · [Incidents](docs/incidents/) · [Tests](docs/tests.md) ·
[Gestion de projet](docs/gestion-de-projet.md)

## Licences des données

NHANES : domaine public (CDC). Ciqual : Licence Ouverte Etalab 2.0 (ANSES). Open Food Facts : ODbL.
Recommandations : Santé publique France. Code : licence MIT.

*Estimations à visée d'information : elles ne remplacent pas l'avis d'un médecin ou d'un(e) diététicien(ne)-nutritionniste.*
