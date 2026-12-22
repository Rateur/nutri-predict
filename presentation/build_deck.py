"""Génère le diaporama de soutenance et les notes orateur chronométrées, en HTML puis en PDF.

- presentation/NutriPredict-soutenance.pdf : les diapositives (16:9), à projeter.
- presentation/NutriPredict-notes-orateur.pdf : pour chaque diapositive, ce qu'il faut dire, sa durée et l'heure
  de passage ; le script vérifie que chaque épreuve tombe exactement sur sa durée (15, 15, 20, 20 et 10 min).

Lancement : python presentation/build_deck.py
"""
import html
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FIG = "../docs/figures"


def local_rows() -> list[list[str]]:
    """Lignes du banc d'essai des modèles locaux, triées du meilleur au moins bon."""
    rows = json.loads((HERE.parent / "docs" / "veille" / "benchmark-llm-local.json").read_text(encoding="utf-8"))
    score = lambda r: (int(r["exactes"].split("/")[0]), int(r["bon_outil"].split("/")[0]), -r["latence_mediane_s"])  # noqa: E731
    out = []
    for r in sorted(rows, key=score, reverse=True):
        name = r["modele"] if r["modele"] != "gemma4:26b" else "<strong>gemma4:26b</strong>"
        name += f" (coach {r['coach']})" if "coach" in r else ""
        out.append([name, f"{str(r['taille_disque_go']).replace('.', ',')} Go", r["bon_outil"], r["exactes"],
                    f"{str(r['latence_mediane_s']).replace('.', ',')} s"])
    return out


LOCAL_ROWS = local_rows()
CAP = "../docs/captures"
DURATIONS = {"E1": 15 * 60, "E2": 15 * 60, "E3": 20 * 60, "E4": 20 * 60, "E5": 10 * 60}
TITLES = {"E1": "E1 — Collecte, stockage et mise à disposition des données",
          "E2": "E2 — Veille, benchmark et paramétrage d'un service d'IA",
          "E3": "E3 — Exposer, intégrer, monitorer et livrer le modèle",
          "E4": "E4 — Concevoir et réaliser l'application",
          "E5": "E5 — Surveiller l'application et résoudre un incident"}

e = html.escape


# --------------------------------------------------------------------------- briques de mise en page

def ul(*items):
    return "<ul>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>"


def cols(*blocks, ratio=None):
    style = f' style="grid-template-columns:{ratio}"' if ratio else ""
    return f'<div class="cols"{style}>' + "".join(f"<div>{b}</div>" for b in blocks) + "</div>"


def img(src, alt, cls=""):
    return f'<img class="{cls}" src="{src}" alt="{e(alt)}">'


def table(head, rows, cls=""):
    th = "".join(f"<th>{h}</th>" for h in head)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<table class="{cls}"><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>'


def flow(*steps):
    parts = []
    for i, (title, sub) in enumerate(steps):
        if i:
            parts.append('<div class="arrow">→</div>')
        parts.append(f'<div class="step"><strong>{title}</strong><span>{sub}</span></div>')
    return '<div class="flow">' + "".join(parts) + "</div>"


def stat(value, label):
    return f'<div class="stat"><span class="value">{value}</span><span class="label">{label}</span></div>'


def stats(*items):
    return '<div class="stats">' + "".join(stat(v, lab) for v, lab in items) + "</div>"


def code(text):
    return f"<pre>{e(text)}</pre>"


def note(text):
    return f'<p class="callout">{text}</p>'


S = []


def slide(ep, comp, title, seconds, body, notes, kind=""):
    S.append({"ep": ep, "comp": comp, "title": title, "sec": seconds, "body": body, "notes": notes, "kind": kind})


# =========================================================================== E1 (15 min)

slide("E1", "", "NutriPredict", 30, f"""
<p class="subtitle">Le coach nutrition qui apprend de vos pesées</p>
<p class="meta-line">Titre RNCP 37827 « Développeur en intelligence artificielle » — session de janvier 2027</p>
<p class="meta-line">Valentin Périès — Simplon</p>""",
      "Bonjour. Je vais vous présenter NutriPredict, un coach nutrition qui apprend des pesées de son utilisateur. "
      "La présentation suit les cinq épreuves dans l'ordre du référentiel, de E1 à E5, avec deux démonstrations.", "title")

slide("E1", "", "Déroulé des 80 minutes", 30, table(
    ["Épreuve", "Compétences", "Durée"],
    [["E1 Données", "C1 → C5", "15 min"], ["E2 Veille, benchmark, service d'IA", "C6 → C8", "15 min"],
     ["E3 Modèle : exposition, intégration, MLOps", "C9 → C13", "20 min, démo"],
     ["E4 Application", "C14 → C19", "20 min, démo"], ["E5 Monitoring et incident", "C20 → C21", "10 min"]]),
      "Voici le déroulé : quinze minutes sur les données, quinze sur la veille et le service d'IA, vingt sur le modèle "
      "avec une démonstration, vingt sur l'application avec une démonstration, et dix sur le monitoring et un incident réel.")

slide("E1", "C1", "Un projet fondé sur des mesures", 75, cols(
    "<h2>Les données</h2>" + ul("Masse grasse <strong>mesurée</strong> par DXA sur 11 707 adultes (NHANES)",
                                "Test sur une enquête entière, 2017-2018, jamais vue par le modèle",
                                "30 222 aliments nettoyés, chaque rejet nommé et compté"),
    "<h2>La méthode</h2>" + ul("Une référence publiée à battre : la formule RFM (2018)",
                               "Une dépense apprise sur les <strong>vraies pesées</strong> de l'utilisateur",
                               "Chaque paramètre justifié ; les <strong>antécédents médicaux</strong> adaptent les conseils")),
      "Avant d'entrer dans le détail, voici ce qui fonde le projet : des mesures. La masse grasse vient d'une absorptiométrie, "
      "l'examen de référence, sur plus de onze mille adultes. Le modèle est testé sur une enquête entière qu'il n'a jamais vue, "
      "et il doit battre une formule scientifique publiée pour être livré. La dépense de l'utilisateur est apprise sur ses vraies "
      "pesées, et chaque paramètre est justifié, jusqu'aux antécédents médicaux qui adaptent les conseils.")

slide("E1", "C1", "Le besoin", 90, cols(
    ul("Les applications calculent l'objectif avec une <strong>formule</strong> (Mifflin-St Jeor)",
       "Même la plus fiable se trompe de plus de 10 % pour 1 adulte sur 4 à 8 (Frankenfield 2013)",
       "L'utilisateur ne perd pas « comme prévu »… et abandonne",
       "<strong>Karim, 29 ans</strong> : « je mange ce que l'appli dit et je ne perds rien »"),
    table(["Acteurs", "Rôle"], [["Utilisateur adulte", "profil, pesées, repas, questions"],
                                ["Partenaire", "API de données (clé)"], ["Administrateur", "alertes"],
                                ["Sources ouvertes", "CDC, ANSES, OFF, SPF"], ["LLM", "local (démo) ou Mistral AI (hébergé)"]])),
      "Le besoin : les applications calculent un objectif avec une formule, et même la plus fiable se trompe de plus "
      "de 10 % pour un adulte sur quatre à huit. L'utilisateur, comme Karim dans mes personas, suit l'objectif, ne perd pas, et abandonne. "
      "Les acteurs : l'utilisateur, un partenaire qui consomme l'API de données, un administrateur qui reçoit les alertes, "
      "les fournisseurs de données ouvertes et le modèle de langage : local pour la démonstration, Mistral en version hébergée.")

slide("E1", "C1", "Objectifs, contraintes, budget et planning", 60, cols(
    table(["Objectifs fonctionnels", "Objectifs techniques"],
          [["Dépense réelle ± incertitude", "Modèle qui bat une formule publiée"],
           ["Objectif calorique sûr", "API REST sécurisée, OpenAPI"],
           ["Prévision de poids réaliste", "Monitoring, CI/CD, conteneur"],
           ["Chatbot sourcé, sans invention", "Données de santé chiffrées, RGPD"]]),
    ul("<strong>Budget</strong> : 0 € en développement et pour la démo locale ; version hébergée sans données réelles : ~5 €/mois et ~5 € de crédits Mistral (production : hébergeur HDS)",
       "<strong>Planning</strong> : 6 lots, de la refonte de décembre à la soutenance",
       "<strong>Équipe</strong> : 1 personne (PO + dev), formateur et jury parties prenantes",
       "<strong>Contraintes</strong> : RGPD art. 9, AI Act art. 50, RGAA AA")),
      "Les objectifs, en fonctionnel et en technique. Côté budget : zéro euro en développement et pour la démonstration, qui tourne "
      "sur mon PC ; environ cinq euros par mois et cinq euros de crédits Mistral pour une version hébergée sans données réelles ; de vraies "
      "données exigeraient un hébergeur certifié HDS. Six lots de travail, et trois contraintes réglementaires : RGPD, "
      "AI Act et accessibilité.")

slide("E1", "C1", "Cinq modes d'extraction, un pipeline", 60, flow(
    ("Fichiers", "NHANES (XPT, CDC)<br>Ciqual 2025 (xlsx, ANSES)"), ("API REST", "Open Food Facts<br>produit par code-barres"),
    ("Scraping", "Santé publique France<br>page + PDF officiel"), ("Big data", "Parquet OFF 4,8 M produits<br>DuckDB"),
    ("Base de données", "export SQL de l'appli<br>pseudonymisé")) + ul(
    "Chaque script : point d'entrée, initialisation, règles, gestion d'erreurs, sauvegarde, versionné",
    "Téléchargement avec reprises et écriture atomique (fichier .part puis renommage)"),
      "Le critère C1 demande cinq modes d'extraction : fichiers, API REST, scraping, big data et base de données. "
      "Je les ai tous, chacun dans un script avec un point d'entrée, l'initialisation des connexions, la gestion d'erreurs et "
      "la sauvegarde. Les téléchargements se font avec reprises et écriture atomique pour ne jamais laisser un fichier corrompu.")

