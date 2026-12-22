# Matrice de couverture du référentiel RNCP 37827

Pour chaque compétence : ce que demandent les critères d'évaluation et **où le jury en trouve la preuve** dans le
dépôt (fichier, commande, écran). Ordre des épreuves : E1 (BC01), E2 et E3 (BC02), E4 et E5 (BC03).

## E1 — Collecte, stockage et mise à disposition des données (BC01)

| Comp. | Critères clés | Preuves |
|---|---|---|
| **C1** Extraction automatisée | Présentation du projet (acteurs, objectifs, budget, planning) ; spécifications ; script fonctionnel versionné ; **REST + fichier + scraping + BDD + big data** | [`docs/conception/besoins.md`](conception/besoins.md) (contexte, budget) · fichiers : [`pipeline/extract_nhanes.py`](../pipeline/extract_nhanes.py) (XPT CDC), [`pipeline/extract_ciqual.py`](../pipeline/extract_ciqual.py) (xlsx ANSES) · REST : [`app/off_client.py`](../app/off_client.py) + `extract_off.py api` · big data : `extract_off.py bigdata` (DuckDB sur 4,8 M produits) · scraping : [`pipeline/scrape_guidelines.py`](../pipeline/scrape_guidelines.py) · BDD : [`pipeline/extract_app_db.py`](../pipeline/extract_app_db.py) · chaque script : point d'entrée, initialisation, règles, gestion d'erreurs, sauvegarde |
| **C2** Requêtes SQL | Requêtes fonctionnelles ; sélections, filtres, jointures et optimisations documentés | [`pipeline/sql/off_france_top.sql`](../pipeline/sql/off_france_top.sql) (lecture colonnaire, filtre poussé, `list_filter`) · requêtes de [`extract_app_db.py`](../pipeline/extract_app_db.py) (jointure, index sur la date, agrégation côté SGBD) |
| **C3** Agrégation et nettoyage | Un jeu unique nettoyé et normalisé ; documentation des choix | [`pipeline/build_datasets.py`](../pipeline/build_datasets.py) : règles nommées, comptées dans [`data/processed/quality_report.json`](../data/processed/quality_report.json) (22 619 → 11 707 adultes ; 33 484 → 30 222 aliments ; cohérence d'Atwater) · 15 tests dans `tests/test_pipeline.py` |
| **C4** Base RGPD | Merise ; MPD intégré sans erreur ; choix du SGBD ; import ; **registre** ; **procédure de tri** avec fréquence | [`docs/donnees/merise.md`](donnees/merise.md) (MCD, MLD, MPD, choix PostgreSQL) · [`schema_postgresql.sql`](donnees/schema_postgresql.sql) · [`pipeline/import_db.py`](../pipeline/import_db.py) (idempotent) · [`docs/rgpd/registre-des-traitements.md`](rgpd/registre-des-traitements.md) · [`pipeline/purge.py`](../pipeline/purge.py) (à chaque démarrage, service `init`) · sauvegardes [`scripts/sauvegarde.sh`](../scripts/sauvegarde.sh) (30 jours) et restauration qui réapplique les effacements |
| **C5** API REST des données | OpenAPI ; tous les points d'accès documentés ; accès restreint ; OWASP API | `/docs` (Swagger) · [`app/routers/data.py`](../app/routers/data.py) : clé partenaire `X-API-Key` ou admin, pagination ≤ 100 · tests `test_data_api_*` |

## E2 — Veille, benchmark et paramétrage d'un service d'IA (BC02)

| Comp. | Critères clés | Preuves |
|---|---|---|
| **C6** Veille | Thème lié au projet ; **1 h / semaine** planifiée ; outils d'agrégation ; synthèses accessibles ; sources fiables | [`docs/veille/organisation.md`](veille/organisation.md) · [`veille/rss_digest.py`](../veille/rss_digest.py) + [`feeds.csv`](../veille/feeds.csv) (critère de fiabilité par source) · synthèses [réglementaire](veille/synthese-reglementaire.md) et [technique](veille/synthese-technique.md) · digest [`2026-S49`](veille/digests/2026-S49.md) |
| **C7** Benchmark | Besoin reformulé ; services étudiés **et non étudiés** ; raisons ; adéquation par ensemble fonctionnel ; **éco-responsabilité** ; conclusion | [`docs/veille/benchmark-services-ia.md`](veille/benchmark-services-ia.md) |
| **C8** Paramétrage du service | Accessible avec authentification ; configuré selon le besoin ; **monitorage opérationnel** ; documentation | [`docs/service-ia.md`](service-ia.md) · [`app/chatbot.py`](../app/chatbot.py) · métriques `nutripredict_llm_*` et alertes du chatbot |

## E3 — Exposer, intégrer, monitorer et livrer le modèle (BC02)

| Comp. | Critères clés | Preuves |
|---|---|---|
| **C9** API du modèle | Accès authentifié ; OWASP ; **tests de tous les points d'accès** ; OpenAPI | [`app/routers/coach.py`](../app/routers/coach.py) (`/coach/bodyfat`, `/summary`, `/forecast`, `/model-card`) · JWT 15 min + rotation · 28 tests d'API, 88 % de couverture |
| **C10** Intégration dans l'application | Communication avec l'API ; **renouvellement des jetons** ; adaptations d'interface ; tests d'intégration | [`app/static/app.js`](../app/static/app.js) (`api()` renouvelle le jeton sur 401) · onglets Bilan, Journal, Coach · `tests/test_api.py`, `tests/test_chatbot.py` |
| **C11** Monitoring du modèle | Métriques expliquées ; outils adaptés ; **restitution temps réel** accessible ; **testé en bac à sable** ; déclencheurs de réentraînement | [`docs/monitoring.md`](monitoring.md) · [`app/monitoring.py`](../app/monitoring.py) (dérive, hors domaine, latence) · Grafana · [`monitoring/simulate_traffic.py`](../monitoring/simulate_traffic.py) |
| **C12** Tests du modèle | Cas de test listés ; outils cohérents ; **couverture fixée** ; documentation | [`docs/tests.md`](tests.md) · `tests/test_model.py` (données, qualité vs RFM, couverture de l'intervalle, tests directionnels) · seuil 80 % dans `pyproject.toml` · [étude des variables](parametres-pris-en-compte.md) (`ml/etude_variables.py`) |
| **C13** Chaîne MLOps | Déclencheurs ; **test des données** ; entraînement et validation ; **rapport d'évaluation** joint | [`.github/workflows/mlops.yml`](../.github/workflows/mlops.yml) · [`ml/train_bodyfat.py`](../ml/train_bodyfat.py) (MLflow, registre, barrière qualité) · rapport en commentaire de PR ([exemple : pull request n° 1](https://github.com/Rateur/nutri-predict/pull/1)) |

## E4 — Concevoir et réaliser l'application (BC03)

| Comp. | Critères clés | Preuves |
|---|---|---|
| **C14** Analyse du besoin | Modélisation (Merise) ; parcours utilisateurs ; spécifications avec scénarios et critères ; **accessibilité dans les critères d'acceptation** | [`docs/conception/besoins.md`](conception/besoins.md) (user stories RGAA) · [`docs/donnees/merise.md`](donnees/merise.md) · [paramètres et antécédents](parametres-pris-en-compte.md) |
| **C15** Cadre technique | Architecture, dépendances, environnement ; services éco-responsables ; **diagramme de flux de données** ; **PoC + avis** | [`docs/conception/specifications-techniques.md`](conception/specifications-techniques.md) · [sources techniques](sources-techniques.md) : chaque brique comparée à sa documentation officielle |
| **C16** Coordination agile | Rituels, rôles, outils (**kanban, backlog**, suivi) accessibles à tous | [`docs/gestion-de-projet.md`](gestion-de-projet.md) · [Kanban GitHub Projects](https://github.com/users/Rateur/projects/4) · une branche par sujet, fusionnée dans `dev` avec un commit de merge |
| **C17** Développement | Interfaces conformes ; droits d'accès ; **éco-conception** ; OWASP ; tests des composants métier et des accès | [`app/`](../app/) · interface sans framework (polices système, SVG) · [audit d'accessibilité WCAG 2.2](accessibilite.md) · rôles user/admin, contrôle par objet · 252 tests |
| **C18** Intégration continue | Outils et étapes documentés ; build ; tests exécutés ; configurations versionnées | [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) (ruff, tests PostgreSQL, couverture, promtool, image) |
| **C19** Livraison continue | **Packaging** (conteneur) ; livraison **après** packaging validé | [`Dockerfile`](../Dockerfile) (2 étapes, non root) · [`.github/workflows/cd.yml`](../.github/workflows/cd.yml) (CI → GHCR → release) |

## E5 — Surveiller l'application et résoudre un incident (BC03)

| Comp. | Critères clés | Preuves |
|---|---|---|
| **C20** Surveillance | **Métriques et seuils** listés ; outillage justifié ; journalisation ; **alertes configurées et fonctionnelles** | [`docs/monitoring.md`](monitoring.md) (tableau métriques / seuils / justification) · [`monitoring/alerts.yml`](../monitoring/alerts.yml) (12 règles, dont la sonde boîte noire de `/ready`) · Alertmanager → webhook `/api/v1/ops/alerts` · logs JSON |
| **C21** Résolution d'incident | Causes identifiées ; **reproduit en développement** ; débogage documenté depuis l'outil de suivi ; solution versionnée (merge) | [`docs/incidents/2026-12-05-derive-faux-positif.md`](incidents/2026-12-05-derive-faux-positif.md) (test de non-régression, branche `fix/derive-faux-positif`) · [`docs/incidents/2026-12-05-hf-429.md`](incidents/2026-12-05-hf-429.md) (branche `fix/off-hf-rate-limit`) · cartes « Bug » du Kanban |
