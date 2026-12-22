# Monitoring de l'application et du modèle

Couvre C11 (monitorer le modèle) et C20 (surveiller l'application). La chaîne complète :

```mermaid
flowchart LR
    API["API FastAPI<br/>/metrics"] -->|collecte 15 s| P[Prometheus]
    B["Sonde blackbox"] -->|"/ready : API + base, 60 s"| API
    P -->|collecte de la sonde| B
    P -->|règles alerts.yml| AM[Alertmanager]
    AM -->|webhook + jeton| W["/api/v1/ops/alerts<br/>journal JSON + compteur"]
    P --> G["Grafana<br/>tableau de bord temps réel"]
    API -->|logs JSON structlog| L[(journaux du conteneur)]
```

## Choix des outils

| Besoin | Outil retenu | Pourquoi | Écartés |
|---|---|---|---|
| Collecte de métriques | **Prometheus** (+ `prometheus-fastapi-instrumentator`) | Standard ouvert, modèle « pull », gratuit, langage PromQL pour les seuils | Datadog (payant, données hors UE), CloudWatch (lié à AWS) |
| Restitution temps réel | **Grafana** | Tableaux de bord provisionnés en code, rafraîchissement 10 s, descriptions de panneaux pour l'accessibilité | Kibana (stack ELK trop lourde pour un seul service) |
| Alertes | **Alertmanager** | Regroupement, déduplication, alertes résolues ; webhook vers l'application | Alertes Grafana (moins de contrôle sur le regroupement) ; Discord : recette ci-dessous, non activé (démo hors ligne) ; pont maison de HealthAI (nom d'hôte faux, pertes silencieuses) |
| Sonde boîte noire | **blackbox-exporter** sur `/ready` | Mesure ce que vit l'utilisateur : l'API répond **et** joint sa base (`SELECT 1`). Sans identifiant ni accès à la base, 4 Mo de mémoire | Sonde du modèle local (fausse alerte en `--sans-ia` ; couvert par `start.sh` et `ErreursLLM`) ; `/health` (doublon de `up`) ; site public et certificat (démo hors ligne, certificat géré par Cloudflare) ; postgres-exporter (un secret et un rôle de plus pour une base de 28 Mo ; s'il est ajouté un jour : rôle dédié membre de `pg_monitor`, jamais le compte de l'application) ; cAdvisor et node-exporter (montages hôte larges, mal pris en charge sous WSL2) |
| Journalisation | **structlog** (JSON) | Logs analysables par machine, un identifiant de requête par ligne (`X-Request-ID`) | logging texte brut |
| Dérive des données | **Score maison** dans l'API (fenêtre glissante) | 40 lignes, sans dépendance, temps réel | Evidently (rapports hors ligne, dépendance lourde) — gardé pour une analyse ponctuelle de l'export |

## Métriques et seuils d'alerte

| Métrique | Ce qu'elle mesure | Seuil d'alerte | Justification du seuil |
|---|---|---|---|
| `up{job="nutripredict-api"}` | L'API répond à la collecte | = 0 pendant 1 min | Toute indisponibilité est visible par l'utilisateur |
| `probe_success{job="api-prete"}` | L'API répond **et** joint sa base (sonde de `/ready` toutes les 60 s) | = 0 pendant 2 min, API vivante | Deux sondes en échec écartent une lenteur isolée ; si l'API est arrêtée, c'est `ApiIndisponible` qui part, une seule alerte |
| `http_requests_total{status="5xx"}` / total (hors sonde) | Taux d'erreurs serveur | > 5 % sur 5 min, pendant 5 min | En dessous, quelques erreurs isolées (client qui coupe, redémarrage) ; au-dessus, panne réelle |
| `http_request_duration_seconds` p95 (hors chat et sonde) | Latence ressentie | > 500 ms pendant 10 min | Les routes répondent en < 50 ms en local ; 500 ms dégrade nettement l'interface |
| `nutripredict_login_failures_total` | Échecs de connexion | > 30 en 5 min | La limite est de 5 essais/min/IP : 30 échecs = plusieurs IP, force brute distribuée possible |
| `nutripredict_external_api_errors_total` | Erreurs Open Food Facts | > 10 en 15 min | Service tiers : on prévient sans paniquer, la recherche par nom reste disponible |
| `nutripredict_prediction_latency_seconds` p95 | Temps d'inférence du modèle | > 100 ms pendant 5 min | Inférence normale < 10 ms ; ×10 signale un problème de ressources |
| `nutripredict_input_drift_score{feature}` | Dérive des entrées vs entraînement | > 0,5 écart-type pendant 30 min | 0,5 σ est un effet « moyen » (Cohen) : la population servie ne ressemble plus à NHANES |
| `nutripredict_out_of_domain_total` / prédictions | Entrées hors domaine (âge > 59 ans, mesures extrêmes) | > 20 % sur 30 min | Au-delà, l'intervalle de confiance affiché n'est plus garanti pour une part notable des utilisateurs |
| `nutripredict_chat_requests_total{fallback="true"}` | Réponses du chatbot sans LLM | > 30 % pendant 15 min (clé configurée) | Le mode secours est normal sans clé ; avec une clé, 30 % de replis = fournisseur en panne ou crédits épuisés |
| `nutripredict_llm_errors_total{reason}` | Erreurs d'appel au LLM, par raison bornée (connexion, délai, http, réponse invalide), séries créées à 0 au démarrage | > 5 en 10 min, toutes raisons confondues | Une erreur isolée (délai) est tolérée ; 5 en 10 min est un incident. Voir l'[incident du 05/12](incidents/2026-12-05-alerte-llm-muette.md) |
| `nutripredict_llm_tokens_total` | Consommation du LLM | > 500 000 jetons / h | Garde-fou budgétaire : un usage normal est de l'ordre de 2 000 jetons par question |
| `nutripredict_bodyfat_predicted_pct` | Distribution des sorties du modèle | suivi visuel | Un glissement de la médiane signale un problème d'unité ou de saisie |
| `nutripredict_guardrail_triggers_total{kind}` | Garde-fous santé déclenchés | suivi visuel | Indicateur d'usage sensible (troubles alimentaires, grossesse…) |
| `nutripredict_alerts_received_total` | Alertes reçues par le webhook | — | Preuve que la boucle d'alerte fonctionne de bout en bout |