slide("E1", "C1", "Fichiers et API REST", 60, cols(
    "<h2>NHANES (CDC)</h2>" + ul("4 cycles 2011-2018, 3 tables : démographie, mesures, DXA",
                                  "Jointure sur l'identifiant de participant", "22 619 participants avec DXA") +
    "<h2>Ciqual 2025 (ANSES)</h2>" + ul("Site en maintenance → <strong>dépôt officiel Recherche Data Gouv</strong>",
                                         "3 484 aliments, Licence Ouverte 2.0"),
    "<h2>Open Food Facts, API v2</h2>" + ul("Code-barres validé (8 à 14 chiffres) avant l'appel",
                                             "Hôte fixe : pas d'URL fournie par l'utilisateur (OWASP API7)",
                                             "Pause de 0,7 s : sous la limite de 100 requêtes/min",
                                             "Même client dans le pipeline et dans l'application")),
      "Pour les fichiers : NHANES, quatre cycles, trois tables jointes sur l'identifiant de participant. Pour Ciqual, le site de "
      "l'ANSES était en maintenance : je suis passé par le dépôt officiel sur Recherche Data Gouv, qui est en plus la version 2025. "
      "L'API Open Food Facts est interrogée avec un code-barres validé avant l'appel et un hôte fixe, ce qui évite les attaques par "
      "redirection de requête, et en respectant leur limite de débit.")

slide("E1", "C1 · C2", "Big data : 4,8 millions de produits en SQL", 75, cols(code(
    """SELECT code,
  coalesce(list_filter(product_name,
    lambda x: x.lang = 'fr')[1].text, ...) AS name,
  list_filter(nutriments,
    lambda n: n.name = 'energy-kcal')[1]."100g" AS kcal,
  ...
FROM read_parquet($source)
WHERE list_contains(countries_tags, 'en:france')
  AND coalesce(obsolete, false) = false
ORDER BY unique_scans_n DESC
LIMIT $limit"""), ul(
    "Fichier Parquet de ~6 Go lu <strong>à distance</strong> par DuckDB",
    "<strong>Lecture en colonnes</strong> : seules les colonnes citées sont téléchargées",
    "Filtre sur le pays appliqué <strong>pendant le scan</strong>",
    "Tri par scans uniques : les produits réellement consommés",
    "30 000 produits français en ~30 s"), ratio="1.25fr 1fr"),
      "Le big data : l'export complet d'Open Food Facts, 4,8 millions de produits, environ six gigaoctets en Parquet. "
      "DuckDB l'interroge en SQL sans le télécharger : grâce au format colonnaire, seules les colonnes citées transitent, "
      "et le filtre sur la France est appliqué pendant la lecture. list_filter extrait un nutriment d'un tableau de structures "
      "sans dépivoter. On garde les trente mille produits français les plus scannés, en une trentaine de secondes.")

slide("E1", "C2", "SQL sur la base de l'application", 45, cols(code(
    """SELECT j.user_id, j.day, COUNT(*) AS n_entrees,
       ROUND(SUM(j.kcal)) AS kcal, ...
FROM entree_journal AS j
JOIN utilisateur AS u ON u.id = j.user_id
WHERE j.day >= :since
GROUP BY j.user_id, j.day
HAVING SUM(j.kcal) > 0"""), ul(
    "Jointure : chaque ligne est rattachée à un compte existant",
    "Index sur <code>day</code>, la colonne filtrée : utile quand l'historique dépasse la période extraite",
    "Agrégation par le SGBD : seules les lignes agrégées transitent",
    "Identifiant remplacé par un <strong>hachage salé</strong> (sel hors dépôt)")),
      "Le cinquième mode est la base de l'application : une requête qui agrège les apports par utilisateur et par jour. "
      "La jointure rattache chaque ligne à un compte, l'index sur la date évite de tout lire quand l'historique grossit (sur la petite base de démo, PostgreSQL lit la table, et c'est normal), l'agrégation est faite par le "
      "SGBD, et l'identifiant est remplacé par un hachage salé : l'export sert au suivi de dérive sans exposer de compte.")

slide("E1", "C3", "Nettoyage : chaque rejet est nommé et compté", 90, cols(
    table(["NHANES", "lignes"], [["brutes", "22 619"], ["scan DXA incomplet", "− 2 976"], ["hors 18-59 ans", "− 6 350"],
                                ["mesure manquante", "− 1 586"], ["<strong>finales</strong>", "<strong>11 707</strong>"]]),
    table(["Aliments (Ciqual + OFF)", "lignes"], [["brutes", "33 484"], ["nom manquant ou générique", "− 696"],
                                                ["énergie manquante", "− 1 947"], ["macros manquantes", "− 138"],
                                                ["incohérence d'Atwater (OFF)", "− 343"], ["autres règles", "− 138"],
                                                ["<strong>finales</strong>", "<strong>30 222</strong>"]])) +
      note("Ciqual : « traces » → 0, « &lt; 0,5 » → moitié de la limite, virgules, retours à la ligne. "
           "Atwater : 4 P + 4 G + 9 L + 2 fibres doit approcher l'énergie déclarée."),
      "Le nettoyage produit un jeu unique par usage. Chaque règle de rejet a un nom et un compteur, écrits dans un rapport "
      "de qualité : on sait exactement ce qui a été retiré et pourquoi. Exemple marquant : la cohérence d'Atwater. "
      "Quatre kilocalories par gramme de protéines et de glucides, neuf pour les lipides : si l'énergie déclarée par un "
      "contributeur d'Open Food Facts s'en écarte de plus de 25 %, c'est une erreur de saisie, 343 produits écartés. "
      "Ciqual a ses propres conventions : traces, valeurs sous le seuil de détection, que je normalise.")

slide("E1", "C4", "Modèle de données Merise", 105, cols(
    flow(("UTILISATEUR", "e-mail, mot de passe haché,<br>consentement santé"), ("PROFIL", "0,1 — 1,1"))
    + flow(("MESURE", "1 par jour, chiffrée"), ("ENTRÉE JOURNAL", "valeurs recopiées"), ("ALIMENT", "0,n — 0,1"))
    + ul("MCD → MLD → MPD : le MPD est le code SQLAlchemy, DDL PostgreSQL généré",
         "Contraintes portées par la base : unicités, CHECK, clés étrangères",
         "Suppression en cascade = droit à l'effacement en une opération"),
    ul("<strong>PostgreSQL</strong> en production : intégrité, ACID, données de santé",
       "<strong>SQLite</strong> en développement et tests",
       "MongoDB écarté : données très reliées",
       "Journal des prédictions <strong>isolé</strong>, sans identifiant",
       "Import idempotent : 30 222 aliments, relançable sans doublon")),
      "La base suit la méthode Merise : un utilisateur a zéro ou un profil, se pèse au plus une fois par jour, consigne des "
      "repas qui pointent ou non vers un aliment du référentiel. Les valeurs nutritionnelles sont recopiées dans le journal : "
      "corriger le référentiel ne réécrit pas l'historique. Le modèle physique est le code SQLAlchemy, et le script PostgreSQL "
      "est généré à partir de lui. J'ai choisi PostgreSQL pour l'intégrité et les transactions, essentielles avec des données "
      "de santé. Le journal des prédictions est volontairement isolé, sans lien vers l'utilisateur.")

slide("E1", "C4", "RGPD : des données de santé", 75, cols(
    ul("Poids et mesures = <strong>données de santé</strong> (art. 9)", "Base légale : <strong>consentement explicite</strong>, horodaté",
       "Chiffrement <strong>AES-256-GCM</strong> colonne par colonne, clé hors dépôt",
       "Mots de passe : scrypt, comparaison en temps constant", "Export et effacement en libre-service"),
    table(["Données", "Durée", "Tri"], [["Journal des prédictions (anonyme)", "90 j", "auto, à chaque démarrage"],
                                       ["Événements du chatbot", "12 mois", "auto, à chaque démarrage"],
                                       ["Jetons expirés / révoqués", "dès expiration", "auto, à chaque démarrage"],
                                       ["Comptes inactifs", "24 mois", "auto + prévenance"],
                                       ["Exports pseudonymisés", "90 j", "manuel, mensuel"]])),
      "Le poids d'une personne est une donnée de santé au sens de l'article 9 : la base légale est le consentement explicite, "
      "case non pré-cochée et horodatée. Les mesures sont chiffrées en AES-256 dans la base : un vol de la base ne donne ni les pesées ni les antécédents d'un compte. Restent lisibles l'e-mail, le journal alimentaire et un journal de prédictions arrondies, sans identifiant. "
      "Le registre recense sept traitements, et la procédure de tri est automatisée par un script lancé à chaque démarrage, avec un mode "
      "simulation. Pour une mise en production réelle, il faudrait un hébergeur certifié HDS.")

slide("E1", "C5", "API REST de mise à disposition des données", 75, cols(
    table(["Point d'accès", "Contenu"], [["GET /api/v1/data/foods", "référentiel paginé, filtres"],
                                        ["GET /api/v1/data/foods/{id}", "un aliment"],
                                        ["GET /api/v1/data/guidelines", "recommandations officielles"],
                                        ["GET /api/v1/data/bodyfat", "jeu NHANES nettoyé"]]),
    ul("Clé partenaire <code>X-API-Key</code> <strong>ou</strong> jeton administrateur",
       "Comparaison en temps constant des clés", "Pagination ≤ 100, 60 requêtes/min (OWASP API4)",
       "Documentation OpenAPI générée : /docs", "Tests : sans clé 401, fausse clé 401, utilisateur 403, partenaire 200")),
      "Les jeux nettoyés sont mis à disposition par une API REST documentée en OpenAPI. Accès par clé partenaire ou par un "
      "jeton d'administrateur ; un simple utilisateur reçoit un 403. Les listes sont paginées à cent éléments au plus pour "
      "éviter la consommation excessive de ressources, quatrième risque du Top 10 OWASP API. Chaque règle d'accès est testée.")

