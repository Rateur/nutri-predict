"""Génère les cinq rapports écrits (E1 à E5) en PDF à partir de la documentation du dépôt.

Chaque rapport : page de garde, sommaire, puis une section par compétence qui reprend la documentation
versionnée (une seule source de vérité : corriger un document met à jour le rapport).
Les diagrammes Mermaid sont rendus si presentation/vendor/mermaid.min.js existe (npm install mermaid).

Lancement : python presentation/build_reports.py   ->   presentation/rapports/NutriPredict-E1.pdf … E5.pdf
"""
import ast
import html
import json
import re
import sys
from datetime import date
from pathlib import Path

import markdown
from pypdf import PdfReader

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_deck import save_outline, to_pdf  # noqa: E402  (même impression PDF que le diaporama)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DOCS = ROOT / "docs"
OUT = HERE / "rapports"
MERMAID = HERE / "vendor" / "mermaid.min.js"
LOGO = DOCS / "brand" / "logo-horizontal.svg"
AUTHOR = "Valentin Périès"
REPO = "github.com/Rateur/nutri-predict"

TITLES = {
    "E1": ("Collecte, stockage et mise à disposition des données", "C1 à C5", "Bloc 1"),
    "E2": ("Veille, benchmark et paramétrage d'un service d'intelligence artificielle", "C6 à C8", "Bloc 2"),
    "E3": ("Exposer, intégrer, monitorer et livrer un modèle d'intelligence artificielle", "C9 à C13", "Bloc 2"),
    "E4": ("Concevoir et réaliser une application intégrant un service d'IA", "C14 à C19", "Bloc 3"),
    "E5": ("Surveiller l'application et résoudre un incident", "C20 et C21", "Bloc 3"),
}


# --------------------------------------------------------------------------- lecture des documents

def doc(path: str, *, keep: list[str] | None = None, drop: list[str] | None = None, shift: int = 1) -> str:
    """Un document Markdown du dépôt, éventuellement réduit à certaines sections de niveau 2, titres décalés."""
    text = (DOCS / path).read_text(encoding="utf-8")
    text = re.sub(r"\A# .*\n", "", text)  # le titre du document est remplacé par celui de la section du rapport
    if keep or drop:
        parts = re.split(r"(?m)^(?=## )", text)
        intro, sections = parts[0], parts[1:]
        title = lambda s: s.splitlines()[0][3:].strip()  # noqa: E731
        if keep:
            sections = [s for s in sections if any(title(s).startswith(k) for k in keep)]
            intro = ""
        if drop:
            sections = [s for s in sections if not any(title(s).startswith(d) for d in drop)]
        text = intro + "".join(sections)
    # lien relatif du dépôt -> texte suivi du chemin (un PDF ne suit pas les liens relatifs)
    text = re.sub(r"\[([^\]]+)\]\((?!https?://)([^)]+)\)", lambda m: m.group(1) if m.group(1).strip("`") in m.group(2)
                  else f"{m.group(1)} (`{Path(m.group(2)).name}`)", text)
    parts = re.split(r"(```.*?```)", text, flags=re.S)  # ne pas décaler les commentaires des blocs de code
    return "".join(part if i % 2 else re.sub(r"(?m)^(#{1,5}) ", lambda m: "#" * (len(m.group(1)) + shift) + " ", part)
                   for i, part in enumerate(parts))


def figure(name: str, caption: str, folder: str = "figures", width: int = 100) -> str:
    path = (DOCS / folder / name).resolve()
    return f'\n<figure style="width:{width}%"><img src="{path.as_uri()}" alt="{html.escape(caption)}"><figcaption>{caption}</figcaption></figure>\n'


