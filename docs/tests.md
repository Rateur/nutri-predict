# Stratégie et plan de tests (C9, C12, C17, C18)

**768 tests automatisés** (pytest), exécutés à chaque push par la CI sur **PostgreSQL 16**, et en local sur SQLite.
Couverture de lignes : **90 %**, avec un seuil bloquant à **80 %** (`fail_under` dans `pyproject.toml`).

## Environnement de test

- Python 3.13, `pip install -r requirements-dev.txt`.
- `tests/conftest.py` crée une base SQLite temporaire et des secrets éphémères **avant** l'import de l'application :
  aucun secret réel, aucune donnée réelle de personne.
- Services externes simulés : LLM (réponses scriptées via `httpx.MockTransport`), Open Food Facts (fonction remplacée),
  flux RSS (contenu fixe). Les tests ne dépendent pas du réseau.
- Les parcours pilotent Chrome avec Playwright : obligatoires en CI, sautés en local si Chrome n'est pas installé.

```bash
pytest                         # toute la suite
pytest --cov --cov-report=html # couverture ligne par ligne dans htmlcov/
pytest tests/test_model.py     # seulement le modèle
```

La couverture est calculée par `pytest-cov` (coverage.py) sur `app/`, `pipeline/` et `ml/`. Sont exclus, et testés
autrement : le script d'entraînement (exécuté et validé par la chaîne MLOps) et les deux scripts d'extraction réseau
(exécutés en conditions réelles, résultats contrôlés par les tests de données).

## Cas de test par partie