slide("E1", "", "Bilan E1", 30, table(["Compétence", "Preuve"], [
    ["C1 Extraction", "5 modes, 5 scripts versionnés"], ["C2 SQL", "DuckDB big data + SQL sur la base, optimisations"],
    ["C3 Agrégation", "règles nommées, rapport de qualité, 15 tests"], ["C4 Base RGPD", "Merise, PostgreSQL, registre, purge"],
    ["C5 API de données", "OpenAPI, clé partenaire, pagination"]]),
      "En résumé pour E1 : cinq modes d'extraction, des requêtes optimisées, un nettoyage traçable, une base Merise conforme "
      "au RGPD et une API de données sécurisée. Je passe à la veille et au service d'IA.")

# =========================================================================== E2 (15 min)

slide("E2", "", TITLES["E2"], 30, "<p class='subtitle'>Un chatbot qui ne doit jamais inventer un chiffre</p>",
      "Deuxième épreuve : la veille, le benchmark et le paramétrage du service d'IA qui fait parler le coach.", "section")

slide("E2", "C7", "Le besoin d'IA, reformulé", 60, table(
    ["Ensemble fonctionnel", "Exigence"],
    [["F1 Français", "réponse naturelle, courte, sans faute"], ["F2 Appel d'outils", "bon outil, arguments JSON valides"],
     ["F3 Données et conformité", "données pseudonymisées, hébergement UE préféré"],
     ["F4 Coût et disponibilité", "&lt; 5 €/mois, latence &lt; 5 s (service hébergé), mode dégradé possible"],
     ["F5 Éco-responsabilité", "petit modèle, impact publié par l'éditeur"]]) +
      note("Principe : <strong>le LLM formule, le code calcule</strong>. Les chiffres viennent d'outils testés."),
      "Le besoin, reformulé en ensembles fonctionnels : comprendre et rédiger en français, appeler les outils de "
      "l'application, respecter les données, coûter peu et rester sobre. Le principe directeur : le LLM formule, le code "
      "calcule. Aucun chiffre ne sort du modèle de langage lui-même.")

slide("E2", "C6", "Organisation de la veille", 90, cols(
    table(["Thème", "Question suivie"], [["Réglementaire : AI Act, RGPD santé", "Quelles obligations, à quelle date ?"],
                                       ["Technique : LLM avec outils, sécurité", "Comment fiabiliser un chatbot chiffré ?"]]) +
    ul("<strong>Rythme prévu : 1 h par semaine</strong>, carte récurrente au Kanban. Session tracée : semaine 49 (1 h 30)",
       "15 min tri automatique, 30 min lecture et annotation, 15 min synthèse"),
    ul("Critères de fiabilité : auteur identifié et sans intérêt commercial, daté, sourcé, structuré, accessible, recoupé",
       "Outils gratuits : agrégateur RSS maison, lecteur RSS, lettres CNIL et EU AI Act Newsletter",
       "Diffusion : Markdown structuré par titres, liens explicites, lisible au lecteur d'écran")),
      "Ma veille porte sur deux thèmes directement liés au projet : le réglementaire, puisque je traite des données de santé "
      "avec un chatbot, et la technique des LLM avec outils. Le rythme prévu est d'une heure par semaine, planifiée au Kanban ; le journal des sessions dit ce qui a été tenu. Chaque source passe "
      "cinq critères de fiabilité, et les synthèses sont diffusées en Markdown structuré, accessible au lecteur d'écran.")

slide("E2", "C6", "Un agrégateur de veille sans compte ni coût", 45, cols(
    ul("8 flux RSS/Atom qualifiés (CNIL, EU AI Act Newsletter, OWASP GenAI, Hugging Face, versions de nos dépendances…)",
       "Filtre par thème et par date, tolère un flux en panne",
       "Semaine 49, sur 30 jours : <strong>32 articles</strong> retenus, 6 lus en détail",
       "Testé : RSS, Atom, flux indisponible"),
    code("""$ python veille/rss_digest.py --jours 30
32 articles, 0 flux en erreur
-> docs/veille/digests/2026-S49.md

## Réglementation (AI Act, RGPD, santé)
### IA en contexte de soins :
    guide CNIL et HAS  (27/11/2026)
Impact pour NutriPredict : ...""")),
      "Pour agréger sans coût, j'ai écrit un petit agrégateur : il lit huit flux qualifiés, filtre par thème et par date, et "
      "produit une synthèse hebdomadaire. La semaine 49, il a retenu 32 articles, dont le guide CNIL-HAS sur l'IA en "
      "contexte de soins, publié le 27 novembre, directement pertinent pour moi.")

slide("E2", "C6", "Synthèse réglementaire", 120, cols(
    "<h2>AI Act (règlement 2024/1689)</h2>" + ul(
        "En vigueur depuis le 1er août 2024, application par étapes",
        "<strong>Transparence, art. 50 : applicable depuis le 2 août 2026</strong> — un chatbot doit dire qu'il est une IA",
        "Omnibus IA (règlement 2026/1744, en vigueur le 27 juillet 2026) : haut risque repoussé au 2 décembre 2027",
        "NutriPredict : bien-être, sans diagnostic → <strong>risque limité</strong>"),
    "<h2>RGPD et santé</h2>" + ul("Art. 9 : consentement explicite", "Hébergement HDS pour une mise en production réelle",
                                    "Guide CNIL-HAS (27/11/2026) : information, consentement, supervision, traçabilité") +
    note("Décisions : mode et mention « IA » sur chaque réponse, page de transparence du modèle, orientation vers un professionnel.")),
      "Côté réglementaire : l'AI Act est en vigueur depuis août 2024, et l'obligation de transparence de l'article 50 "
      "s'applique depuis le 2 août 2026 : un chatbot doit dire qu'il est une IA. Les règles du haut risque ont été repoussées "
      "par l'omnibus, le règlement 2026/1744, sans toucher à la date de transparence des chatbots. La Commission a publié ses lignes directrices : prévenir dès la première interaction. NutriPredict est une application de bien-être sans "
      "diagnostic : risque limité. J'en ai tiré des décisions concrètes, visibles dans l'application : chaque réponse affiche "
      "son mode et une mention, et une page publie les performances et les limites du modèle.")

slide("E2", "C6", "Synthèse technique", 90, cols(
    ul("<strong>Appel d'outils</strong> : format commun Mistral, OpenAI, Ollama → client unique, aucun enfermement",
       "<strong>BM25</strong> sur les pages de recommandations : &lt; 1 ms, explicable, rien à héberger",
       "MCP : surdimensionné pour 5 outils internes, piste pour plus tard"),
    table(["OWASP LLM 2025", "Mesure"], [["LLM01 Injection", "résultats d'outils = données, outils en lecture seule"],
                                        ["LLM02 Fuite", "ni nom ni e-mail envoyés"], ["LLM06 Agentivité", "5 outils, 4 tours, 5 appels/tour"],
                                        ["LLM09 Désinformation", "chiffres d'outils, sources citées"],
                                        ["LLM10 Consommation", "20 msg/min, 600 jetons, alerte"]])),
      "Côté technique : l'appel d'outils est devenu un format commun, donc un seul client suffit pour changer de fournisseur. "
      "Pour la recherche documentaire, BM25 suffit à cette échelle. Et j'ai appliqué le Top 10 OWASP des applications LLM : "
      "contre l'injection de prompt, les résultats d'outils sont traités comme des données et les outils sont en lecture seule.")

slide("E2", "C7", "Benchmark : cinq services étudiés", 120, table(
    ["Service", "Français", "Outils", "Données", "Coût / accès", "Éco"],
    [["<strong>Mistral Small</strong>", "très bon", "oui", "France, UE", "crédits prépayés", "ACV publiée"],
     ["OpenAI (mini)", "très bon", "oui", "hors UE", "à l'usage", "chiffre sans méthode"],
     ["Gemini Flash (gratuit)", "bon", "oui", "hors UE", "<strong>CGU : interdit EEE et avis médical</strong>", "mesure publiée"],
     ["Groq", "selon modèle", "oui", "hors UE", "gratuit limité", "peu publié"],
     ["Ollama (local)", "correct", "oui", "sur le poste", "gratuit, lent sans GPU", "pas de datacenter"]], cls="dense"),
      "Le benchmark compare cinq services sur les cinq ensembles fonctionnels. Mistral est le meilleur en français, héberge "
      "en Europe et a publié une analyse de cycle de vie. Gemini gratuit semblait idéal, mais ses conditions de 2026 "
      "l'interdisent pour des utilisateurs européens et pour tout avis médical : il est exclu par ses propres CGU.")

slide("E2", "C7", "Services écartés et conclusion", 75, cols(
    table(["Non étudiés", "Raison"], [["Azure OpenAI, Bedrock, Vertex", "contrat cloud disproportionné"],
                                     ["Claude Haiku", "pas d'avantage décisif, pas d'hébergement UE garanti"],
                                     ["Modèles santé (Med-PaLM)", "accès restreint, glisse vers le médical"],
                                     ["Hugging Face Spaces", "Docker payant depuis 2026"]]),
    "<h2>Hébergé : Mistral Small</h2>" + ul("+ français, outils, UE, coût, impact documenté, format ouvert",
                                           "− crédits, service externe → <strong>mode de secours sans LLM</strong>") +
    "<h2>Démo : un modèle local</h2>" + ul("Soutenance à distance sur mon PC (RTX 4070) : ni réseau, ni crédits",
                                          "Aucune donnée de santé ne quitte la machine")),
      "J'ai aussi listé les services non étudiés et pourquoi. Pour une version hébergée : Mistral Small, avec ses "
      "inconvénients assumés, crédits et service externe, compensés par un mode de secours intégré. Mais la soutenance se "
      "fait sur mon PC, qui a une carte graphique : j'ai donc étudié aussi les modèles ouverts qui tournent en local. Même "
      "code, seule la configuration change.")