def source(path: str, *names: str) -> str:
    """Le code exact de fonctions, classes ou constantes du dépôt (décorateurs compris), en bloc Markdown."""
    text = (ROOT / path).read_text(encoding="utf-8")
    lines, tree = text.splitlines(), ast.parse(text)
    nodes = {n.name: n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    nodes |= {n.targets[0].id: n for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)}
    parts = []
    for name in names:
        node = nodes[name]
        start = min([d.lineno for d in getattr(node, "decorator_list", [])] + [node.lineno]) - 1
        parts.append("\n".join(lines[start:node.end_lineno]))
    return f"\n`{path}`\n\n```python\n" + "\n\n".join(parts) + "\n```\n"


def listing(path: str, lang: str = "yaml") -> str:
    return f"\n```{lang}\n{(ROOT / path).read_text(encoding='utf-8').strip()}\n```\n"


def card() -> dict:
    return json.loads((ROOT / "models" / "bodyfat_card.json").read_text(encoding="utf-8"))


def quality() -> dict:
    return json.loads((ROOT / "data" / "processed" / "quality_report.json").read_text(encoding="utf-8"))


def rules_table(report: dict) -> str:
    rows = [f"| {k.replace('_', ' ').capitalize()} | {v} |" for k, v in report.items() if isinstance(v, int)]
    return "| Règle ou étape | Lignes |\n|---|---|\n" + "\n".join(rows) + "\n"


# --------------------------------------------------------------------------- contenu des rapports

CONTEXT_SHORT = """NutriPredict est un coach nutrition qui apprend des pesées de son utilisateur : il estime la masse grasse
avec un modèle entraîné sur des mesures réelles, mesure la dépense énergétique réelle à partir des pesées (filtre de
Kalman), prévoit l'évolution du poids (modèle de Hall) et répond aux questions par un chatbot qui cite les
recommandations officielles. Le même projet sert de support aux cinq épreuves ; le contexte complet est présenté en E1.
Code, documentation et historique : """ + REPO + "."


