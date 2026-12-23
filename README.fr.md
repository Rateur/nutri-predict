<div align="center">
  <img src=".github/assets/logo.svg" width="112" height="112" alt="">
  <h1>NutriPredict</h1>
  <p>Le coach nutrition qui apprend de vos pesées.</p>
  <p>
    <a href="https://github.com/Rateur/nutri-predict/releases/latest"><img alt="Dernière version" src="https://img.shields.io/github/v/release/Rateur/nutri-predict?style=flat-square&color=2B7534"></a>
    <a href="https://github.com/Rateur/nutri-predict/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/Rateur/nutri-predict/ci.yml?branch=main&style=flat-square&label=CI"></a>
    <a href="https://github.com/Rateur/nutri-predict/actions/workflows/mlops.yml"><img alt="MLOps" src="https://img.shields.io/github/actions/workflow/status/Rateur/nutri-predict/mlops.yml?branch=main&style=flat-square&label=MLOps"></a>
    <a href="LICENSE"><img alt="Licence MIT" src="https://img.shields.io/github/license/Rateur/nutri-predict?style=flat-square&color=0F2A15"></a>
  </p>
  <p>🇬🇧 <a href="README.md">English</a> · 🇫🇷 <b>Français</b> · <a href="https://nutri-predict.rateur.fr">Site</a></p>
</div>