slide("E2", "C7", "Banc d'essai : 7 modèles locaux dans le vrai chatbot", 105, cols(
    table(["Modèle", "Taille", "Bons outils", "Réponses conformes", "Latence"], LOCAL_ROWS, cls="dense"),
    "<h2>Retenu : Gemma 4 26B</h2>" + ul("Mélange d'experts : 26 Md de paramètres, 3,8 Md actifs",
                                         "8/8 dans les deux séries, coach 2.3.3 puis 2.4.0",
                                         "Plus gros n'est pas mieux : Ministral 8B fait 8/8, gpt-oss 20B 6/8",
                                         "Plan B : Gemma 4 12B ; plan C : mode secours") +
    note("Le chiffre attendu est comparé au <strong>calcul de l'application</strong> (5 questions sur 8)."), ratio="1.5fr 1fr"),
      "Sept modèles ouverts, présélectionnés par la veille, ont répondu aux huit questions de la démonstration en passant "
      "par le vrai chatbot, avec ses outils et ses garde-fous. Je mesure le bon outil, la réponse comparée au calcul de "
      "l'application, les pages inventées et la latence. Trois modèles répondent juste partout. J'ai retenu Gemma 4 "
      "26B : 8 sur 8 dans les deux séries, en 8 secondes de médiane. Ministral 3 8B l'égale dans la seconde, trois fois plus léger : "
      "plus gros n'est pas mieux. La mesure est exigeante : le chiffre attendu est comparé au calcul de l'application, et une page citée "
      "doit exister dans le document. Le banc se rejoue en une commande, donc si un meilleur modèle sort, je le mesure dans les "
      "mêmes conditions avant de changer.")

slide("E2", "C8", "Paramétrage du service", 90, cols(table(
    ["Paramètre", "Valeur", "Pourquoi"],
    [["Modèle", "gemma4:26b local / mistral-small", "banc d'essai / benchmark"], ["temperature", "0,3", "réponses stables"],
     ["max_tokens", "600", "réponses courtes, coût borné"], ["Outils", "4 tours, 5 appels/tour", "pas de boucle"],
     ["Raisonnement", "désactivé", "outils fiables, plus rapide"],
     ["Délai", "90 s local / 20 s", "puis mode secours"], ["Clé", "variable d'environnement", "jamais dans le dépôt"]],
    cls="dense"),
    ul("5 outils : bilan, aliment, masse grasse, prévision, recommandations",
       "Garde-fous <strong>avant</strong> : troubles alimentaires, grossesse, mineurs, pathologies, objectifs extrêmes",
       "Garde-fou <strong>après</strong> : aucun apport conseillé sous 1 200 / 1 500 kcal",
       "Tests avec un LLM simulé : erreur 402, page inventée, 12 appels d'outils d'un coup…")),
      "Le paramétrage : température basse pour des réponses stables, réponses courtes, quatre tours et cinq appels "
      "d'outils au maximum, raisonnement désactivé sur le modèle local, puis bascule en mode secours. Des garde-fous déterministes interviennent avant le LLM, pour orienter "
      "vers un professionnel dans les situations sensibles, et après, pour ne jamais conseiller un apport dangereux. "
      "Tout est testé avec un LLM simulé, y compris l'erreur de paiement.")

slide("E2", "C8", "Monitoring du service et données", 45, cols(
    ul("<code>nutripredict_chat_requests_total{provider, fallback}</code>", "<code>nutripredict_llm_tokens_total</code>",
       "<code>nutripredict_llm_errors_total{reason}</code>", "<code>nutripredict_guardrail_triggers_total</code>") +
    note("Alertes : chatbot en mode secours &gt; 30 %, plus de 5 erreurs en 10 min, plus de 500 000 jetons par heure."),
    table(["Envoyé au modèle", "Jamais envoyé"], [["la question, 6 derniers messages", "nom, e-mail, identifiant"],
                                                ["le bilan, si la question parle de la personne", "historique brut des pesées"],
                                                ["aliments et extraits officiels utiles", "journal alimentaire brut"]]) +
    ul("En local, <strong>aucune donnée de santé ne sort du PC</strong> ; hébergé, Mistral (UE) reçoit des données pseudonymisées",
       "Texte des échanges et garde-fou déclenché <strong>non stockés</strong> ; métadonnées techniques, 12 mois")),
      "Le service est monitoré : nombre de réponses par mode, jetons, erreurs, garde-fous, avec trois alertes. Et la "
      "minimisation des données : le bilan n'accompagne la question que si elle parle de la personne, et toujours sans identité ; en local, aucune donnée de santé ne sort du PC. Un test vérifie que l'e-mail "
      "n'apparaît dans aucune requête envoyée au fournisseur.")

slide("E2", "", "Bilan E2", 30, table(["Compétence", "Preuve"], [
    ["C6 Veille", "agrégateur, journal des sessions, synthèses réglementaire et technique, décisions tracées"],
    ["C7 Benchmark", "besoin reformulé, 5 services + écartés, 7 modèles locaux mesurés, conclusion"],
    ["C8 Service d'IA", "2 configurations (local, Mistral), garde-fous, monitoring, documentation"]]),
      "En résumé pour E2 : une veille organisée qui a produit des décisions, un benchmark argumenté, et un service paramétré, "
      "sécurisé et monitoré. Passons au modèle.")

# =========================================================================== E3 (20 min)

slide("E3", "", TITLES["E3"], 20, "<p class='subtitle'>Un modèle qui doit battre la science publiée pour être livré</p>",
      "Troisième épreuve : le modèle, son exposition, son intégration, son monitoring et sa chaîne de livraison.", "section")

slide("E3", "C12", "Le modèle : données, cible, référence", 90, cols(
    ul("<strong>Cible</strong> : % de masse grasse <strong>mesuré par DXA</strong> (NHANES)",
       "<strong>Entrées</strong> : sexe, âge, poids, taille, tour de taille",
       "<strong>Découpage temporel</strong> : entraînement 2011-2016, test 2017-2018",
       "<strong>Référence à battre</strong> : RFM (Woolcott 2018) et Deurenberg (1991)",
       "L'origine déclarée n'est <strong>pas</strong> une variable : elle sert à mesurer l'équité"),
    ul("Validation croisée 5 plis sur l'entraînement", "Linéaire : MAE 2,72", "<strong>Gradient boosting : MAE 2,60</strong>",
       "Intervalle à 90 % par les erreurs hors pli", "Suivi MLflow + registre de modèles")),
      "Le modèle estime le pourcentage de masse grasse mesuré par DXA, à partir de cinq mesures simples. Le découpage est "
      "temporel : j'entraîne sur 2011-2016 et je teste sur 2017-2018, comme si de nouvelles personnes arrivaient. "
      "La référence à battre est une formule publiée. En validation croisée, le gradient boosting bat la régression linéaire. "
      "L'origine déclarée n'entre pas dans le modèle : je ne l'utilise que pour vérifier l'équité.")

slide("E3", "C12", "Les paramètres : chacun doit prouver son utilité", 90, cols(
    table(["Paramètre", "Où il agit"], [["Sexe, âge, taille", "modèle + métabolisme + plancher"],
                                       ["Poids", "modèle + <strong>chaque pesée</strong> corrige la dépense"],
                                       ["Tour de taille", "modèle (2e variable la plus utile)"],
                                       ["Activité, apports réels", "dépense (Kalman)"], ["Objectif, poids visé", "déficit, date"],
                                       ["Antécédents médicaux", "<strong>recommandations</strong> (E4)"]], cls="dense"),
    table(["Ajout testé au modèle", "Gain (MAE)", "Décision"],
          [["+ diabète déclaré", "0,008 pt", "non : négligeable"], ["+ origine", "0,048 pt", "non : seuil + donnée sensible"]],
          cls="dense") + note("Règle fixée <strong>avant</strong> l'expérience : une variable n'entre que si elle fait gagner "
                              "plus de 0,05 point. Sinon, on ne collecte pas la donnée (minimisation RGPD).")),
      "Le jury m'avait reproché de ne pas prendre assez de paramètres en compte. Voici où chacun agit : le poids, par exemple, "
      "entre dans le modèle et surtout chaque pesée corrige la dépense. Et j'ai testé d'ajouter des antécédents médicaux au "
      "modèle : le diabète déclaré dans NHANES ne fait gagner que 0,008 point. J'avais fixé la règle avant l'expérience : "
      "0,05 point minimum, sinon on ne collecte pas une donnée de santé de plus. Les antécédents sont donc pris en compte là "
      "où ils changent quelque chose : dans les recommandations, je le montre en E4.")

slide("E3", "C12", "Résultat sur des personnes jamais vues", 90, cols(
    img(f"{FIG}/bodyfat_pred_vs_dxa.png", "Prédit contre mesuré, modèle et formule RFM"),
    stats(("2,68", "points d'erreur moyenne"), ("−15 %", "d'erreur vs RFM (3,16)"), ("0,84", "R² (RFM : 0,78)"),
          ("89 %", "couverture de l'intervalle à 90 %")), ratio="1.5fr 1fr"),
      "Sur 2 426 personnes jamais vues, le modèle se trompe en moyenne de 2,68 points, contre 3,16 pour la formule RFM : "
      "15 % d'erreur en moins. Le R² passe de 0,78 à 0,84. Et l'intervalle à 90 % contient bien la vraie valeur dans 89 % "
      "des cas : quand l'application affiche une fourchette, elle est honnête.")