def report_e1() -> list[tuple[str, str]]:
    q = quality()
    return [
        ("Présentation du projet", doc("conception/besoins.md", keep=["Contexte", "Acteurs", "Objectifs", "Contraintes"])),
        ("C1 — Extraction automatisée des données", """
| Mode | Source | Script | Résultat |
|---|---|---|---|
| Fichiers | NHANES 2011-2018 (CDC, XPT), Ciqual 2025 (ANSES, xlsx) | `pipeline/extract_nhanes.py`, `extract_ciqual.py` | 22 619 participants avec DXA ; 3 484 aliments |
| API REST | Open Food Facts v2 (code-barres) | `app/off_client.py`, `extract_off.py api` | fiche produit normalisée |
| Big data | Export Parquet Open Food Facts, 4,8 M produits (~6 Go) | `extract_off.py bigdata` (DuckDB) | 30 000 produits français |
| Scraping | Page et PDF des recommandations de Santé publique France | `scrape_guidelines.py` | 126 passages |
| Base de données | Base de l'application (export pseudonymisé) | `extract_app_db.py` | apports quotidiens, entrées du modèle |

Chaque script a un point d'entrée (`python -m pipeline.…`), initialise ses dépendances et connexions, applique ses
règles, gère les erreurs (code de retour non nul, message explicite), puis sauvegarde son résultat dans `data/raw`.
Les téléchargements sont repris en cas d'échec et écrits de façon atomique (fichier `.part` puis renommage).
Le robots.txt de Santé publique France a été vérifié avant le scraping ; le site Ciqual étant en maintenance, le dépôt
officiel de Recherche Data Gouv a été utilisé (Licence Ouverte 2.0). Spécifications techniques : Python 3.13, httpx,
DuckDB, pandas, BeautifulSoup, pypdf ; aucun service payant.
"""),
        ("C2 — Requêtes SQL", """
**Big data (DuckDB sur Parquet distant)** — `pipeline/sql/off_france_top.sql` : sélection des colonnes utiles seulement
(lecture colonnaire par requêtes HTTP partielles), filtre sur `countries_tags` appliqué pendant le scan, exclusion des
fiches obsolètes ou sans données nutritionnelles, tri par scans uniques puis `LIMIT`, extraction d'un nutriment avec
`list_filter` sans dépivotage. Incident résolu : la lecture passait par le résolveur Hugging Face (quota de 3 000
requêtes / 5 min) ; elle passe désormais par le CDN (`docs/incidents/2026-12-05-hf-429.md`).

**Base de l'application** — `pipeline/extract_app_db.py` : jointure `entree_journal` / `utilisateur`,
filtre sur la date servi par l'index `ix_entree_journal_day` (sur 292 000 lignes et sept jours extraits, PostgreSQL
passe d'un parcours complet à l'index ; sur la petite base de démo, il lit la table, ce qui est normal), agrégation `SUM` / `COUNT` par le SGBD,
`HAVING` pour écarter les journées vides ; paramètres liés (`:since`), jamais de concaténation de chaîne.
"""),
        ("C3 — Agrégation et nettoyage", f"""
`pipeline/build_datasets.py` produit trois jeux uniques et versionnés ; chaque règle de rejet est nommée et comptée
dans `data/processed/quality_report.json`. Les valeurs Ciqual sont normalisées (« traces » → 0, « &lt; 0,5 » → moitié
de la limite, virgules décimales, retours à la ligne) ; la cohérence d'Atwater (4 P + 4 G + 9 L + 2 fibres) écarte les
saisies collaboratives incohérentes d'Open Food Facts.

**Jeu NHANES (masse grasse)**

{rules_table(q["bodyfat"])}
**Référentiel d'aliments (Ciqual + Open Food Facts)**

{rules_table({k: v for k, v in q["foods"].items() if k != "par_source"})}
Dépendances et commandes : `requirements-dev.txt` ; `python -m pipeline.build_datasets`. Tests : 15 cas dans
`tests/test_pipeline.py`.
"""),
        ("C4 — Base de données conforme au RGPD",
         "Modélisation Merise complète (MCD, MLD, MPD) et installation de la base : annexe A ; registre des "
         "traitements : annexe B.\n" + doc("donnees/merise.md", keep=["Choix du SGBD", "Sécurité et RGPD"])
         + doc("rgpd/registre-des-traitements.md", keep=["Procédure de tri"])),
        ("C5 — API REST de mise à disposition des données", """
| Point d'accès | Contenu | Accès |
|---|---|---|
| `GET /api/v1/data/foods` | référentiel paginé, filtres source / groupe / Nutri-Score | clé partenaire ou admin |
| `GET /api/v1/data/foods/{id}` | un aliment | idem |
| `GET /api/v1/data/guidelines` | passages des recommandations officielles | idem |
| `GET /api/v1/data/bodyfat` | jeu NHANES nettoyé, filtrable par cycle | idem |

Documentation OpenAPI générée (`/docs`, `/openapi.json`). Authentification : en-tête `X-API-Key` comparé en temps
constant, ou jeton JWT d'un administrateur ; un utilisateur simple reçoit 403. Sécurisation selon le Top 10 OWASP API :
pagination bornée à 100 et limitation de débit (API4), contrôle d'accès par fonction (API5), validation stricte
des paramètres (API3), inventaire versionné `/api/v1` (API9). Tests : sans clé 401, fausse clé 401, utilisateur 403,
partenaire et administrateur 200, `page_size` &gt; 100 refusé.
"""),
    ]