| Partie visée | Fichier | Périmètre | Stratégie |
|---|---|---|---|
| **Données : nettoyage** | `test_pipeline.py` (15) | Conversion des valeurs Ciqual (« traces », « < 0,5 », virgules), règles de rejet NHANES et aliments, cohérence d'Atwater, découpage des recommandations, en-têtes Excel multilignes | Petits jeux construits à la main avec un cas par règle ; on vérifie la ligne gardée **et** le compteur de rejet |
| **Données : validation du jeu d'entraînement** | `test_model.py` (2) | Schéma, absence de manques, unicité, bornes (18-59 ans, 3-65 %), 4 cycles, > 10 000 lignes | Assertions sur le fichier versionné, rejouées dans la chaîne MLOps avant l'entraînement |
| **Modèle : préparation** | `test_model.py` (2) | Variables dérivées (IMC, taille / tour de taille), formules RFM et Deurenberg | Valeurs calculées à la main |
| **Modèle : qualité** | `test_model.py` (3) | MAE < RFM et < 3 points, R² > 0,75, couverture de l'intervalle à 90 % entre 85 et 95 %, fiche cohérente avec l'artefact | Sur le **test temporel 2017-2018**, jamais vu à l'entraînement |
| **Modèle : comportement** | `test_model.py` (3) | Plus de tour de taille donne plus de masse grasse ; femme > homme à mesures égales ; sortie bornée avec intervalle | Tests directionnels (invariance et monotonie attendues par la physiologie) |
| **Science** | `test_science.py` (16) | Équations de métabolisme, objectif avec planchers, adapté aux antécédents et sans déficit sous un IMC de 18,5, Hall contre 7 700, filtre de Kalman (précision, rétrécissement de l'intervalle, jours manquants) | Valeurs publiées ; trajectoires **simulées** par le modèle de Hall uniquement pour vérifier que le filtre retrouve une valeur connue |
| **Base de données** | `test_database.py` (52) | Chiffrement au repos, hachage scrypt, unicité d'une pesée par jour, contraintes CHECK, import idempotent, purge RGPD et sa simulation, mise à niveau d'une base existante, index de l'extraction, extraction SQL pseudonymisée, registre RGPD cohérent avec ce qui tourne (purge par `init`, rotation des sauvegardes), 38 recherches d'aliments dont le premier résultat est imposé | Base réelle (SQLite en local, PostgreSQL en CI), vidée avant et après chaque test |
| **API : authentification** | `test_api.py` (6) | Inscription (consentement, affectation de masse refusée), connexion uniforme et limitée, rotation et réutilisation des jetons, déconnexion, jetons expirés ou forgés | Client HTTP de test sur l'application complète |
| **API : accès et droits** | `test_api.py` (5) + `test_monitoring.py` (1) | Contrôle par objet (BOLA), clé partenaire, débit limité sur chaque route de données, rôle admin, pagination, webhook d'alertes | Un test par règle d'autorisation, cas autorisé **et** refusé |
| **API : composants métier** | `test_api.py` (17) | Profil et antécédents chiffrés, poids visé en maigreur refusé, pesées, journal, export, effacement, masse grasse, bilan, prévision, fiche du modèle, aliments (aliment de base d'abord, ponctuation et quantités ignorées), aliment par identifiant, code-barres (cache, service en panne), `/docs` sans internet et avec la même CSP | Scénarios complets ; services externes simulés |
| **Chatbot** | `test_chatbot.py` (577) | BM25, garde-fous (152 formulations à risque, 120 questions ordinaires qui doivent passer, antécédent de trouble alimentaire), échange compté sans le compte quand un garde-fou répond, rappel de sortie selon le plancher de la personne, aucune prévision de perte en maigreur, insister ne contourne pas un garde-fou, une seule prévision de poids donnée au modèle, prévision demandée calculée seulement si la phrase est comprise en entier, dans les limites de santé du bilan, prévision demandée (« 300 kcal de moins, dans 3 mois ») calculée par l'application, mode de secours (une question sur un aliment n'y devient pas une question d'objectif), boucle d'appels d'outils, aucune identité envoyée, repli sur erreur 402, garde-fou de sortie, validation des entrées, pages inventées retirées, seules les pages citées affichées, outil de masse grasse lu dans le profil, au plus 5 appels d'outils par tour, citations groupées vérifiées, Ollama joint depuis Docker compté comme modèle local, arguments d'outil illisibles menant au mode secours | LLM simulé, contenu des requêtes inspecté |
| **Clients externes** | `test_clients.py` (11) | Validation des codes-barres, normalisation Open Food Facts, erreurs HTTP, redirection Hugging Face résolue une fois (incident du 05/12), profil de démonstration identique à toute date, critères du banc d'essai comparés au calcul | `httpx.MockTransport` |
| **Monitoring** | `test_monitoring.py` (10) | Score de dérive bas puis haut, hors domaine, webhook, règles et tableau de bord cohérents avec les métriques, chaque job cité par une règle existe, pile d'appels gardée dans les journaux JSON, aucun mot de passe ni e-mail dans les journaux d'erreur, **non-régression des deux incidents du 05/12** | Métriques lues dans le registre Prometheus |
| **Veille** | `test_veille.py` (2) | Lecture RSS et Atom, filtrage par thème et date, flux en panne | Flux fixes |
| **Scripts de lancement** | `test_scripts.py` (1) | La fenêtre de `start.ps1` se rebranche sur le journal de l'API quand celle-ci redémarre (sinon WSL et la pile s'arrêtent) ; un avertissement de Docker n'arrête pas le script | Lecture du script |
| **Lancement et MLOps** | `test_deploiement.py` (5) | Un seul fil pour le modèle, conteneur au fuseau de Paris, profil de démo recréé à chaque lancement, supervision relançable après rechargement, barrière MLOps qui bloque vraiment (`pipefail`) | Lecture des fichiers de configuration |
| **Interface web** | `test_interface.py` (8) | Un seul renouvellement de jeton quand plusieurs appels reçoivent 401 (sinon déconnexion) ; page rechargée à chaque fin de session (rien ne passe d'un compte à l'autre) ; suppression de compte toujours reconfirmée ; non-régression de l'audit WCAG 2.2 ([accessibilite.md](accessibilite.md)) : focus jamais supprimé, tableaux larges défilants sans colonne masquée, erreurs reliées à leurs champs et validation native à l'inscription, graphiques nommés par leurs chiffres, contrastes du Nutri-Score et des graphiques calculés depuis le CSS | Lecture de `app/static` |
| **Parcours dans Chrome** | `test_parcours.py` (24) | Du premier compte au premier bilan ; une saisie en cours n'est jamais effacée par un chargement, une pesée jamais enregistrée sur un autre jour (minuit passé, onglet laissé ouvert, autre fuseau) ; panne dite en clair, sans perte ; aucune consigne de pesée avec un antécédent de trouble alimentaire ; double clic, recherche lente, petit téléphone | Playwright pilote la vraie interface contre la vraie API ; réponses retenues ou coupées pour provoquer chaque cas |
| **Site de présentation** | `test_site.py` (8) | Nuage de points : chaque point porte toutes les méthodes, chaque onglet dit son écart moyen, aucun `.hidden` sur du SVG ; mentions légales (hébergeur cité, page liée) ; le profil de démonstration est dit fictif ; chiffres du site sourcés (courbe de Hall calculée par `app/science.py`) ; trajet d'une question fidèle aux règles du coach, réponse du garde-fou mot pour mot ; commandes d'installation complètes, un bloc par système ; chaque arrêt du menu mène à une section ; les rapports s'ouvrent à la bonne page | Rendu du site par `site/build.py` |

## Dans la CI

| Étape | Outil | Bloquant |
|---|---|---|
| Qualité du code | ruff (style, imports, bugbear, sécurité bandit) | oui |
| Tests + couverture ≥ 80 % | pytest, pytest-cov, PostgreSQL 16 | oui |
| Règles d'alerte et configurations | promtool (syntaxe, et 5 cas rejoués par `promtool test rules`), amtool, `docker compose config`, shellcheck | oui |
| Lancement complet sur une machine neuve | `scripts/start.sh --build --sans-ia`, deux fois (idempotent), purge par `init`, sonde de `/ready` à 1 | oui |
| Sauvegarde et restauration | une seule sauvegarde automatique, droits 700/600, antécédent absent en clair, rotation à 30 jours, perte totale, archive corrompue, effacement RGPD réappliqué | oui |
| Image Docker construite et démarrée | buildx, `curl /ready` | oui |
| Données → entraînement → validation | chaîne MLOps (`mlops.yml`) | oui (barrière : battre RFM) |

La barrière MLOps compare le modèle à la formule publiée, pas au modèle en service : un recul par rapport à la version
précédente se lit dans la fiche du modèle et dans le rapport, avant la fusion.

Rapports produits : JUnit XML et couverture XML (artefacts), tableau récapitulatif dans le résumé d'exécution GitHub,
rapport d'évaluation du modèle en commentaire de la pull request.