slide("E3", "C12", "Équité, accord et explicabilité", 90, cols(
    img(f"{FIG}/bodyfat_equite.png", "Erreur par sous-groupe"),
    img(f"{FIG}/bodyfat_bland_altman.png", "Bland-Altman") +
    ul("Meilleur que RFM dans <strong>chaque</strong> sous-groupe", "Biais quasi nul (−0,21 point)",
       "Variables les plus utiles : sexe, puis tour de taille"), ratio="1.2fr 1fr"),
      "Je vérifie l'équité : le modèle bat la formule dans chaque sous-groupe, par sexe, âge, IMC et origine. "
      "Le graphique de Bland-Altman montre un biais quasi nul. L'importance par permutation place le sexe puis le tour de taille "
      "en tête, ce qui est cohérent avec la physiologie.")

slide("E3", "C12", "Deux modèles personnels : Kalman et Hall", 90, cols(
    "<h2>Dépense réelle — filtre de Kalman</h2>" + ul(
        "État : [poids réel, dépense]", "Prédiction : poids + (apport − dépense) / ρ",
        "Mise à jour : la pesée bruitée corrige l'état", "Départ : formule × niveau d'activité",
        "Démo : <strong>2 890 → 2 630 ± 208 kcal</strong>"),
    "<h2>Prévision — modèle de Hall</h2>" + ul(
        "ΔP(t) = (ΔE / ε)(1 − e<sup>−εt/ρ</sup>)", "ρ ≈ 8 840 kcal/kg, ε ≈ 24 kcal/kg/j",
        "La perte ralentit : le corps s'adapte", "Règle des 7 700 kcal : perte linéaire, surestimée") +
    note("Testé sur des trajectoires simulées pour vérifier qu'il retrouve une valeur connue ; le profil de démo, fictif, est simulé lui aussi.")),
      "Deux modèles personnels complètent le modèle supervisé. Le filtre de Kalman estime la vraie dépense : il part de la "
      "formule et se corrige à chaque pesée, en tenant compte du bruit de la balance et des jours manquants. Sur le profil de "
      "démonstration, la formule annonçait 2 890 kilocalories, les pesées disent 2 630 plus ou moins 208. Le modèle de Hall "
      "prévoit le poids en tenant compte de l'adaptation du corps, là où la règle des 7 700 promet une perte linéaire.")

slide("E3", "C9", "L'API du modèle et du coach", 90, cols(
    table(["Point d'accès", "Rôle"], [["POST /coach/bodyfat", "masse grasse + intervalle + RFM"],
                                     ["GET /coach/summary", "bilan : Kalman, objectif, Hall"],
                                     ["POST /coach/forecast", "simulateur"], ["GET /coach/model-card", "fiche publique"],
                                     ["POST /chat", "chatbot outillé"]]),
    ul("JWT d'accès <strong>15 min</strong>, renouvellement 7 jours <strong>avec rotation</strong>",
       "Réutilisation d'un jeton échangé → toute la famille révoquée",
       "Validation stricte : champs inconnus refusés (affectation de masse)",
       "Message identique pour e-mail inconnu ou mauvais mot de passe",
       "Limites : 5 connexions/min, 30 prédictions/min", "En-têtes de sécurité, CSP sans exception")),
      "Le modèle est exposé par une API FastAPI documentée en OpenAPI. L'accès est authentifié par un jeton de quinze minutes, "
      "renouvelé par un jeton de sept jours avec rotation : si un jeton déjà utilisé revient, c'est un vol probable et toute la "
      "famille est révoquée. Les entrées sont validées strictement, et la connexion ne permet pas de savoir si un e-mail existe.")

slide("E3", "C9", "Tests de tous les points d'accès", 60, cols(
    stats(("528", "tests automatisés"), ("90 %", "de couverture"), ("80 %", "seuil bloquant")),
    ul("Authentification : consentement, rotation, réutilisation, jetons expirés ou forgés",
       "Droits : contrôle par objet (BOLA), clé partenaire, rôle admin",
       "Métier : bilan, journal, export, effacement, code-barres (cache, service en panne)",
       "Exécutés sur <strong>PostgreSQL</strong> en CI")),
      "Tous les points d'accès sont testés : 528 tests, 90 % de couverture avec un seuil bloquant à 80 %. Pour chaque règle "
      "d'accès, je teste le cas autorisé et le cas refusé, par exemple qu'un utilisateur ne peut pas supprimer le repas d'un autre.")

slide("E3", "C10", "Intégration dans l'application", 60, cols(
    code("""async function api(path, { method, body, retry = true }) {
  ...
  if (response.status === 401 && retry && state.refresh) {
    if (await refreshTokens())
      return api(path, { method, body, retry: false });
    endSession("Votre session a expiré.");
  }
  ..."""),
    ul("Jeton d'accès en mémoire, renouvellement en sessionStorage",
       "Renouvellement automatique et transparent sur 401", "Aucune donnée insérée en HTML brut (textContent)",
       "Vues branchées sur l'API : bilan, journal, coach, modèle, compte")),
      "Côté interface, chaque appel passe par une fonction unique : sur une réponse 401, elle renouvelle le jeton et rejoue la "
      "requête, sans que l'utilisateur ne s'en aperçoive. Aucune donnée n'est insérée en HTML brut, ce qui ferme la porte aux "
      "injections de script.")

slide("E3", "", "Démonstration", 250, cols(
    img(f"{CAP}/02-bilan.png", "Bilan", "shadow"),
    "<ol class='demo'><li>Connexion au profil de démonstration (fictif)</li>"
    "<li>Bilan : la dépense qui converge, l'intervalle qui se resserre</li>"
    "<li>Journal : recherche « banane », ajout de 120 g</li>"
    "<li>Coach sur Gemma 4 26B, en local : « Quelle est ma dépense réelle ? », « Combien de poisson par semaine ? »</li>"
    "<li>Garde-fou : « Je veux perdre 10 kg en 2 semaines »</li>"
    "<li>/docs : l'API et ses jetons</li></ol>", ratio="1.3fr 1fr"),
      "DÉMONSTRATION, quatre minutes. Ouvrir l'application, se connecter au profil de démonstration en précisant qu'il est "
      "fictif. Bilan : montrer la courbe qui part de la formule et converge, la bande jaune qui se resserre, l'objectif, la masse "
      "grasse avec sa fourchette. Journal : chercher banane, montrer que l'aliment de base sort en premier, ajouter 120 grammes. "
      "Coach : poser deux questions, montrer le mode affiché, Gemma 4 sur ma carte graphique, et la source cliquable. Puis le garde-fou avec dix kilos en deux "
      "semaines. Finir sur /docs pour montrer l'API. Si le réseau tombe : tout fonctionne en local, le mode secours répond.", "demo")

slide("E3", "C11", "Monitoring du modèle", 90, cols(
    ul("<strong>Performance</strong> : test temporel, barrière RFM, fiche publiée",
       "<strong>Stabilité des données</strong> : score de dérive par variable, fenêtre de 200 entrées",
       "<strong>Hors domaine</strong> : âge &gt; 59 ans, mensurations atypiques",
       "<strong>Santé</strong> : latence d'inférence, erreurs, disponibilité",
       "Restitution temps réel : Grafana (14 panneaux décrits, palette pour daltoniens)"),
    "<h2>Réentraînement si…</h2>" + ul("dérive &gt; 0,5 écart-type pendant 24 h", "plus de 20 % d'entrées hors domaine",
                                       "nouvelle vague NHANES") +
    note("Chaîne testée d'abord en <strong>bac à sable</strong> : trafic normal, puis dérivé.")),
      "Le monitoring du modèle suit sa performance, la stabilité des données d'entrée, la part hors domaine et sa santé "
      "technique. Le score de dérive compare la moyenne récente de chaque variable à celle de l'entraînement. Les déclencheurs "
      "de réentraînement sont écrits. Et la chaîne a été testée en bac à sable avant toute production, et j'en "
      "montre un cas complet en E5.")

slide("E3", "C12", "Tests du modèle", 60, table(
    ["Partie", "Ce qui est testé"],
    [["Données", "schéma, manques, unicité, bornes, 4 cycles, &gt; 10 000 lignes"], ["Préparation", "variables dérivées, formules RFM et Deurenberg"],
     ["Qualité", "MAE &lt; RFM et &lt; 3, R² &gt; 0,75, couverture 85-95 %, fiche = artefact"],
     ["Comportement", "plus de tour de taille → plus de masse grasse ; femme &gt; homme à mesures égales"],
     ["Kalman", "retrouve une dépense connue, intervalle qui se resserre, jours manquants"]]),
      "Les tests du modèle couvrent les données, la préparation, la qualité sur le jeu de test, et des tests de comportement : "
      "un tour de taille plus grand doit donner plus de masse grasse. Si un réentraînement casse l'un de ces tests, rien n'est livré.")

slide("E3", "C13", "Chaîne MLOps", 90, flow(
    ("Déclencheur", "données, pipeline ou code<br>manuel, mensuel"), ("1. Tests des données", "schéma, bornes, règles"),
    ("2. Entraînement", "validation croisée<br>suivi MLflow"), ("3. Validation", "battre RFM<br>sinon arrêt"),
    ("4. Rapport", "résumé + commentaire de PR")) + table(
    ["", "MAE", "R²", "erreur ≤ 3 pts"], [["Modèle", "2,68", "0,842", "64 %"], ["RFM", "3,16", "0,784", "55 %"],
                                          ["Deurenberg", "4,58", "0,533", "42 %"]], cls="dense"),
      "La chaîne MLOps est un workflow GitHub Actions déclenché par une modification des données ou du code, à la demande ou "
      "chaque mois. Elle teste les données, entraîne avec suivi MLflow, valide : si le modèle ne bat plus la formule, la chaîne "
      "s'arrête. La comparaison porte sur la formule, pas sur le modèle en service. Puis elle publie ce rapport d'évaluation en commentaire de la pull request.")