![NutriPredict en action : le bilan du profil de démonstration fictif affiche 2 630 kcal par jour, estimées sur 46 pesées, là où la formule annonçait 2 890, puis la tendance des pesées et la prévision de Hall ; le coach répond à « combien dois-je manger par jour pour atteindre mon objectif ? » avec les chiffres de l'utilisateur, grâce à Gemma 4 en local ; enfin, la page du modèle et son erreur par groupe](.github/assets/demo.gif)

Les applications de nutrition fixent votre objectif avec une formule, et même la plus fiable se trompe de plus de 10 % pour un adulte sur quatre à huit ([Frankenfield, 2013](https://pubmed.ncbi.nlm.nih.gov/23631843/)). NutriPredict mesure ce que vous dépensez vraiment à partir de vos pesées, estime votre masse grasse avec un modèle entraîné sur de vraies mesures, adapte ses conseils à vos antécédents médicaux et répond à vos questions avec un chatbot qui cite ses sources. Le modèle de langage tourne sur votre ordinateur.

> [!NOTE]
> NutriPredict est mon projet pour le titre RNCP 37827 *Développeur en intelligence artificielle* (Simplon, janvier 2027) : voir [Pour le jury](#pour-le-jury). C'est aussi une application qui marche et que vous pouvez utiliser pour vous : tout tourne en local, vos données de santé ne quittent jamais votre machine.

## Ce qu'il fait

- **Votre vraie dépense.** Un filtre de Kalman part de la formule et la corrige avec vos pesées et vos repas, avec une marge d'erreur qui se resserre au fil des jours.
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
powershell -ExecutionPolicy Bypass -File scripts\start.ps1   # Windows
```

```bash
bash scripts/start.sh      # Linux, WSL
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

Sous Windows, `.\scripts\demo.ps1` lance l'application avec SQLite sur `localhost:8010`, Ollama compris. Partout, avec Python 3.13 :

```bash
python -m venv .venv && source .venv/bin/activate   # Windows : .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                                 # remplir les secrets (voir les commentaires)
python -m pipeline.import_db && python -m app.seed_demo
uvicorn app.main:app                                 # http://localhost:8000, API sur /docs
```

## Comment c'est construit

```mermaid
flowchart LR
    accTitle: Comment NutriPredict est construit
    accDescr: Les données ouvertes passent par un pipeline Python et DuckDB vers PostgreSQL et vers un modèle scikit-learn suivi dans MLflow. Un seul service FastAPI fait tourner le modèle, les calculs, l'interface et le coach. Les garde-fous du coach passent avant le modèle de langage, Gemma 4 sur Ollama, qui appelle les outils du service. Prometheus, Alertmanager et Grafana surveillent le service. Tout tourne dans Docker Compose, sauf le modèle de langage.

    data["Données ouvertes"] --> pipeline["Pipeline<br/>Python, DuckDB"]
    pipeline --> train["Entraînement<br/>scikit-learn, MLflow"]
    pipeline -->|"30 222 aliments"| db[("PostgreSQL 16")]
    train -->|"s'il bat RFM"| api["FastAPI<br/>Kalman, Hall, masse grasse"]
    api <--> db
    api --> guard["Garde-fous"] --> llm["Gemma 4<br/>Ollama, sur la machine"]
    llm -.->|"outils"| api
    sup["Prometheus, Alertmanager,<br/>Grafana, sonde"] --> api
```

Un pipeline transforme des données ouvertes (NHANES, Ciqual, Open Food Facts, Santé publique France) en jeux propres, chaque règle de rejet comptée. Le modèle est entraîné avec scikit-learn et suivi dans MLflow ; il n'est livré que s'il bat la formule publiée. Un seul service FastAPI sert le modèle, les calculs, le chatbot et une interface HTML/CSS/JS de moins de 100 Ko ; tout, sauf le modèle de langage, tourne dans Docker Compose. Prometheus, Alertmanager et Grafana surveillent l'ensemble.

```mermaid
flowchart LR
    accTitle: Intégration et livraison continues
    accDescr: À chaque push et pull request, ruff, puis pytest sur PostgreSQL 16 avec au moins 80 % de couverture, puis un lancement complet par start.sh sur une machine neuve et une image Docker qui doit démarrer et répondre. Les configurations de supervision et les scripts sont vérifiés en parallèle. Un tag de version relance la CI, puis publie l'image sur GHCR et la release GitHub. Un changement des données ou du modèle, et le 1er de chaque mois, réentraînent et valident le modèle.

    push["Push, pull request"] --> ruff --> tests["pytest sur PostgreSQL 16<br/>couverture ≥ 80 %"]
    push --> configs["promtool, amtool,<br/>shellcheck"]
    tests --> launch["start.sh sur une machine neuve<br/>sauvegarde, restauration"]
    tests --> image["Image Docker<br/>elle démarre et répond"]
    tag["Tag v*"] --> ci["Même CI"] --> ghcr["Image sur GHCR"] --> release["Release GitHub"]
    change["Données ou ml/ modifiés,<br/>1er du mois"] --> mlops["Tests des données, entraînement,<br/>validation, rapport"]
```

- **768 tests**, 90 % de couverture, exécutés sur PostgreSQL en CI. Chaque exécution est publique dans [Actions](https://github.com/Rateur/nutri-predict/actions).
- **Sécurité** : jetons de 15 minutes avec rotation, contrôle d'accès par objet, données de santé chiffrées en AES-256-GCM, CSP stricte, image non root, Top 10 OWASP API et LLM.
- **Supervision** : la chaîne d'alerte est testée de bout en bout dans Docker. Trois vrais incidents, dont deux trouvés grâce à elle, sont [documentés](docs/incidents) avec leur correctif et leur test de non-régression.

## Quel modèle de langage

Sept modèles ouverts ont répondu aux huit questions de la démo en passant par le vrai chatbot, sur une RTX 4070 de 8 Go :

| Modèle | Bon outil | Réponses conformes | Latence médiane |
|---|---|---|---|
| **Gemma 4 26B** | 8/8 | 8/8 | 7,8 s |
| Ministral 3 8B | 8/8 | 8/8 | 6,5 s |
| Gemma 4 12B | 8/8 | 8/8 | 9,4 s |
| gpt-oss 20B | 8/8 | 6/8 | 7,6 s |

Conforme : le chiffre est celui du calcul de l'application ou de la recommandation officielle. Trois modèles répondent juste partout. Gemma 4 26B est retenu : 8/8 dans les deux dernières séries de mesures. Plus gros n'est pas mieux : Ministral 8B fait 8/8, gpt-oss 20B 6/8. Tous les résultats : [docs/veille/modeles-locaux.md](docs/veille/modeles-locaux.md). Sans carte graphique, le même code fonctionne avec l'API de Mistral.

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

Votre poids, vos mensurations et vos antécédents sont chiffrés en base. Avec un modèle de langage local, aucune donnée de santé ne quitte votre machine ; seul un code-barres inconnu est cherché sur Open Food Facts. L'application n'a aucun traceur, ne garde pas le texte des conversations, et vous permet de tout exporter ou supprimer depuis la page de votre compte.

## Versions

- **[2.4.0](https://github.com/Rateur/nutri-predict/releases/tag/v2.4.0)** : le coach part de votre bilan, et la prévision demandée (« 300 kcal de moins, dans 3 mois ») est calculée par l'application, jamais par le modèle de langage. Les aliments courants sortent en premier dans la recherche, le premier jour est guidé, et un chargement lent n'efface plus la saisie du Journal. Les rapports se lisent sur le site.
- **[2.3.3](https://github.com/Rateur/nutri-predict/releases/tag/v2.3.3)** : une relecture complète du projet. Les garde-fous du coach reconnaissent les formulations courantes, aucune perte n'est proposée sous un IMC de 18,5, rien ne passe d'un compte à l'autre, et `/docs` marche sans internet.
- **[2.3.2](https://github.com/Rateur/nutri-predict/releases/tag/v2.3.2)** : l'interface ne déconnecte plus l'utilisateur quand deux appels renouvellent la session en même temps (le Journal, 15 minutes après la connexion).
- **[2.3.1](https://github.com/Rateur/nutri-predict/releases/tag/v2.3.1)** : l'interface corrigée après un audit d'accessibilité WCAG 2.2 (focus visible, erreurs affichées et reliées aux champs, lisible à 320 px, graphiques nommés par leurs chiffres) ; en mode secours, une question sur un aliment n'est plus prise pour une question d'objectif.
- **[2.3](https://github.com/Rateur/nutri-predict/releases/tag/v2.3.0)** : une sonde alerte quand la base ne répond plus ; la base est sauvegardée à chaque lancement et gardée 30 jours, et une restauration réapplique les effacements ; la purge RGPD tourne à chaque démarrage.
- **[2.2](https://github.com/Rateur/nutri-predict/releases/tag/v2.2.0)** : une commande lance tout (`start.ps1`, `start.sh`) ; tout tourne dans Docker sauf le modèle de langage, qui reste sur la machine pour utiliser sa carte graphique.
- **[2.1](https://github.com/Rateur/nutri-predict/releases/tag/v2.1.0)** : l'identité verte, [le site](https://nutri-predict.rateur.fr), ce README en deux langues, et chaque page d'une citation groupée vérifiée.
- **[2.0](https://github.com/Rateur/nutri-predict/releases/tag/v2.0.0)** : refait sur des données mesurées : le modèle de masse grasse, le filtre de Kalman, la prévision de Hall, les antécédents médicaux, le coach avec ses outils et ses garde-fous, la supervision et la CI/CD.
- **[1.0](https://github.com/Rateur/nutri-predict/releases/tag/v1.0.0)** (octobre 2026) : la première version, sur des données simulées. Conservée pour l'historique.

Le travail est suivi carte par carte sur le [Kanban du projet](https://github.com/users/Rateur/projects/4), avec la branche, l'épreuve et les compétences de chaque carte.

## Contribuer

NutriPredict est open source sous licence MIT : forkez-le, apprenez-en, faites-le vôtre. Issues et pull requests sont bienvenues : voir [CONTRIBUTING.md](CONTRIBUTING.md#contribuer), et [SECURITY.md](SECURITY.md) pour signaler une faille en privé. Les agents de code commencent par [AGENTS.md](AGENTS.md).

## Licence

[MIT](LICENSE). Données : NHANES (domaine public, CDC), Ciqual ([Licence Ouverte 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/), ANSES), Open Food Facts ([ODbL](https://opendatacommons.org/licenses/odbl/1-0/)), recommandations de Santé publique France.

NutriPredict donne des estimations à titre d'information. Il ne remplace pas un médecin ni un diététicien.

Réalisé par [Valentin Périès](https://valentinperies.fr), en recherche d'une alternance de deux ans en IA. Si NutriPredict vous aide, une étoile aide d'autres personnes à le trouver.