def report_e2() -> list[tuple[str, str]]:
    return [
        ("Le besoin", doc("veille/benchmark-services-ia.md", keep=["1. Le besoin"])),
        ("C6 — Organisation de la veille", doc("veille/organisation.md")),
        ("C6 — Synthèse réglementaire", doc("veille/synthese-reglementaire.md")),
        ("C6 — Synthèse technique", doc("veille/synthese-technique.md")),
        ("C7 — Benchmark des services d'IA", doc("veille/benchmark-services-ia.md", drop=["1. Le besoin"])),
        ("C7 — Veille et banc d'essai des modèles locaux", doc("veille/modeles-locaux.md")),
        ("C8 — Paramétrage du service d'IA", doc("service-ia.md")
         + "\n### Extraits du code\n\nL'appel au service et la boucle d'outils : extraits officiels et bilan fournis d'abord, "
           "4 tours et 5 appels par tour au maximum, blocs de réflexion retirés.\n"
         + source("app/chatbot.py", "call_llm", "llm_answer")
         + "\nLes garde-fous déterministes appliqués avant tout appel au modèle :\n"
         + source("app/chatbot.py", "GUARDRAIL_RULES", "check_guardrails")
         + figure("04-coach.png", "Le coach sur Gemma 4 26B en local : mode affiché, page citée, garde-fou",
                  folder="captures", width=70)),
    ]