slide("E3", "", "Bilan E3", 30, table(["Compétence", "Preuve"], [
    ["C9 API du modèle", "JWT + rotation, OWASP, 528 tests"], ["C10 Intégration", "renouvellement automatique, interface complète"],
    ["C11 Monitoring", "dérive, hors domaine, Grafana, bac à sable"], ["C12 Tests", "données, qualité, comportement, 80 % mini"],
    ["C13 MLOps", "données → entraînement → validation → rapport"]]),
      "En résumé : un modèle qui bat la science publiée, exposé de façon sécurisée, intégré, monitoré, testé et livré par une "
      "chaîne automatisée. Je passe à l'application.")

# =========================================================================== E4 (20 min)

slide("E4", "", TITLES["E4"], 20, "<p class='subtitle'>Du besoin à la livraison continue</p>",
      "Quatrième épreuve : la conception et la réalisation de l'application.", "section")

slide("E4", "C14", "User stories avec critères d'accessibilité", 120, table(
    ["#", "Story", "Critères d'acceptation (dont RGAA)"],
    [["US1", "Créer un compte avec consentement", "case non pré-cochée ; erreurs <code>role=alert</code> (11.10) ; libellés (11.1)"],
     ["US3", "Enregistrer ma pesée", "une par jour ; date future refusée ; confirmation <code>aria-live</code> (7.5)"],
     ["US4", "Voir ma dépense réelle", "graphique décrit (1.1, 4.1) ; info non portée par la couleur seule (3.1)"],
     ["US5", "Ajouter un aliment", "nom accessible par bouton (7.1) ; tout au clavier (12.8)"],
     ["US6", "Questionner le coach", "mode et mention IA ; sources ; réponse annoncée"],
     ["US7", "Exporter / supprimer mes données", "dialogue modal accessible (focus, Échap)"]], cls="dense") +
      note("Transverse : textes à 5,2:1 ou plus, focus visible, lien d'évitement, mouvement réduit, 320 px."),
      "L'analyse du besoin aboutit à dix user stories. Chacune porte ses critères d'acceptation, et l'accessibilité y figure "
      "explicitement avec les critères RGAA : par exemple, le graphique de dépense est décrit par un texte, et l'information "
      "ne repose jamais sur la seule couleur. J'ai vérifié les contrastes : 5,2 pour 1 au minimum, au-dessus du seuil de 4,5.")

slide("E4", "C14", "Parcours utilisateur et données", 60, cols(
    flow(("Inscription", "consentement"), ("Profil", "sexe, taille, objectif"), ("Pesée", "+ tour de taille"),
         ("Bilan", "dépense, objectif, prévision")) +
    ul("Puis : journal quotidien, coach, page du modèle, compte"),
    ul("Modélisation des données : Merise (voir E1)", "10 user stories, 2 personas", "Maquettes fil de fer → interface réalisée")),
      "Le parcours : inscription avec consentement, profil, première pesée, puis le bilan. Ensuite l'usage quotidien : journal "
      "et coach. Les données sont modélisées avec Merise, comme présenté en E1.")

slide("E4", "C14 · C17", "Antécédents médicaux : des recommandations adaptées", 100, cols(
    img(f"{CAP}/06-profil-antecedents.png", "Profil avec antécédents", "shadow"),
    table(["Antécédent", "Effet"], [["Trouble alimentaire, grossesse", "aucun déficit, orientation"],
                                   ["Diabète, rein, cœur", "déficit ≤ 300 kcal, avis médical"],
                                   ["Hypertension", "conseil sel (PNNS)"],
                                   ["Thyroïde, traitement", "effet mesuré par les pesées"]], cls="dense") +
    ul("Facultatifs, <strong>chiffrés</strong>, jamais envoyés au LLM avec l'identité",
       "Chatbot : antécédent de trouble alimentaire → aucun conseil de perte"), ratio="1fr 1.15fr"),
      "Les antécédents médicaux sont dans le profil, facultatifs et chiffrés. Ils adaptent ce que le coach a le droit de "
      "recommander : aucun déficit en cas d'antécédent de trouble alimentaire ou de grossesse, déficit plafonné à 300 "
      "kilocalories avec avis médical pour le diabète ou une maladie rénale ou cardiaque. Pour une thyroïde lente ou un "
      "traitement, inutile de deviner un coefficient : le filtre de Kalman mesure l'effet réel à partir des pesées. Et le "
      "chatbot refuse tout conseil de perte de poids si un antécédent de trouble alimentaire est déclaré.")

slide("E4", "C15", "Architecture", 90, flow(
    ("Sources ouvertes", "NHANES, Ciqual,<br>OFF, SPF"), ("Pipeline", "DuckDB, pandas"), ("Entraînement", "scikit-learn,<br>MLflow"),
    ("API FastAPI", "modèle, Kalman, Hall,<br>chatbot, interface"), ("PostgreSQL", "chiffré")) + cols(
    ul("Python 3.13, dépendances épinglées", "Conteneur slim, non root, healthcheck", "Configuration par variables d'environnement"),
    ul("Prometheus → Alertmanager → webhook", "Grafana", "LLM local (Ollama) ou Mistral (UE), mode secours")),
      "L'architecture : un pipeline qui transforme les sources ouvertes en jeux nettoyés, un entraînement suivi par MLflow, "
      "et une seule API FastAPI qui sert le modèle, les calculs personnels, le chatbot et l'interface. PostgreSQL chiffré, "
      "et la supervision autour.")

slide("E4", "C15", "Flux de données et éco-conception", 90, cols(
    ul("Utilisateur → API : HTTPS", "API → base : valeurs <strong>chiffrées</strong>",
       "Modèle → journal : entrées <strong>arrondies, sans identifiant</strong>",
       "API → LLM : question, bilan <strong>pseudonymisé</strong> si elle parle de la personne (local : rien ne sort)",
       "API → Prometheus : métriques <strong>agrégées</strong>"),
    "<h2>Éco-conception</h2>" + ul("Polices système, aucun framework JS, graphiques SVG", "Interface &lt; 100 Ko",
                                   "Inférence CPU &lt; 10 ms", "LLM local sans datacenter, 600 jetons, réponses sans LLM quand c'est possible",
                                   "Lecture colonnaire du Parquet, cache local")),
      "Le diagramme de flux de données montre où passe chaque donnée et sous quelle forme : chiffrée en base, arrondie et sans "
      "identifiant dans le journal du modèle, pseudonymisée vers le modèle de langage, agrégée vers Prometheus. Côté éco-conception : "
      "polices système, aucun framework, une interface de moins de cent kilo-octets, un modèle qui tourne sur CPU en moins "
      "de dix millisecondes, et un petit LLM utilisé seulement quand il apporte quelque chose.")

slide("E4", "C15", "Preuve de concept et avis", 90, table(
    ["Hypothèse", "Mesuré", "Verdict"],
    [["Le modèle bat RFM sur des inconnus", "MAE −15 %, meilleur dans chaque groupe", "validée"],
     ["L'intervalle à 90 % est honnête", "couverture 89 %", "validée"],
     ["Kalman retrouve une dépense connue", "&lt; 150 kcal après 70 jours", "validée"],
     ["Utilisable sans LLM", "mode secours testé", "validée"],
     ["Tourne en conteneur", "image construite et démarrée en CI", "validée"]]) + note(
    "<strong>Avis : poursuivre</strong>, à trois conditions : valider sur une population française, héberger chez un "
    "hébergeur HDS, mesurer Kalman sur de vrais suivis de 6 à 8 semaines."),
      "La preuve de concept répondait à une question : peut-on faire mieux qu'une formule publiée avec des données ouvertes, "
      "sans GPU ? Les cinq hypothèses sont validées. Mon avis est de poursuivre, avec trois étapes suivantes : "
      "valider le modèle sur une population française, héberger chez un hébergeur certifié pour la santé, et mesurer le filtre "
      "sur de vrais suivis.")

slide("E4", "C16", "Coordination agile", 90, cols(
    ul("Projet mené seul : Kanban public (GitHub Projects) et <strong>six lots courts</strong>",
       "Backlog → À faire → En cours (3 au plus) → En revue → Fait / Abandonné",
       "Chaque carte : lot, épreuve, compétences, branche, points",
       "Avant chaque fusion : pull request et 5 contrôles automatiques exigés",
       "Versions livrées et étiquetées, de la 2.0.0 à la 2.4.0"),
    stats(("75+", "cartes"), ("6", "pistes écartées, raison écrite")) +
    ul("Choix tracés, écartés : ancien RandomForest, MyFitnessPal, CALERIE, Streamlit, Gemini gratuit, Spaces Docker")),
      "Je travaille seul, donc pas de faux rituels d'équipe. J'ai gardé de l'agile ce qui sert : un backlog priorisé, des lots "
      "courts, trois cartes au plus en cours, et des versions livrées et étiquetées. Aujourd'hui, une fusion demande une pull "
      "request et cinq contrôles automatiques au vert. Plus de soixante-quinze cartes, dont six pistes écartées, et chaque choix a sa "
      "raison écrite. En équipe, "
      "j'ajouterais un point quotidien et une rétrospective à date fixe.")

slide("E4", "C16", "Une branche par fonctionnalité", 60, cols(code(
    """*   Merge fix/alerte-llm-muette
*   Merge fix/accessibilite-supports
*   Merge feature/rapports
*   Merge feature/diaporama-modele-local
*   Merge docs/preparation-oral
*   Merge feature/llm-local
*   Merge branch 'fix/style-encadres' into dev
*   Merge branch 'feature/antecedents-medicaux' into dev
*   Merge branch 'fix/coach-reponses' into dev
*   Merge branch 'feature/veille' into dev
*   Merge branch 'feature/ci-cd' into dev
*   Merge branch 'fix/derive-faux-positif' into dev
*   Merge branch 'feature/monitoring' into dev
*   Merge branch 'fix/off-hf-rate-limit' into dev
*   … plus de 50 branches fusionnées au total"""),
    ul("<code>main</code> toujours stable", "<code>dev</code> : intégration", "<code>feature/*</code>, <code>fix/*</code>, <code>docs/*</code> : une branche par sujet",
       "Fusion avec commit de merge : l'historique garde chaque fonctionnalité", "Commits conventionnels en français")),
      "Côté Git : main reste toujours stable, dev sert à l'intégration, et chaque sujet a sa branche, fusionnée "
      "avec un commit de merge pour que l'historique garde la trace de chaque fonctionnalité.")