Les règles sont dans [`monitoring/alerts.yml`](../monitoring/alerts.yml), vérifiées par `promtool` dans la CI, qui
rejoue aussi les cas de [`monitoring/alerts.test.yml`](../monitoring/alerts.test.yml) (`promtool test rules` : base
arrêtée, API arrêtée, sonde arrêtée, erreurs de la seule sonde, dérive des entrées).
Un test (`tests/test_monitoring.py`) échoue si une règle ou un panneau cite une métrique que l'application ne publie pas.

## Monitoring du modèle (C11)

- **Performance** : mesurée à l'entraînement sur un test temporel (2017-2018) et comparée à la formule RFM ; la CI bloque
  la livraison si le modèle ne la bat plus (`tests/test_model.py`). La fiche du modèle est publiée par `GET /api/v1/coach/model-card`.
- **Stabilité des données** : score de dérive par variable (âge, poids, taille, tour de taille, part de femmes) sur les
  200 dernières prédictions, comparé aux statistiques d'entraînement enregistrées dans `models/bodyfat_card.json`.
- **Santé du système** : latence d'inférence, taux d'erreurs, disponibilité.
- **Déclencheurs de réentraînement** : alerte `DeriveDesEntrees` pendant plus de 24 h, ou part hors domaine > 20 %, ou
  nouvelle vague NHANES publiée. Procédure : `python -m pipeline.extract_app_db` (export pseudonymisé) pour analyser la
  population servie, puis `python -m ml.train_bodyfat` ; la CI MLOps rejoue les tests de données et de qualité.

## Journalisation

Chaque requête produit une ligne JSON : méthode, route, statut, durée, identifiant de requête. **Jamais** de corps de
requête, de jeton ni de donnée de santé dans les journaux (RGPD). Les exceptions non gérées sont journalisées avec leur
pile d'appels et l'identifiant de requête, renvoyé à l'utilisateur dans la réponse d'erreur pour faciliter le support.

## Installation

```bash
bash scripts/start.sh           # sous Windows : .\scripts\start.ps1 (lance aussi Ollama)
```

Le script crée `.env` avec des secrets aléatoires au premier lancement, démarre toute la pile, vérifie que l'API est
en bonne santé et joignable, puis affiche les adresses. Ports réglables dans `.env` : `NUTRI_PORT`, `GRAFANA_PORT`.

| Service | Adresse |
|---|---|
| Application | http://127.0.0.1:8000 |
| Prometheus (règles et alertes : onglet *Alerts*) | http://127.0.0.1:9090 |
| Alertmanager | http://127.0.0.1:9093 |
| Grafana (dossier *NutriPredict*) | http://127.0.0.1:3000 |

Tous les ports ne sont publiés que sur `127.0.0.1` ; la base n'est pas publiée du tout.

## Test en bac à sable

1. Démarrer la pile (`bash scripts/start.sh --sans-ia`).
2. `python monitoring/simulate_traffic.py --url http://localhost:8000` : 40 prédictions sur des profils proches de
   l'entraînement (score de dérive bas), puis 40 sur des profils plus âgés et plus lourds (score > 0,5).
3. Dans Prometheus, l'alerte `DeriveDesEntrees` passe en *pending* puis *firing* après 30 min (pour une démonstration
   rapide, ramener temporairement `for: 30m` à `for: 1m`).
4. Alertmanager l'envoie au webhook : elle apparaît dans `GET /api/v1/ops/alerts` (administrateur), dans le journal JSON
   (`docker compose logs api | grep alerte`) et dans le panneau *Alertes reçues* de Grafana.

### Test de bout en bout d'une panne du LLM (5 décembre 2026, Docker dans WSL)

Toute la pile est construite et démarrée, puis l'API est configurée avec une adresse de LLM injoignable ; toutes les
vérifications se font depuis les conteneurs.