def report_e3() -> list[tuple[str, str]]:
    c = card()
    t = c["test"]
    model_table = "| | MAE (points) | RMSE | R² | biais | erreur ≤ 3 points |\n|---|---|---|---|---|---|\n" + "\n".join(
        f"| {label} | {t[k]['mae']:.2f} | {t[k]['rmse']:.2f} | {t[k]['r2']:.3f} | {t[k]['biais']:+.2f} | "
        f"{t[k]['part_erreur_moins_3pts']:.0%} |" for k, label in
        [("modele", "Modèle"), ("rfm", "Formule RFM"), ("deurenberg", "Formule Deurenberg")])
    return [
        ("Le modèle fourni à l'application", f"""
Le modèle estime le % de masse grasse **mesuré par DXA** (NHANES) à partir du sexe, de l'âge, du poids, de la taille et
du tour de taille. Découpage temporel : entraînement 2011-2016 ({c['donnees']['n_entrainement']} adultes), test
2017-2018 ({c['donnees']['n_test']} adultes jamais vus). Sélection par validation croisée 5 plis : gradient boosting
retenu ({c['parametres']}). Intervalle à 90 % (quantile des erreurs hors pli de la validation croisée) : ± {c['interval_90']:.2f} points, couverture
mesurée {c['couverture_test']:.1%}.

{model_table}
""" + figure("bodyfat_pred_vs_dxa.png", "Prédit contre mesuré sur 2017-2018 : modèle (à gauche) et formule RFM")
         + figure("bodyfat_equite.png", "Erreur par sous-groupe : le modèle bat RFM dans chacun", width=85)
         + figure("bodyfat_bland_altman.png", "Bland-Altman : accord entre le modèle et la mesure DXA", width=80)
         + figure("bodyfat_importance.png", "Importance des variables par permutation", width=75)),
        ("Paramètres pris en compte", doc("parametres-pris-en-compte.md")),
        ("C9 — API REST exposant le modèle", """
| Point d'accès | Rôle | Accès |
|---|---|---|
| `POST /api/v1/coach/bodyfat` | masse grasse + intervalle + formule RFM + avertissement hors domaine | JWT, 30/min |
| `GET /api/v1/coach/summary` | bilan : métabolisme, dépense (Kalman), objectif adapté aux antécédents, prévision (Hall) | JWT |
| `POST /api/v1/coach/forecast` | simulateur Hall contre 7 700 kcal | JWT |
| `GET /api/v1/coach/model-card` | fiche publique du modèle | public |
| `POST /api/v1/chat` | chatbot outillé | JWT, 20/min |

Authentification : jeton d'accès de 15 minutes, jeton de renouvellement de 7 jours **avec rotation** ; la réutilisation
d'un jeton déjà échangé révoque toute la famille. Top 10 OWASP : contrôle d'accès par objet (aucun identifiant
d'utilisateur dans les routes), validation stricte (champs inconnus refusés), réponses identiques pour e-mail inconnu
ou mot de passe faux, limitation de débit, en-têtes de sécurité et CSP sans exception. Documentation OpenAPI : `/docs`.
Architecture : FastAPI, modèle chargé au démarrage (joblib), base SQLAlchemy, métriques Prometheus.

### Extraits du code

Le point d'accès du modèle : authentification obligatoire, limitation de débit, schéma d'entrée strict.
""" + source("app/routers/coach.py", "bodyfat")
         + "\nLe renouvellement du jeton, avec rotation et détection de réutilisation :\n"
         + source("app/routers/auth.py", "refresh")),
        ("C10 — Intégration dans l'application", """
L'interface (HTML, CSS et JavaScript sans framework) est branchée sur l'API : bilan, journal, coach, page du modèle,
compte. Une fonction unique `api()` ajoute le jeton, et sur une réponse 401 renouvelle le jeton puis rejoue la
requête une fois ; le jeton de renouvellement est gardé en `sessionStorage` (effacé à la fermeture de l'onglet), le
jeton d'accès en mémoire. Aucune donnée n'est insérée en HTML brut (`textContent`), ce qui ferme la porte aux injections
de script. Accessibilité : libellés, focus visible, graphiques décrits, navigation au clavier. Tests d'intégration :
`tests/test_api.py` et `tests/test_chatbot.py`.
""" + figure("02-bilan.png", "Bilan intégré dans l'application", folder="captures", width=80)),
        ("C11 — Monitoring du modèle", doc("monitoring.md", keep=["Monitoring du modèle", "Test en bac à sable", "Choix des outils"])
         + "\n### Détection de dérive\n\nFenêtre glissante des 200 dernières prédictions comparée aux statistiques "
           "d'entraînement : une variable dont la moyenne s'écarte de plus de 0,5 écart-type déclenche l'alerte.\n"
         + source("app/monitoring.py", "DriftMonitor")
         + figure("05-modele.png", "Page « Le modèle » : performances, équité et limites exposées à l'utilisateur",
                  folder="captures", width=75)),
        ("C12 — Tests automatisés du modèle", doc("tests.md")),
        ("C13 — Chaîne de livraison continue du modèle (MLOps)", """
Fichier `.github/workflows/mlops.yml`. **Déclencheurs** : modification de `data/processed`, `pipeline`, `ml`,
`app/bodyfat.py` ou des dépendances (push et pull request), lancement manuel, et chaque 1er du mois.

| Étape | Commande | Bloquante |
|---|---|---|
| 1. Tests des données | `pytest tests/test_pipeline.py` + validation du jeu d'entraînement | oui |
| 2. Entraînement | `python -m ml.train_bodyfat` (validation croisée, suivi MLflow, registre) | oui |
| 3. Validation | `pytest tests/test_model.py` : battre RFM, couverture de l'intervalle, comportement | oui |
| 4. Rapport | tableau MAE / RMSE / R² / équité dans le résumé et en commentaire de la PR | — |

Le script d'entraînement refuse lui-même de livrer un modèle qui ne bat pas la formule RFM (code retour 1, transmis à la
chaîne par `pipefail`). La comparaison porte sur la formule, pas sur le modèle en service : un recul se lit dans le rapport. Les
artefacts (modèle, fiche, figures, base MLflow) sont joints à l'exécution. Installation et test de la chaîne : il suffit
d'ouvrir une pull request qui modifie un fichier du pipeline ou de lancer le workflow depuis l'onglet Actions.
"""),
    ]


