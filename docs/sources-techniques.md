# Sources techniques : la documentation officielle derrière chaque brique

Chaque usage d'un outil a été comparé à **sa documentation officielle**, à la version utilisée, puis aligné dessus
(contrôle du 22 décembre 2026). Ni blog, ni forum, ni tutoriel ne sert de référence. 78 usages vérifiés.

Quelques décisions qui en viennent :

- **Mots de passe** : scrypt au réglage minimal de l'[OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), paramètres gardés avec le hachage.
- **FastAPI** : dépendances et paramètres déclarés avec `Annotated`, la forme conseillée.
- **scikit-learn** : scores de validation croisée par pli (`cross_validate`) ; même version de Python pour l'entraînement, les tests et l'image.
- **Supervision** : versions maintenues de Prometheus (support long), Alertmanager et Grafana ; compteurs créés à 0 avant le premier événement.
- **SQLAlchemy et PostgreSQL** : l'effacement d'un compte est fait par la base (`ON DELETE CASCADE`), sans relire les données.
- **GitHub Actions** : actions épinglées par empreinte, droits accordés job par job.

## API et sécurité

| Outil | Ce que le code en fait | Où | Documentation officielle |
|---|---|---|---|
| structlog 26.1.0 | Écrit les journaux en JSON et y ajoute la pile d'appels des erreurs avec dict_tracebacks | [`app/main.py`](../app/main.py) | [structlog.org](https://www.structlog.org/en/stable/recipes.html) |
| Python secrets / hmac 3.13 | Compare en temps constant la clé partenaire et le jeton du webhook | [`app/security.py`](../app/security.py) | [docs.python.org](https://docs.python.org/3.13/library/hmac.html) |
| Python hashlib.scrypt 3.13 | Hache les mots de passe avec un sel aléatoire de 16 octets | [`app/security.py`](../app/security.py) | [docs.python.org](https://docs.python.org/3.13/library/hashlib.html) |
| PyJWT 2.15.1 | Signe et vérifie les jetons d'accès (15 min) et de renouvellement (7 jours) en HS256 | [`app/security.py`](../app/security.py) | [pyjwt.readthedocs.io](https://pyjwt.readthedocs.io/en/stable/algorithms.html) |
| cryptography (AESGCM) 50.0.2 | Chiffre les données de santé en AES-256-GCM avant l'écriture en base | [`app/security.py`](../app/security.py) | [cryptography.io](https://cryptography.io/en/latest/hazmat/primitives/aead/) |
| FastAPI (lifespan) 0.165.1 | Charge la base, le modèle et les données une seule fois au démarrage | [`app/main.py`](../app/main.py) | [fastapi.tiangolo.com](https://fastapi.tiangolo.com/advanced/lifespan/) |
| FastAPI (dépendances) 0.165.1 | Injecte la session, l'utilisateur connecté et le modèle dans les routes | [`app/deps.py`](../app/deps.py) | [fastapi.tiangolo.com](https://fastapi.tiangolo.com/tutorial/dependencies/) |
| FastAPI (sécurité HTTP) 0.165.1 | Lit le jeton Bearer ou la clé X-API-Key et renvoie 401 ou 403 | [`app/deps.py`](../app/deps.py) | [fastapi.tiangolo.com](https://fastapi.tiangolo.com/tutorial/security/simple-oauth2/) |
| FastAPI (connexion par JWT) 0.165.1 | Vérifie un hachage factice quand l'e-mail est inconnu, pour un temps de réponse semblable | [`app/routers/auth.py`](../app/routers/auth.py) | [fastapi.tiangolo.com](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/) |
| FastAPI (docs locales) et StaticFiles 0.165.1 | Sert Swagger UI et l'interface depuis l'application, sans CDN | [`app/main.py`](../app/main.py) | [fastapi.tiangolo.com](https://fastapi.tiangolo.com/how-to/custom-docs-ui-assets/) |
| FastAPI / Starlette (middleware) 0.165.1 / 1.10.0 | Ajoute les en-têtes de sécurité, mesure la durée et journalise chaque requête | [`app/main.py`](../app/main.py) | [fastapi.tiangolo.com](https://fastapi.tiangolo.com/tutorial/middleware/) |
| FastAPI (CORS) 0.165.1 | Limite les origines, méthodes et en-têtes acceptés depuis un autre site | [`app/main.py`](../app/main.py) | [fastapi.tiangolo.com](https://fastapi.tiangolo.com/tutorial/cors/) |
| slowapi 0.1.10 | Limite le nombre de requêtes par adresse IP (connexion, inscription, coach, données) | [`app/deps.py`](../app/deps.py) | [slowapi.readthedocs.io](https://slowapi.readthedocs.io/en/latest/) |
| uvicorn 0.55.0 | Lance l'API dans Docker avec --proxy-headers | [`Dockerfile`](../Dockerfile) | [github.com](https://github.com/kludex/uvicorn/blob/main/docs/settings.md) |
| Pydantic (ConfigDict et modèles génériques) 2.14.4 | Refuse les champs inconnus en entrée et décrit les réponses paginées avec Page[T] | [`app/schemas.py`](../app/schemas.py) | [github.com](https://github.com/pydantic/pydantic/blob/v2.14.1/docs/concepts/models.md) |
| Pydantic (validateurs) 2.14.4 | Contrôle l'e-mail, le consentement, les dates, le poids visé et les saisies libres | [`app/schemas.py`](../app/schemas.py) | [pydantic.dev](https://pydantic.dev/docs/validation/latest/concepts/validators/) |
| pydantic-settings 2.16.4 | Lit la configuration dans l'environnement et .env, une seule fois grâce à lru_cache | [`app/config.py`](../app/config.py) | [fastapi.tiangolo.com](https://fastapi.tiangolo.com/advanced/settings/) |
| Starlette (TestClient) 1.10.0 | Appelle l'API dans les tests sans lancer de serveur | [`requirements.txt`](../requirements.txt) | [github.com](https://github.com/kludex/starlette/blob/1.10.0/docs/testclient.md) |

## Données

| Outil | Ce que le code en fait | Où | Documentation officielle |
|---|---|---|---|
| SQLAlchemy 2.1.10 | Créer les tables, puis les index manquants, sans toucher à l'existant (create_all, Index.create avec checkfirst) | [`app/db.py`](../app/db.py) | [docs.sqlalchemy.org](https://docs.sqlalchemy.org/en/21/core/constraints.html) |
| SQLAlchemy 2.1.10 | Activer les clés étrangères de SQLite à chaque connexion, par l'événement « connect » | [`app/db.py`](../app/db.py) | [docs.sqlalchemy.org](https://docs.sqlalchemy.org/en/21/dialects/sqlite.html) |
| SQLAlchemy 2.1.10 | Vérifier qu'une connexion PostgreSQL du pool est encore vivante avant de s'en servir | [`app/db.py`](../app/db.py) | [docs.sqlalchemy.org](https://docs.sqlalchemy.org/en/21/core/pooling.html) |
| SQLAlchemy 2.1.10 | Ouvrir et fermer une session par requête avec sessionmaker et un bloc with | [`app/db.py`](../app/db.py) | [docs.sqlalchemy.org](https://docs.sqlalchemy.org/en/21/orm/session_basics.html) |
| SQLAlchemy 2.1.10 | Lire avec select() et session.scalars / session.execute, y compris une somme par jour | [`app/coach_service.py`](../app/coach_service.py) | [docs.sqlalchemy.org](https://docs.sqlalchemy.org/en/21/orm/session_basics.html) |
| SQLAlchemy 2.1.10 | Chiffrer les données de santé dans deux types de colonne sur mesure (TypeDecorator) | [`app/security.py`](../app/security.py) | [docs.sqlalchemy.org](https://docs.sqlalchemy.org/en/21/core/custom_types.html) |
| SQLAlchemy 2.1.10 | Importer les aliments en masse : insert() puis update() par clé primaire, avec une liste de dictionnaires | [`pipeline/import_db.py`](../pipeline/import_db.py) | [docs.sqlalchemy.org](https://docs.sqlalchemy.org/en/21/orm/queryguide/dml.html) |
| SQLAlchemy 2.1.10 | Purger par delete().where() et compter les lignes supprimées avec rowcount | [`pipeline/purge.py`](../pipeline/purge.py) | [docs.sqlalchemy.org](https://docs.sqlalchemy.org/en/21/orm/queryguide/dml.html) |
| SQLAlchemy 2.1.10 | Supprimer un compte et tout ce qui en dépend (cascade ORM et ON DELETE CASCADE) | [`app/models.py`](../app/models.py) | [docs.sqlalchemy.org](https://docs.sqlalchemy.org/en/21/orm/cascades.html) |
| PostgreSQL et SQLite 16.16 | Supprimer une ancienne colonne de santé avec ALTER TABLE DROP COLUMN | [`app/db.py`](../app/db.py) | [postgresql.org](https://www.postgresql.org/docs/16/sql-altertable.html) |
| PostgreSQL 16.16 | Donner son propre index à l'extraction qui filtre sur la date seule | [`app/models.py`](../app/models.py) | [postgresql.org](https://www.postgresql.org/docs/16/indexes-multicolumn.html) |
| PostgreSQL (pg_dump) 16.16 | Sauvegarder au format custom, relire l'archive, puis seulement faire la rotation | [`scripts/sauvegarde.sh`](../scripts/sauvegarde.sh) | [postgresql.org](https://www.postgresql.org/docs/16/app-pgdump.html) |
| PostgreSQL (pg_restore) 16.16 | Restaurer en une seule transaction, en remplaçant l'existant | [`scripts/restauration.sh`](../scripts/restauration.sh) | [postgresql.org](https://www.postgresql.org/docs/16/app-pgrestore.html) |
| PostgreSQL (image Docker) 16.16 | Faire tourner la base de la pile et celle de la CI | [`docker-compose.yml`](../docker-compose.yml) | [postgresql.org](https://www.postgresql.org/support/versioning/) |
| psycopg 3.3.9 | Relier SQLAlchemy à PostgreSQL avec le pilote psycopg 3, en paquet binaire | [`requirements.txt`](../requirements.txt) | [psycopg.org](https://www.psycopg.org/psycopg3/docs/basic/install.html) |
| DuckDB 2.0.1 | Lire à distance le Parquet d'Open Food Facts, uniquement les colonnes utiles (httpfs, read_parquet) | [`pipeline/extract_off.py`](../pipeline/extract_off.py) | [duckdb.org](https://duckdb.org/docs/2.0/core_extensions/httpfs/https) |
| DuckDB 2.0.1 | Extraire chaque nutriment avec list_filter et une lambda, avec des paramètres nommés | [`pipeline/sql/off_france_top.sql`](../pipeline/sql/off_france_top.sql) | [duckdb.org](https://duckdb.org/docs/2.0/sql/functions/lambda) |
| pandas 3.1.2 | Lire et écrire les jeux de données (read_sql, read_sas, read_excel, to_parquet) et nettoyer les valeurs manquantes | [`pipeline/extract_app_db.py`](../pipeline/extract_app_db.py) | [pandas.pydata.org](https://pandas.pydata.org/docs/reference/api/pandas.read_sql.html) |
| httpx 0.29.0 | Résoudre une fois la redirection avec head(), et télécharger en flux avec délai et reprises | [`pipeline/extract_off.py`](../pipeline/extract_off.py) | [python-httpx.org](https://www.python-httpx.org/quickstart/) |
| httpx 0.29.0 | Tester les clients HTTP sans réseau avec MockTransport | [`tests/test_clients.py`](../tests/test_clients.py) | [python-httpx.org](https://www.python-httpx.org/advanced/transports/) |

## Modèle et supervision

| Outil | Ce que le code en fait | Où | Documentation officielle |
|---|---|---|---|
| scikit-learn 1.9.1 | Entraîne le modèle de masse grasse avec HistGradientBoostingRegressor et une graine fixe | [`ml/train_bodyfat.py`](../ml/train_bodyfat.py) | [scikit-learn.org](https://scikit-learn.org/1.9/modules/generated/sklearn.ensemble.HistGradientBoostingRegressor.html) |
| scikit-learn 1.9.1 | Choisit les réglages avec GridSearchCV sur 5 plis mélangés à graine fixe, dans un pipeline qui contient la mise à l'échelle | [`ml/train_bodyfat.py`](../ml/train_bodyfat.py) | [scikit-learn.org](https://scikit-learn.org/1.9/common_pitfalls.html) |
| scikit-learn 1.9.1 | Calcule MAE, RMSE et R² de validation croisée à partir des prédictions de cross_val_predict | [`ml/train_bodyfat.py`](../ml/train_bodyfat.py) | [scikit-learn.org](https://scikit-learn.org/1.9/modules/cross_validation.html) |
| scikit-learn 1.9.1 | Mesure l'importance des variables par permutation, sur le jeu de test et avec 10 répétitions | [`ml/train_bodyfat.py`](../ml/train_bodyfat.py) | [scikit-learn.org](https://scikit-learn.org/1.9/modules/permutation_importance.html) |
| scikit-learn / joblib 1.9.1 / 1.6.0 | Enregistre le modèle avec joblib et le recharge dans l'API | [`ml/train_bodyfat.py`](../ml/train_bodyfat.py) | [scikit-learn.org](https://scikit-learn.org/1.9/model_persistence.html) |
| scikit-learn (OpenMP) 1.9.1 | Limite la prédiction à un seul fil avec OMP_NUM_THREADS=1 dans l'image Docker et le script de démo | [`Dockerfile`](../Dockerfile) | [scikit-learn.org](https://scikit-learn.org/1.9/computing/parallelism.html) |
| MLflow 3.18.0 | Suit les entraînements (paramètres, métriques, figures) dans une base SQLite | [`ml/train_bodyfat.py`](../ml/train_bodyfat.py) | [mlflow.org](https://mlflow.org/docs/latest/self-hosting/architecture/backend-store/) |
| MLflow 3.18.0 | Enregistre le modèle dans le registre au format skops, avec une liste explicite de types autorisés | [`ml/train_bodyfat.py`](../ml/train_bodyfat.py) | [github.com](https://github.com/mlflow/mlflow/blob/v3.18.0/docs/docs/classic-ml/model/dependencies/index.mdx) |
| prometheus_client 0.26.0 | Déclare les compteurs métier avec étiquettes et crée certaines séries à 0 au démarrage | [`app/monitoring.py`](../app/monitoring.py) | [prometheus.github.io](https://prometheus.github.io/client_python/instrumenting/labels/) |
| prometheus_client 0.26.0 | Mesure les latences avec des histogrammes dont une borne tombe sur le seuil d'alerte (0,1 s pour la prédiction) | [`app/monitoring.py`](../app/monitoring.py) | [prometheus.io](https://prometheus.io/docs/practices/histograms/) |
| prometheus-fastapi-instrumentator 8.1.0 | Mesure les requêtes HTTP et publie /metrics, en excluant /metrics et /health | [`app/main.py`](../app/main.py) | [github.com](https://github.com/trallnag/prometheus-fastapi-instrumentator/blob/master/README.md) |
| Prometheus (règles d'alerte) v3.13.7 | Définit les alertes de l'application, du modèle, de l'infrastructure et du coach | [`monitoring/alerts.yml`](../monitoring/alerts.yml) | [prometheus.io](https://prometheus.io/docs/prometheus/latest/querying/operators/) |
| Prometheus (promtool) v3.13.7 | Rejoue en CI cinq scénarios d'alerte avec promtool test rules | [`monitoring/alerts.test.yml`](../monitoring/alerts.test.yml) | [prometheus.io](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/) |
| Prometheus (conteneur et collecte) v3.13.7 | Lance Prometheus avec 15 jours de rétention et recharge sa configuration par SIGHUP au démarrage | [`docker-compose.yml`](../docker-compose.yml) | [prometheus.io](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) |
| Alertmanager v0.35.1 | Regroupe les alertes et les envoie au webhook de l'API avec un jeton lu dans un fichier | [`monitoring/alertmanager.yml`](../monitoring/alertmanager.yml) | [prometheus.io](https://prometheus.io/docs/alerting/latest/configuration/) |
| blackbox_exporter v0.30.0 | Sonde /ready toutes les 60 s avec le module http_2xx livré dans l'image | [`monitoring/prometheus.yml`](../monitoring/prometheus.yml) | [prometheus.io](https://prometheus.io/docs/guides/multi-target-exporter/) |
| Grafana (provisioning) 12.4.18 | Installe automatiquement la source Prometheus et le dossier de tableaux de bord | [`monitoring/grafana/provisioning/datasources/datasource.yml`](../monitoring/grafana/provisioning/datasources/datasource.yml) | [archive.grafana.com](https://archive.grafana.com/docs/grafana/v11.4/administration/provisioning/) |
| Grafana (requêtes du tableau de bord) 12.4.18 | Génère les panneaux et leurs requêtes PromQL par un script Python | [`monitoring/build_dashboard.py`](../monitoring/build_dashboard.py) | [archive.grafana.com](https://archive.grafana.com/docs/grafana/v11.4/datasources/prometheus/template-variables/) |

## Livraison et interface

| Outil | Ce que le code en fait | Où | Documentation officielle |
|---|---|---|---|
| HTML dialog (MDN, standard HTML) | Confirme la suppression du compte avec showModal(), un formulaire method=dialog et returnValue | [`app/static/app.js`](../app/static/app.js) | [developer.mozilla.org](https://developer.mozilla.org/en-US/docs/Web/API/HTMLDialogElement/returnValue) |
| WAI-ARIA (aria-invalid) | Marque les champs refusés dans les formulaires de l'application et dans le calculateur du site | [`site/src/main.js`](../site/src/main.js) | [developer.mozilla.org](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-invalid) |
| GitHub Actions (versions des actions, permissions, masquage) | Exécute la CI, la livraison et la chaîne MLOps avec des actions officielles et le GITHUB_TOKEN | [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) | [docs.github.com](https://docs.github.com/en/actions/reference/security/secure-use) |
| GitHub Actions (shell: bash et pipefail) | Force shell: bash dans mlops.yml pour que « python … \| tee » fasse échouer la barrière qualité | [`.github/workflows/mlops.yml`](../.github/workflows/mlops.yml) | [docs.github.com](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) |
| GitHub Actions (workflow_call et concurrency) | Rejoue ci.yml depuis cd.yml et annule les exécutions de CI dépassées sur la même branche | [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) | [docs.github.com](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations) |
| GitHub Pages (upload-pages-artifact, deploy-pages) v5.0.0 et v5.0.1, épinglées par SHA | Construit le site puis le publie depuis main | [`.github/workflows/site.yml`](../.github/workflows/site.yml) | [docs.github.com](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages) |
| Dockerfile (étapes multiples, USER, HEALTHCHECK) python:3.13-slim | Installe les dépendances dans une étape de build, puis copie la virtualenv dans une image finale sans root et avec sonde | [`Dockerfile`](../Dockerfile) | [docs.docker.com](https://docs.docker.com/build/building/best-practices/) |
| Docker Compose (depends_on, healthcheck) Compose v2 exigé par start.sh, version | Attend la base en bonne santé, puis la fin réussie de l'import, avant de lancer l'API | [`docker-compose.yml`](../docker-compose.yml) | [docs.docker.com](https://docs.docker.com/reference/compose-file/workload-spec/) |
| Docker Compose (environment, env_file, secrets) Compose v2 | Passe les réglages LLM_* sans valeur pour les prendre du shell ou de .env, et le jeton d'alerte comme secret monté | [`docker-compose.yml`](../docker-compose.yml) | [docs.docker.com](https://docs.docker.com/reference/compose-file/container-spec/) |
| Docker Compose (profiles) Compose v2 | Ne lance le relais Ollama qu'avec le profil « ia », et l'arrête avec le même profil | [`docker-compose.yml`](../docker-compose.yml) | [docs.docker.com](https://docs.docker.com/compose/how-tos/profiles/) |
| Docker (politique restart et signal HUP) Docker Engine, version | Envoie HUP de l'intérieur du conteneur avec exec, au lieu de docker compose kill -s HUP, pour garder le redémarrage automatique | [`scripts/start.sh`](../scripts/start.sh) | [docs.docker.com](https://docs.docker.com/engine/containers/start-containers-automatically/) |
| Ollama (API compatible OpenAI, appel d'outils) | Appelle /v1/chat/completions avec outils, température, max_tokens et reasoning_effort | [`app/chatbot.py`](../app/chatbot.py) | [docs.ollama.com](https://docs.ollama.com/api/openai-compatibility) |
| Ollama (contexte, durée en mémoire, préchargement) | Lance le serveur avec 16 384 jetons de contexte et 3 h en mémoire, puis précharge le modèle | [`scripts/start.ps1`](../scripts/start.ps1) | [docs.ollama.com](https://docs.ollama.com/faq) |
| Swagger UI (swagger-ui-dist) 5.36.0 | Sert /docs sans CDN et coupe l'appel au validateur en ligne avec validatorUrl: null | [`app/static/docs/init.js`](../app/static/docs/init.js) | [swagger.io](https://swagger.io/docs/open-source-tools/swagger-ui/usage/configuration/) |
| CSP (MDN) | Interdit scripts et styles en ligne, par en-tête dans l'application et par balise meta sur le site | [`app/main.py`](../app/main.py) | [developer.mozilla.org](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/style-src) |
| sessionStorage (MDN) | Garde le jeton de renouvellement dans l'onglet et passe un message à travers le rechargement de fin de session | [`app/static/app.js`](../app/static/app.js) | [developer.mozilla.org](https://developer.mozilla.org/en-US/docs/Web/API/Window/sessionStorage) |
| WAI-ARIA APG (onglets) et ARIA in HTML | Fait choisir la méthode du nuage de points par onglets, avec flèches, Home et End | [`site/src/main.js`](../site/src/main.js) | [w3.org](https://www.w3.org/WAI/ARIA/apg/patterns/tabs/) |
| Popover (MDN) | Ouvre le sommaire du site sur téléphone par un bouton, sans script, avec Échap et clic dehors pour le fermer | [`site/build.py`](../site/build.py) | [developer.mozilla.org](https://developer.mozilla.org/en-US/docs/Web/API/Popover_API) |
| navigator.pdfViewerEnabled (MDN) | Ouvre un chapitre dans le cadre si le navigateur sait lire un PDF, sinon dans le lecteur de l'appareil | [`site/src/main.js`](../site/src/main.js) | [developer.mozilla.org](https://developer.mozilla.org/en-US/docs/Web/API/Navigator/pdfViewerEnabled) |
| Dégradés CSS en OKLCH (MDN) | Mélange les couleurs des gravures sans passer par des teintes grises | [`site/src/style.css`](../site/src/style.css) | [developer.mozilla.org](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Values/color-interpolation-method) |
| pypdf (PdfReader) 7.2.0 | Relit les signets des PDF pour écrire la page de chaque chapitre dans rapports/sommaire.json | [`presentation/build_reports.py`](../presentation/build_reports.py) | [pypdf.readthedocs.io](https://pypdf.readthedocs.io/en/stable/modules/PdfReader.html) |
| Clipboard et Web Animations (MDN) | Copie la commande d'installation avec confirmation vocale, et fige la position finale du jeton animé | [`site/src/main.js`](../site/src/main.js) | [developer.mozilla.org](https://developer.mozilla.org/en-US/docs/Web/API/Animation/commitStyles) |
