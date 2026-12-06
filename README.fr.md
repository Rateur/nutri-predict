<div align="center">
  <img src=".github/assets/logo.svg" width="112" height="112" alt="">
  <h1>NutriPredict</h1>
  <p>Le coach nutrition qui apprend de vos pesées.</p>
  <p>
    <a href="https://github.com/Rateur/nutri-predict/releases/latest"><img alt="Dernière version" src="https://img.shields.io/github/v/release/Rateur/nutri-predict?style=flat-square&color=2B7534"></a>
    <a href="https://github.com/Rateur/nutri-predict/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/Rateur/nutri-predict/ci.yml?branch=main&style=flat-square&label=CI"></a>
    <a href="https://github.com/Rateur/nutri-predict/actions/workflows/mlops.yml"><img alt="MLOps" src="https://img.shields.io/github/actions/workflow/status/Rateur/nutri-predict/mlops.yml?branch=main&style=flat-square&label=MLOps"></a>
    <img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white">
    <a href="LICENSE"><img alt="Licence MIT" src="https://img.shields.io/github/license/Rateur/nutri-predict?style=flat-square&color=0F2A15"></a>
  </p>
  <p>🇬🇧 <a href="README.md">English</a> · 🇫🇷 <b>Français</b> · <a href="https://nutri-predict.rateur.fr">Site</a></p>
</div>