def report_e4() -> list[tuple[str, str]]:
    return [
        ("C14 — Analyse du besoin", doc("conception/besoins.md", drop=["Contexte", "Acteurs", "Objectifs", "Contraintes"])
         + figure("06-profil-antecedents.png", "Profil et antécédents : maquette réalisée", folder="captures", width=70)),
        ("C15 — Cadre technique et preuve de concept", doc("conception/specifications-techniques.md")),
        ("C16 — Coordination agile", doc("gestion-de-projet.md")),
        ("C17 — Développement des composants et des interfaces", """
**Environnement** : Python 3.13, dépendances épinglées, `.env` hors dépôt. **Composants métier** : `app/science.py`
(formules, objectif adapté aux antécédents), `app/kalman.py`, `app/coach_service.py`, `app/chatbot.py`.
**Droits d'accès** : rôles utilisateur / administrateur, clé partenaire, contrôle d'accès par objet.
**Sécurité** : Top 10 OWASP (voir E3) et chiffrement AES-256-GCM des données de santé.
**Éco-conception** : polices système, aucune bibliothèque JavaScript, graphiques SVG générés, interface de moins de
100 Ko, modèle sur CPU en moins de 10 ms. **Accessibilité** : critères RGAA dans chaque user story, textes à 5,2:1 ou
plus (seuil 4,5). **Tests** : composants métier et gestion des accès couverts (voir le plan de tests).

### Extraits du code

Les antécédents médicaux adaptent l'objectif calorique (pas de déficit, ou déficit plafonné) :
""" + source("app/science.py", "calorie_target")
         + "\nLes droits d'accès, déclarés une fois et réutilisés par chaque route :\n"
         + source("app/deps.py", "require_admin", "require_data_access")
         + "\nLes données de santé chiffrées en base (AES-256-GCM), de façon transparente pour le reste du code :\n"
         + source("app/security.py", "EncryptedFloat")
         + figure("01-connexion.png", "Connexion", folder="captures", width=70)
         + figure("03-journal.png", "Journal : recherche d'aliments", folder="captures", width=80)
         + figure("04-coach.png", "Coach : mode affiché, sources citées, garde-fou", folder="captures", width=70)),
        ("C18 — Intégration continue", """
Fichier `.github/workflows/ci.yml`, déclenché à chaque push sur `main`, `dev` et les branches `feature/**`, `fix/**`,
`docs/**`, `chore/**`, et sur les pull requests. Il est réutilisé par la livraison continue.

| Étape | Outil | Bloquante |
|---|---|---|
| Qualité du code | ruff (style, imports, bugbear, sécurité) | oui |
| Tests et couverture ≥ 80 % | pytest + pytest-cov sur un service PostgreSQL 16 | oui |
| Configurations de supervision | promtool, amtool, `docker compose config` | oui |
| Lancement complet sur une machine neuve | `scripts/start.sh`, deux fois ; sauvegarde et restauration | oui |
| Image Docker | construite (buildx, cache) puis démarrée, `/ready` doit répondre | oui |

Les secrets de test sont générés à chaque exécution ; les rapports JUnit et de couverture sont joints. Première
exécution sur `main` (5 décembre 2026) : les quatre étapes d'alors étaient au vert ; le lancement complet a été ajouté ensuite.
"""),
        ("C19 — Livraison continue", """
Fichier `.github/workflows/cd.yml`, déclenché par un tag `vX.Y.Z`. 1) La CI complète est rejouée. 2) **Packaging** :
l'image (Dockerfile en deux étapes, utilisateur non root, contrôle de santé) est construite et publiée sur le registre
GitHub (GHCR) avec les tags version, majeure.mineure et commit. 3) **Livraison** : la release GitHub n'est créée
qu'après un packaging validé, avec la fiche du modèle et la commande de déploiement
(`docker compose pull && docker compose up -d`).
"""),
    ]