| Étape | Résultat |
|---|---|
| Construction et démarrage des 5 services | 76 s la première fois ; API `healthy`, utilisateur `nutri` (non root) |
| Import des données, profil de démonstration | 30 222 aliments, `/ready` : modèle `bodyfat-20261205-534fb15` chargé |
| 8 questions au coach, LLM injoignable | 8 réponses en mode secours ; `nutripredict_llm_errors_total{reason="connexion"} 8` |
| Alerte `ErreursLLM` | *firing* dans Prometheus, regroupée par Alertmanager, **reçue par le webhook 30 s après son début** |
| Grafana | base `ok`, tableau de bord « NutriPredict — supervision » provisionné |

Le premier passage de ce test a révélé que l'alerte ne partait pas : voir
l'[incident du 05/12](incidents/2026-12-05-alerte-llm-muette.md). Note d'environnement : en réseau WSL « mirrored »,
les conteneurs de construction n'ont pas de résolution DNS ; l'image est alors construite avec `network: host`.

### Test d'une base arrêtée (5 décembre 2026, Docker dans WSL)

Pile lancée par `scripts/start.sh`, coach sur le modèle local, aucun trafic utilisateur pendant le test.

| Étape | Résultat |
|---|---|
| Sonde `blackbox` démarrée | `probe_success{job="api-prete"} = 1` ; 4,4 Mo de mémoire (`docker stats --no-stream`) |
| `docker compose stop db` à 20:26:27 | l'API reste `up` pour Prometheus : sans la sonde, rien ne se déclenchait |
| `ApiNonPrete` | *firing* à 20:29:20 (2 min 53 s), **seule alerte** ; reçue par le webhook de l'API à 20:29:50 |
| `docker compose start db` | sonde de nouveau à 1, alerte résolue |

Premier passage : la sonde tournait, mais Prometheus ne la collectait pas. Ses fichiers sont montés depuis le dépôt et
`docker compose up` ne recrée pas un conteneur inchangé : une mise à jour des règles n'atteignait pas une pile déjà en
marche. `start.sh` envoie désormais `SIGHUP` à Prometheus et Alertmanager, qui relisent leur configuration. Le signal part
de l'intérieur du conteneur (`docker compose exec … kill -HUP 1`) : avec `docker compose kill -s HUP`, Docker considère le
conteneur comme arrêté à la main et ne le relance plus. Vérifié le 22 décembre 2026 : rechargé, puis tué, il redémarre.

### Quand l'API elle-même tombe

`ApiIndisponible` est envoyée au webhook de l'API, donc à un service arrêté. Alertmanager retente l'envoi sans
limite de durée (`RetryStage`, `MaxElapsedTime = 0`) : la notification arrive **après** le retour de l'API, dans le
journal JSON. Mesuré le 22 décembre 2026 (Prometheus 3.13.7, Alertmanager 0.35.1) : API arrêtée à 13:00:14, alerte visible
dans Alertmanager à 13:01:36, API relancée à 13:02:25, notification `firing` reçue à 13:03:02. Pendant la panne, l'alerte se lit dans Alertmanager
(http://127.0.0.1:9093) et dans l'onglet *Alerts* de Prometheus. Limites connues :
- la liste `GET /api/v1/ops/alerts` est en mémoire et repart à zéro au redémarrage ;
- une alerte déjà résolue avant toute notification réussie n'est jamais envoyée (règle de déduplication d'Alertmanager).

Un récepteur hors de l'application lève ces limites : c'est l'objet de la recette suivante.

### Ajouter un récepteur hors de l'application (production)

Recette pour Discord, non activée : la démo est hors ligne.
1. `monitoring/alertmanager-discord.yml` : copie d'`alertmanager.yml`, avec dans le même récepteur
   `discord_configs: [{webhook_url_file: /etc/alertmanager/discord_webhook_url, send_resolved: true}]` (les deux
   intégrations partent en parallèle).
2. `docker-compose.discord.yml` : pour `alertmanager`, `command: [--config.file=/etc/alertmanager/alertmanager-discord.yml,
   --storage.path=/alertmanager]`, le montage du fichier et le secret `discord_webhook_url` (`environment: DISCORD_WEBHOOK_URL`).
3. Dans `.env` seulement : `COMPOSE_FILE=docker-compose.yml:docker-compose.discord.yml` et `DISCORD_WEBHOOK_URL=…`.

Pièges vérifiés le 5 décembre 2026 sur Alertmanager v0.28.0 :
- variable absente de `.env` : Compose refuse de démarrer ;
- fichier absent ou vide : `amtool check-config` passe et Alertmanager démarre, puis chaque envoi Discord échoue et est
  compté (`alertmanager_notifications_failed_total{integration="discord"}`), sans bloquer le webhook de l'application.

## Accessibilité du tableau de bord

Palette lisible par les daltoniens (bleu, orange, magenta, gris), seuils tracés en pointillés sur les graphiques,
description textuelle sur chaque panneau, unités explicites. Le tableau de bord est généré par
[`monitoring/build_dashboard.py`](../monitoring/build_dashboard.py) : il est relu et versionné comme du code.