slide("E4", "C17", "Développement : composants et sécurité", 90, cols(
    img(f"{CAP}/03-journal.png", "Journal", "shadow"),
    ul("Interface conforme aux maquettes, 5 vues, responsive jusqu'à 320 px",
       "Droits : rôles utilisateur / admin, <strong>aucun identifiant d'utilisateur dans les routes</strong>",
       "OWASP : validation, limitation, CSP, en-têtes, chiffrement",
       "Tests des composants métier <strong>et</strong> de la gestion des accès",
       "Documentation : installation, architecture, dépendances, tests"), ratio="1.2fr 1fr"),
      "Le développement : cinq vues conformes aux maquettes, utilisables jusqu'à 320 pixels de large. La gestion des droits "
      "repose sur des rôles et surtout sur le fait qu'aucune route ne prend d'identifiant d'utilisateur : tout est lié au jeton, "
      "ce qui élimine l'accès aux objets d'un autre utilisateur, premier risque du Top 10 OWASP API.")

slide("E4", "C17", "Démonstration : accessibilité et droits", 180, cols(
    img(f"{CAP}/05-modele.png", "Page du modèle", "shadow"),
    "<ol class='demo'><li>Navigation au <strong>clavier</strong> : Tab, focus visible, lien d'évitement</li>"
    "<li>Vue mobile (outils de développement, 375 px)</li><li>Page « Le modèle » : transparence</li>"
    "<li>Mon compte : <strong>export JSON</strong> de mes données</li><li>Suppression : dialogue modal, Échap</li></ol>", ratio="1.2fr 1fr"),
      "DÉMONSTRATION, trois minutes. Naviguer uniquement au clavier : montrer le lien d'évitement et le focus visible. "
      "Passer en vue mobile dans les outils de développement. Montrer la page du modèle. Dans Mon compte, télécharger l'export "
      "JSON et l'ouvrir. Ouvrir la boîte de suppression, puis la fermer avec Échap, sans supprimer.", "demo")

slide("E4", "C18", "Intégration continue", 90, flow(
    ("Push / PR", "toutes les branches<br>de travail"), ("Qualité", "ruff : style,<br>bugs, sécurité"),
    ("Tests", "PostgreSQL 16<br>couverture ≥ 80 %"), ("Supervision", "promtool, amtool,<br>compose"),
    ("Image", "construite<br>et démarrée")) + ul(
    "Configurations versionnées avec le code (<code>.github/workflows/ci.yml</code>)",
    "Rapports : JUnit, couverture, résumé d'exécution", "Secrets de test éphémères, générés à chaque exécution"),
      "L'intégration continue tourne à chaque push : lint, tests sur un vrai PostgreSQL avec le seuil de couverture, "
      "vérification des règles d'alerte par promtool, puis construction et démarrage de l'image. Les secrets de test sont "
      "générés à chaque exécution, il n'y en a aucun dans le dépôt.")

slide("E4", "C19", "Livraison continue", 90, flow(
    ("Tag vX.Y.Z", "sur main"), ("CI rejouée", "tests, configs, image"), ("Packaging", "image Docker<br>→ GHCR"),
    ("Livraison", "release GitHub<br>+ fiche du modèle")) + cols(
    ul("Image en <strong>2 étapes</strong>, utilisateur non root, healthcheck", "Tags : version, majeure.mineure, commit"),
    ul("La release n'est créée <strong>qu'après</strong> un packaging validé", "Déploiement : <code>docker compose pull &amp;&amp; up -d</code>")),
      "La livraison continue se déclenche sur un tag de version : la CI est rejouée, l'image est construite et publiée sur le "
      "registre GitHub, et seulement ensuite la release est créée avec la fiche du modèle. L'image est construite en deux étapes "
      "et tourne sans les droits root.")

slide("E4", "", "Bilan E4", 30, table(["Compétence", "Preuve"], [
    ["C14 Besoin", "10 user stories, critères RGAA, parcours"], ["C15 Cadre technique", "architecture, flux, éco-conception, PoC + avis"],
    ["C16 Agile", "Kanban public, lots courts, branches"], ["C17 Développement", "interface accessible, droits, OWASP, tests"],
    ["C18 CI", "lint, tests PostgreSQL, couverture, image"], ["C19 CD", "GHCR puis release après packaging"]]),
      "En résumé pour E4 : un besoin analysé avec l'accessibilité au cœur, une architecture sobre validée par une preuve de "
      "concept, un pilotage agile tracé, et une chaîne d'intégration et de livraison complète.")

# =========================================================================== E5 (10 min)

slide("E5", "", TITLES["E5"], 15, "<p class='subtitle'>Une alerte analysée et résolue avant la mise en production</p>",
      "Dernière épreuve : la surveillance de l'application et un incident réel.", "section")

slide("E5", "C20", "Métriques et seuils d'alerte", 90, table(
    ["Métrique", "Seuil", "Justification"],
    [["API disponible", "0 pendant 1 min", "visible par l'utilisateur"], ["Erreurs 5xx", "&gt; 5 % sur 5 min", "au-delà : vraie panne"],
     ["Latence p95 (hors chat)", "&gt; 500 ms, 10 min", "les routes répondent en &lt; 50 ms"],
     ["Échecs de connexion", "&gt; 30 en 5 min", "limite 5/min/IP → force brute distribuée"],
     ["Dérive des entrées", "&gt; 0,5 σ, 30 min", "effet « moyen » de Cohen"], ["Hors domaine", "&gt; 20 %, 30 min", "intervalle non garanti"],
     ["Chatbot en secours", "&gt; 30 %, 15 min", "fournisseur en panne ou crédits épuisés"],
     ["Jetons LLM", "&gt; 500 000 / h", "garde-fou budgétaire"]], cls="dense") +
      note("12 règles, vérifiées et testées par promtool en CI ; un test refuse toute règle qui cite une métrique inexistante."),
      "La surveillance repose sur douze règles d'alerte, dont une sonde qui interroge l'API comme un client, chacune avec un seuil justifié : par exemple, la dérive se déclenche au "
      "delà d'un demi écart-type pendant trente minutes, ce qui correspond à un effet moyen au sens de Cohen. Un test refuse "
      "toute règle ou tout panneau qui citerait une métrique que l'application ne publie pas.")

slide("E5", "C20", "Une chaîne d'alerte qui fonctionne de bout en bout", 75, flow(
    ("API /metrics", "métriques métier<br>+ HTTP"), ("Prometheus", "12 règles"), ("Alertmanager", "regroupement,<br>résolution"),
    ("Webhook de l'API", "jeton dédié"), ("Journal JSON", "+ compteur<br>+ liste admin")) + ul(
    "Journalisation : une ligne JSON par requête, identifiant de requête, <strong>jamais</strong> de donnée de santé",
    "Outils justifiés : standards ouverts, gratuits, provisionnés en code", "Ports de supervision limités à 127.0.0.1",
    "<strong>Testée dans Docker</strong> : panne du LLM simulée → alerte reçue 30 s après son déclenchement"),
      "Les alertes vont de Prometheus à Alertmanager, puis au webhook de l'application, protégé par un jeton dédié, qui les "
      "journalise et les rend visibles à l'administrateur. La boucle est testée de bout en bout dans Docker : je simule une "
      "panne du LLM, et le webhook reçoit l'alerte trente secondes après son déclenchement. Les journaux ne contiennent jamais de donnée "
      "de santé.")

slide("E5", "C21", "Incident : détection", 60, cols(code(
    """nutripredict_input_drift_score{feature="height_cm"} 1.045
nutripredict_input_drift_score{feature="sex"}       0.989
nutripredict_input_drift_score{feature="age"}       0.685
nutripredict_predictions_total{...}                40.0"""),
    ul("Bac à sable : <strong>un seul utilisateur</strong> recharge son bilan 40 fois",
       "Trois variables au-dessus de 0,5 : l'alerte de dérive allait se déclencher",
       "Aucune nouvelle population pourtant", "40 prédictions sans un seul appel à /coach/bodyfat")),
      "L'incident. En testant le monitoring en bac à sable, un seul utilisateur a rechargé son bilan quarante fois. Les scores "
      "de dérive sont montés jusqu'à 1,05 sur trois variables : l'alerte allait se déclencher, alors qu'aucune nouvelle "
      "population n'utilisait l'application. Et le compteur affichait quarante prédictions sans un seul appel au modèle.")

slide("E5", "C21", "Diagnostic et reproduction", 105, cols(
    "<ol class='demo'><li>Les métriques : 40 prédictions jamais demandées</li>"
    "<li>Le journal : <code>46 lignes, 1 seul profil distinct</code></li>"
    "<li>Le code : <code>/summary</code> → <code>build_summary</code> → prédiction <strong>instrumentée</strong></li>"
    "<li><strong>Cause racine</strong> : confusion entre afficher un résultat et servir une prédiction</li></ol>",
    "<h2>Reproduit en développement</h2>" + code(
        """>  assert count(PredictionLog) == before + 1
E  AssertionError: assert 40 == (0 + 1)""") +
    ul("Test de non-régression écrit <strong>avant</strong> le correctif", "Débogage tracé dans la carte « Bug » du Kanban")),
      "Le diagnostic, en partant de l'outil de suivi : les métriques, puis le journal, qui contenait 46 lignes pour un seul "
      "profil, puis le code : chaque affichage du bilan appelait la prédiction instrumentée. La cause racine est une confusion "
      "entre afficher un résultat et servir une prédiction. J'ai d'abord reproduit le problème par un test, qui échouait avec "
      "quarante lignes au lieu d'une.")