def report_e5() -> list[tuple[str, str]]:
    return [
        ("C20 — Surveillance de l'application",
         doc("monitoring.md", keep=["Choix des outils", "Métriques et seuils", "Journalisation"])
         + "\nInstallation, test de la chaîne d'alerte en bac à sable et accessibilité du tableau de bord : annexe A.\n"),
        ("C21 — Résolution d'un incident", doc("incidents/2026-12-05-derive-faux-positif.md")),
        ("Autres incidents traités avec la même méthode", """
- **Alerte sur les erreurs du LLM** : la chaîne a été vérifiée en simulant une panne dans Docker. Les compteurs sont créés
  à 0, comme le conseille Prometheus, les raisons sont bornées et l'alerte porte sur la somme ; elle arrive 30 s après son
  déclenchement. Branche `fix/alerte-llm-muette`, analyse complète en annexe B.
- **Quota de Hugging Face** (HTTP 429) : l'adresse du fichier est résolue une fois, puis lue par le CDN, sous le quota de
  3 000 requêtes par 5 minutes. Branche `fix/off-hf-rate-limit`, test et analyse (`docs/incidents/2026-12-05-hf-429.md`).
- **Recette du coach** : lecture des grands nombres (« 2 630 kcal/j »), choix de l'aliment de base, découpage des extraits.
  Branche `fix/coach-reponses`, six tests de non-régression.
"""),
    ]


BUILDERS = {"E1": report_e1, "E2": report_e2, "E3": report_e3, "E4": report_e4, "E5": report_e5}

# Documents de référence joints après le corps du rapport (hors de la longueur demandée).
ANNEXES = {
    "E2": lambda: [("A — Synthèse de veille de la semaine 49, annotée", doc("veille/digests/2026-S49.md")),
                   ("B — Banc d'essai : résultats bruts", doc("veille/benchmark-llm-local.md"))],
    "E3": lambda: [("A — Chaîne MLOps (.github/workflows/mlops.yml)", listing(".github/workflows/mlops.yml"))],
    "E4": lambda: [("A — Intégration continue (.github/workflows/ci.yml)", listing(".github/workflows/ci.yml")),
                   ("B — Livraison continue (.github/workflows/cd.yml)", listing(".github/workflows/cd.yml")),
                   ("C — Image Docker (Dockerfile)", listing("Dockerfile", "dockerfile"))],
    "E1": lambda: [("A — Modélisation Merise et installation de la base",
                    doc("donnees/merise.md", drop=["Choix du SGBD", "Sécurité et RGPD"])),
                   ("B — Registre des activités de traitement", doc("rgpd/registre-des-traitements.md"))],
    "E5": lambda: [("A — Installation et test de la supervision",
                    doc("monitoring.md", keep=["Installation", "Test en bac à sable", "Accessibilité"])),
                   ("B — Incident : l'alerte sur les erreurs du LLM",
                    doc("incidents/2026-12-05-alerte-llm-muette.md"))],
}


# --------------------------------------------------------------------------- rendu

def to_html(text: str) -> str:
    blocks = []

    def keep_mermaid(match):
        blocks.append(match.group(1))
        return f"\n\nMERMAID{len(blocks) - 1}\n\n"

    text = re.sub(r"```mermaid\n(.*?)```", keep_mermaid, text, flags=re.S)
    # Comme GitHub, accepter une liste collée à la ligne qui la précède (Python-Markdown exige une ligne vide),
    # sans toucher aux blocs de code ni aux lignes de continuation indentées.
    parts = re.split(r"(```.*?```)", text, flags=re.S)
    item = r"[ \t]*(?:[-*+]|\d+\.)[ \t]"
    text = "".join(part if i % 2 else re.sub(rf"(?m)^((?![ \t]|{item}).*\S.*)\n(?={item})", r"\1\n\n", part)
                   for i, part in enumerate(parts))
    body = markdown.markdown(text, extensions=["tables", "fenced_code", "sane_lists"])
    for i, block in enumerate(blocks):
        body = body.replace(f"<p>MERMAID{i}</p>", f'<div class="mermaid{" er" if block.startswith("erDiagram") else ""}">{html.escape(block)}</div>')
    # Coupures propres : une adresse ou un nom long se coupe après / _ . dans un tableau, un long extrait entre deux pages.
    body = re.sub(r"(?s)<td.*?</td>", lambda cell: re.sub(
        r"<code>([^<]{29,})</code>", lambda m: "<code>" + re.sub(r"(?<=[/_.])(?=\w)", "<wbr>", m[1]) + "</code>", cell[0]), body)
    body = re.sub(r"(?s)<pre>(?=(.*?)</pre>)", lambda m: '<pre class="long">' if m[1].count("\n") > 30 else "<pre>", body)
    return body