![NutriPredict en action : le bilan du profil de démonstration fictif affiche 2 630 kcal par jour, estimées sur 46 pesées, là où la formule annonçait 2 890, puis la tendance des pesées et la prévision de Hall ; le coach répond à « combien dois-je manger par jour pour atteindre mon objectif ? » avec les chiffres de l'utilisateur, grâce à Gemma 4 en local ; enfin, la page du modèle et son erreur par groupe](.github/assets/demo.gif)

Les applications de nutrition fixent votre objectif avec une formule, et une formule se trompe souvent de 10 à 20 %. NutriPredict mesure ce que vous dépensez vraiment à partir de vos pesées, estime votre masse grasse avec un modèle entraîné sur de vraies mesures, adapte ses conseils à vos antécédents médicaux et répond à vos questions avec un chatbot qui cite ses sources. Le modèle de langage tourne sur votre ordinateur.

> [!NOTE]
> NutriPredict est mon projet pour le titre RNCP 37827 *Développeur en intelligence artificielle* (Simplon, janvier 2027). C'est aussi une application qui marche et que vous pouvez utiliser pour vous : tout tourne en local, vos données de santé ne quittent jamais votre machine.

## Ce qu'il fait

- **Votre vraie dépense.** Un filtre de Kalman part de la formule et la corrige à chaque pesée, avec une marge d'erreur qui se resserre au fil des jours.
- **La masse grasse au mètre ruban.** Un modèle entraîné sur 9 281 adultes dont la masse grasse a été mesurée par DXA, puis testé sur 2 426 autres : 15 % plus précis que la formule publiée RFM.
- **Un objectif sans danger.** Jamais sous 1 200 / 1 500 kcal, au plus 1 % du poids perdu par semaine, et des conseils adaptés au diabète, à l'hypertension, à la thyroïde, à la grossesse ou à un trouble alimentaire passé.
- **Une prévision réaliste.** Le modèle dynamique de Hall (NIH) : la perte ralentit à mesure que le corps s'adapte, contrairement à la règle des 7 700 kcal.
- **30 222 aliments.** Ciqual 2025 (ANSES) et Open Food Facts, par nom ou par code-barres.
- **Un coach qui n'invente pas de chiffres.** Il appelle les outils de l'application, cite la page des recommandations officielles et passe la main dans les situations médicales.

| Journal | Coach | Le modèle |
|---|---|---|
| ![Le journal avec la recherche d'aliments](docs/captures/03-journal.png) | ![Le coach qui répond avec Gemma 4 en local, une page citée et un garde-fou santé](docs/captures/04-coach.png) | ![La page du modèle : précision, erreur par groupe, limites](docs/captures/05-modele.png) |

## Demander au coach

Le coach répond à partir de vos propres données. Par exemple :

- « Quelle est ma dépense réelle ? » Il lit vos pesées.
- « Combien dois-je manger par jour pour atteindre mon objectif ? »
- « Combien de calories dans 150 g de riz blanc cuit ? » Il cherche l'aliment dans Ciqual.
- « Combien de fois par semaine faut-il manger du poisson ? » Il cite la recommandation officielle et renvoie à sa page.
- « Si je mange 300 kcal de moins par jour, combien je pèserai dans 3 mois ? » Il fait tourner le modèle de Hall.
- « J'ai un tour de taille de 92 cm : quelle est ma masse grasse ? » Il appelle le modèle de masse grasse.

Les questions hors nutrition reçoivent un refus poli. Les troubles alimentaires, la grossesse, les mineurs et les objectifs extrêmes sont repérés avant que le modèle de langage ne lise la question, et reçoivent une orientation plutôt qu'un objectif calorique.

## Le lancer

### Avec Docker, en une commande

```powershell
.\scripts\start.ps1        # Windows
```

```bash
bash scripts/start.sh      # Linux, macOS, WSL
```

Le script vérifie Docker et crée `.env` avec des secrets aléatoires au premier lancement. Il démarre ensuite PostgreSQL, importe les 30 222 aliments et le profil de démonstration, puis lance l'application, Prometheus, Alertmanager, une sonde blackbox et Grafana depuis l'[image publiée](https://github.com/Rateur/nutri-predict/releases). Enfin, il vérifie que tout répond et affiche les adresses. Sous Windows, il ouvre aussi le navigateur et garde une fenêtre qui montre les requêtes de l'application en direct. Tout écoute uniquement sur `127.0.0.1`, et la base n'est pas publiée du tout.

Le modèle de langage reste hors de Docker, sur la machine elle-même. Le script Windows démarre [Ollama](https://ollama.com) avec Gemma 4 26B sur la carte graphique, et un petit relais permet à l'application de le joindre. Dans un conteneur, Ollama serait limité par la mémoire de la machine virtuelle WSL ; sur la machine, il profite du GPU et de toute la RAM.

Options utiles :
- `-SansIA` (`--sans-ia`) : le coach répond avec les mêmes chiffres, sans texte généré.
- `-Modele gemma4:12b-it-qat` (`--modele`) : un modèle plus petit.
- `-Build` (`--build`) : reconstruit l'image depuis votre code.

> [!TIP]
> Si Docker tourne dans WSL avec le pare-feu UFW actif, le script affiche les deux règles étroites à ajouter une fois : l'une laisse le navigateur joindre l'application, l'autre laisse l'application joindre le relais. Ports `8000` ou `3000` déjà pris ? Réglez `NUTRI_PORT` et `GRAFANA_PORT` dans `.env`.

### Sauvegarder et restaurer

À chaque lancement, le script sauvegarde la base dans `sauvegardes/` : au plus une fois par jour, gardée 30 jours, jamais commitée. À la main, depuis le dossier du projet (sous Windows, précédez de `wsl`) :

```bash
bash scripts/sauvegarde.sh
bash scripts/restauration.sh      # la plus récente ; demande de taper RESTAURER
```

La restauration se fait en une seule transaction, après une copie de sécurité. Les comptes effacés depuis la sauvegarde le sont de nouveau.

> [!IMPORTANT]
> Gardez une copie de `.env` (au moins `ENCRYPTION_KEY`, `POSTGRES_PASSWORD` et `DEMO_PASSWORD`) dans un gestionnaire de mots de passe : sans `ENCRYPTION_KEY`, une sauvegarde rend tailles, poids et antécédents illisibles, et c'est voulu. Une copie hors de la machine se fait sur un support chiffré. Pour transmettre le projet, utilisez `git archive`, jamais un zip du dossier, qui contiendrait `.env` et `sauvegardes/`.

### Sans Docker

Sous Windows, `.\scripts\demo.ps1` lance l'application avec SQLite sur `localhost:8010`, Ollama compris. Partout, avec Python 3.12 :

```bash
python -m venv .venv && source .venv/bin/activate   # Windows : .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                                 # remplir les secrets (voir les commentaires)
python -m pipeline.import_db && python -m app.seed_demo
uvicorn app.main:app                                 # http://localhost:8000, API sur /docs
```

## Quel modèle de langage

Sept modèles ouverts ont répondu aux huit questions de la démo en passant par le vrai chatbot, sur une RTX 4070 de 8 Go :

| Modèle | Bon outil | Chiffres exacts | Latence médiane |
|---|---|---|---|
| **Gemma 4 26B** | 8/8 | 8/8 | 10,6 s |
| Gemma 4 12B | 8/8 | 8/8 | 12,3 s |
| Ministral 3 8B | 8/8 | 7/8 | 9,1 s |
| Qwen 3.6 35B | 5/8 | 5/8 | 6,7 s |

Plus gros n'est pas mieux : Qwen 3.6 sautait les outils et a même inventé un objectif calorique. Tous les résultats : [docs/veille/modeles-locaux.md](docs/veille/modeles-locaux.md). Sans carte graphique, le même code fonctionne avec l'API de Mistral.

## Versions

- **[2.3](https://github.com/Rateur/nutri-predict/releases/tag/v2.3.0)** : une sonde alerte quand la base ne répond plus ; la base est sauvegardée à chaque lancement et gardée 30 jours, et une restauration réapplique les effacements ; la purge RGPD tourne à chaque démarrage.
- **[2.2](https://github.com/Rateur/nutri-predict/releases/tag/v2.2.0)** : une commande lance tout (`start.ps1`, `start.sh`) ; tout tourne dans Docker sauf le modèle de langage, qui reste sur la machine pour utiliser sa carte graphique.
- **[2.1](https://github.com/Rateur/nutri-predict/releases/tag/v2.1.0)** : l'identité verte, [le site](https://nutri-predict.rateur.fr), ce README en deux langues, et chaque page d'une citation groupée vérifiée.
- **[2.0](https://github.com/Rateur/nutri-predict/releases/tag/v2.0.0)** : refait sur des données mesurées : le modèle de masse grasse, le filtre de Kalman, la prévision de Hall, les antécédents médicaux, le coach avec ses outils et ses garde-fous, la supervision et la CI/CD.
- **[1.0](https://github.com/Rateur/nutri-predict/releases/tag/v1.0.0)** (octobre 2026) : la première version, sur des données simulées. Conservée pour l'historique.

Le travail est suivi carte par carte sur le [Kanban du projet](https://github.com/users/Rateur/projects/4), avec la branche, l'épreuve et les compétences de chaque carte.

## Comment c'est construit

<p>
  <img alt="Python" src="https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white">
  <img alt="scikit-learn" src="https://img.shields.io/badge/scikit--learn-F7931E?style=flat-square&logo=scikitlearn&logoColor=white">
  <img alt="MLflow" src="https://img.shields.io/badge/MLflow-0194E2?style=flat-square&logo=mlflow&logoColor=white">
  <img alt="DuckDB" src="https://img.shields.io/badge/DuckDB-FFF000?style=flat-square&logo=duckdb&logoColor=black">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white">
  <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-4169E1?style=flat-square&logo=postgresql&logoColor=white">
  <img alt="Ollama" src="https://img.shields.io/badge/Ollama-000000?style=flat-square&logo=ollama&logoColor=white">
  <img alt="Prometheus" src="https://img.shields.io/badge/Prometheus-E6522C?style=flat-square&logo=prometheus&logoColor=white">
  <img alt="Grafana" src="https://img.shields.io/badge/Grafana-F46800?style=flat-square&logo=grafana&logoColor=white">
  <img alt="Docker" src="https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white">
  <img alt="GitHub Actions" src="https://img.shields.io/badge/GitHub_Actions-2088FF?style=flat-square&logo=githubactions&logoColor=white">
</p>

Un pipeline transforme des données ouvertes (NHANES, Ciqual, Open Food Facts, Santé publique France) en jeux propres, chaque règle de rejet comptée. Le modèle est entraîné avec scikit-learn et suivi dans MLflow ; il n'est livré que s'il bat la formule publiée. Un seul service FastAPI sert le modèle, les calculs, le chatbot et une interface HTML/CSS/JS de moins de 100 Ko ; tout, sauf le modèle de langage, tourne dans Docker Compose. Prometheus, Alertmanager et Grafana surveillent l'ensemble.

- **125 tests**, 87 % de couverture, exécutés sur PostgreSQL en CI.
- **CI/CD** : lint, tests, règles d'alerte vérifiées, image construite et démarrée ; une chaîne MLOps qui réentraîne et valide le modèle ; un tag publie l'image et la version.
- **Sécurité** : jetons de 15 minutes avec rotation, contrôle d'accès par objet, données de santé chiffrées en AES-256-GCM, CSP stricte, image non root, Top 10 OWASP API et LLM.
- **Supervision** : la chaîne d'alerte est testée de bout en bout dans Docker. Elle a révélé deux vrais incidents, chacun [documenté](docs/incidents) avec son correctif et son test de non-régression.

## Pour le jury

| Épreuve | Compétences | Rapport |
|---|---|---|
| E1 · Collecter, stocker et mettre à disposition les données | C1 à C5 | [E1.pdf](presentation/rapports/NutriPredict-E1.pdf) |
| E2 · Veille, benchmark, service d'IA | C6 à C8 | [E2.pdf](presentation/rapports/NutriPredict-E2.pdf) |
| E3 · Exposer, intégrer, monitorer et livrer le modèle | C9 à C13 | [E3.pdf](presentation/rapports/NutriPredict-E3.pdf) |
| E4 · Concevoir et réaliser l'application | C14 à C19 | [E4.pdf](presentation/rapports/NutriPredict-E4.pdf) |
| E5 · Surveiller et résoudre un incident | C20, C21 | [E5.pdf](presentation/rapports/NutriPredict-E5.pdf) |

La [matrice des compétences](docs/competences.md) relie chacune des 21 compétences à sa preuve. Le [diaporama](presentation/NutriPredict-soutenance.pdf) et les [notes orateur](presentation/NutriPredict-notes-orateur.pdf) sont chronométrés pour 80 minutes.

## Confidentialité

Votre poids, vos mensurations et vos antécédents sont chiffrés en base. Avec un modèle de langage local, rien ne quitte votre machine. L'application n'a aucun traceur, ne garde pas le texte des conversations, et vous permet de tout exporter ou supprimer depuis la page de votre compte.

## Contribuer

NutriPredict est open source sous licence MIT : forkez-le, apprenez-en, faites-le vôtre. Issues et pull requests sont bienvenues : voir [CONTRIBUTING.md](CONTRIBUTING.md#contribuer), et [SECURITY.md](SECURITY.md) pour signaler une faille en privé. Les agents de code commencent par [AGENTS.md](AGENTS.md).

## Licence

[MIT](LICENSE). Données : NHANES (domaine public, CDC), Ciqual ([Licence Ouverte 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/), ANSES), Open Food Facts ([ODbL](https://opendatacommons.org/licenses/odbl/1-0/)), recommandations de Santé publique France.

NutriPredict donne des estimations à titre d'information. Il ne remplace pas un médecin ni un diététicien.

Réalisé par [Valentin Périès](https://valentinperies.fr), en recherche d'une alternance de deux ans en IA. Si NutriPredict vous aide, une étoile aide d'autres personnes à le trouver.