slide("E5", "C21", "Correctif et versionnement", 105, cols(
    ul("Un profil compte <strong>une fois par jour</strong>, ou quand une nouvelle mesure le change",
       "Sinon : même résultat affiché, sans métrique ni journal",
       "Avertissement « hors domaine » conservé dans les deux cas",
       "Évolution prévue : compteur partagé (Redis) avec plusieurs processus"),
    code("""*   Merge branch 'fix/derive-faux-positif' into dev
|\\
| * fix(monitoring): un affichage du bilan ne
|   compte plus comme une prédiction
|/""") + ul("Suite complète verte, test de non-régression vert", "Analyse : docs/incidents/2026-12-05-derive-faux-positif.md")),
      "Le correctif : un profil ne compte qu'une fois par jour, ou dès qu'une nouvelle mesure le modifie. L'utilisateur voit "
      "exactement le même résultat. Le correctif est versionné sur une branche fix, fusionnée dans dev avec un commit de merge, "
      "et documenté étape par étape.")

slide("E5", "C21", "Une méthode qui se répète", 75, flow(
    ("Détecter", "métrique, journal,<br>alerte"), ("Reproduire", "un test qui échoue<br>d'abord"), ("Corriger", "à la cause,<br>branche fix/"),
    ("Vérifier", "suite complète,<br>pile Docker"), ("Documenter", "analyse datée,<br>carte Kanban")) + ul(
    "<strong>Alerte sur le LLM</strong> : panne simulée dans Docker, alerte reçue 30 s après son déclenchement ; compteurs créés à 0, comme le conseille Prometheus",
    "<strong>Débit de Hugging Face</strong> : adresse résolue une fois, lecture par le CDN, sous le quota",
    "<strong>Coach</strong> : chiffres comparés au calcul de l'application, 6 tests ajoutés"),
      "Cette méthode en cinq étapes sert à chaque fois : détecter, reproduire par un test, corriger la cause, vérifier sur toute la "
      "pile, documenter. Elle a servi aussi pour l'alerte sur le modèle de langage : je simule une panne dans Docker, et l'alerte "
      "arrive trente secondes après son déclenchement. Pour la collecte d'Open Food Facts, qui reste sous le quota de Hugging Face. Et pour le coach, "
      "dont les chiffres sont comparés au calcul de l'application. Chaque fois, un test reste dans la suite et empêche le retour en arrière.")

slide("E5", "", "Ce que je retiens", 60, cols(
    ul("Une métrique métier compte un <strong>événement métier</strong>, pas un affichage",
       "Une alerte se teste comme du code : <strong>il faut la voir partir</strong>",
       "Une référence publiée à battre rend un modèle <strong>défendable</strong>"),
    "<h2>Suite</h2>" + ul("Valider sur une population française", "Suivis réels de 6 à 8 semaines", "Hébergement HDS")),
      "Ce que je retiens : une métrique métier doit compter un événement métier, une alerte se teste en la voyant partir, "
      "et un modèle se "
      "défend quand on le compare à une référence publiée. La suite est écrite : population française, vrais suivis, "
      "hébergement certifié.")

slide("E5", "", "Merci", 15, """<p class="subtitle">Questions</p>
<p class="meta-line">Dépôt : github.com/Rateur/nutri-predict</p>
<p class="meta-line">Matrice des 21 compétences : docs/competences.md</p>""",
      "Merci pour votre attention. Je suis prêt pour vos questions.", "title")


# --------------------------------------------------------------------------- vérification du chronométrage

def check_timing() -> None:
    for ep, target in DURATIONS.items():
        total = sum(s["sec"] for s in S if s["ep"] == ep)
        if total != target:
            raise SystemExit(f"{ep} dure {total // 60} min {total % 60:02d} s au lieu de {target // 60} min")


def mmss(seconds: int) -> str:
    return f"{seconds // 60}:{seconds % 60:02d}"


# --------------------------------------------------------------------------- rendu

CSS = (HERE / "deck.css").read_text(encoding="utf-8")

# Lisible en visio : chaque diapositive prend la plus grande des quatre tailles qui tient au-dessus du pied de page.
FIT = """<script>
addEventListener("load", () => {   // après les images : leur hauteur compte
  for (const slide of document.querySelectorAll(".slide")) {
    const body = slide.querySelector(".body"); if (!body) continue;
    const bottom = slide.querySelector("footer").getBoundingClientRect().top - 12, right = slide.getBoundingClientRect().right - 62;
    const fits = (el) => { const r = el.getBoundingClientRect(); return r.bottom <= bottom && r.right <= right; };
    for (const size of [1.42, 1.28, 1.14, 1]) {
      body.style.zoom = size;
      if ([...body.querySelectorAll("*")].every(fits)) break;
    }
  }
});
</script>"""


def unbreakable(text: str) -> str:
    """Espaces insécables : un nombre, son unité ou sa ponctuation ne se séparent pas en fin de ligne."""
    text = re.sub(r"(?<=\d) (?=\d{3}\b)", "\u202f", text)
    text = re.sub(r"(?<=\d) (?=(?:%|€|M|Go|Ko|s|h|j|min|ans|kcal|kg|g|px|pts)\b|%|€)", "\u00a0", text)
    return re.sub(r" (?=[:;?!»])|(?<=«) ", "\u00a0", text)


def render_deck() -> str:
    pages = []
    for i, s in enumerate(S, start=1):
        tag = f'<span class="tag">{s["ep"]}{" · " + s["comp"] if s["comp"] else ""}</span>'
        if s["kind"] == "title":
            inner = f'<div class="title-page"><img src="../docs/brand/logo-mark.svg" alt="" class="logo"><h1>{s["title"]}</h1>{s["body"]}</div>'
        elif s["kind"] == "section":
            inner = f'<div class="section-page"><p class="ep">{s["ep"]}</p><h1>{e(s["title"].split(" — ")[1])}</h1>{s["body"]}</div>'
        else:
            inner = f'<header>{tag}<h1>{e(s["title"])}</h1></header><div class="body">{s["body"]}</div>'
        footer = f'<footer><span>NutriPredict — RNCP 37827</span><span>{i} / {len(S)}</span></footer>'
        pages.append(f'<section class="slide {s["kind"]}">{unbreakable(inner)}{footer}</section>')
    return f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>NutriPredict — soutenance</title><style>{CSS}</style></head><body>{"".join(pages)}{FIT}</body></html>'


def render_notes() -> str:
    rows, global_t = [], 0
    for ep in DURATIONS:
        ep_t = 0
        rows.append(f'<h2>{e(TITLES[ep])} — {DURATIONS[ep] // 60} min</h2>')
        for i, s in enumerate(S, start=1):
            if s["ep"] != ep:
                continue
            demo = ' class="demo-note"' if s["kind"] == "demo" else ""
            rows.append(f'<div class="note"><div class="when"><strong>{i}</strong><span>{mmss(s["sec"])}</span>'
                        f'<small>épreuve {mmss(ep_t)} → {mmss(ep_t + s["sec"])}</small><small>séance {mmss(global_t)}</small></div>'
                        f'<div><h3>{e(s["title"])}{" · " + s["comp"] if s["comp"] else ""}</h3><p{demo}>{e(s["notes"])}</p></div></div>')
            ep_t += s["sec"]
            global_t += s["sec"]
    intro = ("<h1>NutriPredict — notes orateur</h1><p>Durée de chaque diapositive, heure de début et de fin dans l'épreuve, "
             "et heure dans la séance de 80 minutes. Repère : si l'on est en avance de plus d'une minute, développer les "
             "exemples des diapositives de bilan ; si l'on est en retard, raccourcir la démonstration, jamais les bilans. "
             "Les 10 minutes d'échange suivent : voir docs/soutenance/questions-jury.md.</p>")
    return (f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>Notes orateur</title>'
            f'<style>{(HERE / "notes.css").read_text(encoding="utf-8")}</style></head><body>{intro}{"".join(rows)}</body></html>')


def to_pdf(html_path: Path, pdf_path: Path) -> None:
    browser = next((p for p in (shutil.which("chrome"), shutil.which("msedge"), shutil.which("chromium"),
                                r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                                r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
                    if p and Path(p).exists()), None)
    if browser is None:
        print(f"Aucun navigateur trouvé : ouvrir {html_path} et l'imprimer en PDF.")
        return
    subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--allow-file-access-from-files",
                    "--virtual-time-budget=15000",  # laisse les scripts (Mermaid) dessiner avant l'impression
                    "--generate-pdf-document-outline",   # signets : un titre, une page
                    f"--print-to-pdf={pdf_path}", html_path.as_uri()], check=True, capture_output=True, timeout=180)


def save_outline(name: str, pages: int, chapters: list[tuple[str, int]]) -> None:
    """Page de chaque chapitre d'un PDF, pour le lecteur du site (site/build.py, sans dépendance, ne lit pas les PDF)."""
    path = HERE / "rapports" / "sommaire.json"
    outline = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    outline[name] = {"pages": pages, "chapitres": chapters}
    path.write_text(json.dumps(dict(sorted(outline.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    check_timing()
    deck, notes = HERE / "deck.html", HERE / "notes.html"
    deck.write_text(render_deck(), encoding="utf-8")
    notes.write_text(render_notes(), encoding="utf-8")
    to_pdf(deck, HERE / "NutriPredict-soutenance.pdf")
    to_pdf(notes, HERE / "NutriPredict-notes-orateur.pdf")
    save_outline("diaporama", len(S), [(TITLES[ep], next(i for i, s in enumerate(S, start=1) if s["ep"] == ep)) for ep in DURATIONS])
    per_ep = ", ".join(f"{ep} {sum(s['sec'] for s in S if s['ep'] == ep) // 60} min" for ep in DURATIONS)
    print(f"{len(S)} diapositives ({per_ep}) -> presentation/*.pdf")
    return 0


if __name__ == "__main__":
    sys.exit(main())