def render(ep: str) -> str:
    title, comps, bloc = TITLES[ep]
    sections, annexes = BUILDERS[ep](), ANNEXES.get(ep, list)()
    toc = "<ol>" + "".join(f"<li>{html.escape(name)}</li>" for name, _ in sections) + "</ol>"
    if annexes:
        toc += '<p class="annexes">Annexes</p><ul>' + "".join(f"<li>{html.escape(n)}</li>" for n, _ in annexes) + "</ul>"
    body = "".join(f'<section><h2>{html.escape(name)}</h2>{to_html(content)}</section>' for name, content in sections)
    body += "".join(f'<section class="annexe"><h2>Annexe {html.escape(name)}</h2>{to_html(content)}</section>'
                    for name, content in annexes)
    context = "" if ep == "E1" else f'<p class="context">{html.escape(CONTEXT_SHORT)}</p>'
    if not MERMAID.exists():   # sans elle, les schémas sortiraient en texte brut
        raise SystemExit(f"{MERMAID} manque : y déposer mermaid.min.js (https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js)")
    mermaid = (f'<script src="{MERMAID.as_uri()}"></script><script>mermaid.initialize({{startOnLoad: true, theme: "base",'
               f' securityLevel: "strict", fontFamily: "Segoe UI", flowchart: {{nodeSpacing: 18, rankSpacing: 26, padding: 8, wrappingWidth: 150,'
               f' subGraphTitleMargin: {{top: 6, bottom: 14}}}}, er: {{nodeSpacing: 25, rankSpacing: 90}},'
               f' themeVariables: {{fontSize: "19px", primaryColor: "#E3EFDF", primaryBorderColor: "#2B7534", primaryTextColor: "#13221A",'
               f' lineColor: "#55625A", clusterBkg: "#F9FAF6", clusterBorder: "#9CB79A", edgeLabelBackground: "#FFFFFF"}}}});</script>')
    return f"""<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>NutriPredict — {ep}</title>
<style>{(HERE / "report.css").read_text(encoding="utf-8")}</style></head><body>
<div class="cover"><img class="logo" src="{LOGO.as_uri()}" alt="NutriPredict"><p class="ep">{ep}</p><h1>{html.escape(title)}</h1>
<p class="meta">Titre RNCP 37827 « Développeur en intelligence artificielle » — {bloc}, compétences {comps}</p>
<p class="meta">Projet NutriPredict, le coach nutrition qui apprend de vos pesées</p>
<p class="meta">{AUTHOR} — Simplon — session de janvier 2027 — version du {date.today():%d/%m/%Y}</p>
<p class="meta">Dépôt : {REPO}</p></div>
<div class="toc"><h2>Sommaire</h2>{toc}</div>{context}{body}{mermaid}</body></html>"""


def main() -> int:
    OUT.mkdir(exist_ok=True)
    for ep in BUILDERS:
        page = OUT / f"NutriPredict-{ep}.html"
        page.write_text(render(ep), encoding="utf-8")
        to_pdf(page, OUT / f"NutriPredict-{ep}.pdf")
        pdf = PdfReader(OUT / f"NutriPredict-{ep}.pdf")
        _, sections = pdf.outline   # la couverture, puis ses titres de niveau 2 : le sommaire et les sections
        save_outline(ep, len(pdf.pages), [(item.title, pdf.get_destination_page_number(item) + 1)
                                          for item in sections[1:] if not isinstance(item, list)])
        print(f"{ep} -> presentation/rapports/NutriPredict-{ep}.pdf")
    return 0


if __name__ == "__main__":
    sys.exit(main())
