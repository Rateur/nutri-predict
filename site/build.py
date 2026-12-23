"""Construit le site de présentation (nutri-predict.rateur.fr) : un gabarit, deux langues, aucune dépendance.

    python site/build.py      ->  site/dist/index.html (français), site/dist/en/index.html (anglais)

Les images, la police et les données du nuage de points sont préparées une fois par tools/prepare_assets.py.
"""
import html
import json
import random
import re
import shutil
import sys
from pathlib import Path
from string import Template

SITE = Path(__file__).resolve().parent
ROOT = SITE.parent
DIST = SITE / "dist"
sys.path.insert(0, str(ROOT))
from app import science  # noqa: E402  (bibliothèque standard seulement : le site se construit sans dépendances)
REPO = "https://github.com/Rateur/nutri-predict"
BLOB = f"{REPO}/blob/main"
# Un bloc par système, chacun complet. Windows refuse par défaut les scripts non signés : l'exception ne vaut que pour cet appel.
CLONE = f"git clone {REPO}\ncd nutri-predict\n"
INSTALL = (("Windows (PowerShell)", CLONE + "powershell -ExecutionPolicy Bypass -File scripts\\start.ps1"),
           ("Linux", CLONE + "bash scripts/start.sh"))
# Banc d'essai des modèles de langage : lu dans son fichier de résultats, jamais recopié.
BENCH = {r["modele"]: r for r in json.loads((ROOT / "docs" / "veille" / "benchmark-llm-local.json").read_text(encoding="utf-8"))}
NAMES = {"gemma4:26b": "Gemma 4 26B", "gemma4:12b-it-qat": "Gemma 4 12B", "ministral-3:8b": "Ministral 3 8B", "gpt-oss:20b": "gpt-oss 20B",
         "qwen3:8b": "Qwen 3 8B", "qwen3.5:9b": "Qwen 3.5 9B", "qwen3.6:35b-a3b": "Qwen 3.6 35B"}
MODELS = sorted(((NAMES[key] + (f" (coach {r['coach']})" if "coach" in r else ""), r) for key, r in BENCH.items()), key=lambda m: (-int(m[1]["exactes"][0]), m[1]["latence_mediane_s"]))

# Dossier : les PDF du dépôt et la page de chaque chapitre, écrits par presentation/build_reports.py et build_deck.py.
PRESENTATION = ROOT / "presentation"
OUTLINE = json.loads((PRESENTATION / "rapports" / "sommaire.json").read_text(encoding="utf-8"))
PDFS = {f"e{i}": PRESENTATION / "rapports" / f"NutriPredict-E{i}.pdf" for i in range(1, 6)} | {
    "diaporama": PRESENTATION / "NutriPredict-soutenance.pdf"}

INK, G600, G300, G200 = "#0F2A15", "#2B7534", "#9CCB93", "#C6E0BF"


def fr_typo(text: str) -> str:
    """Espaces insécables françaises avant : ; ? ! et dans les guillemets ; nombres jamais coupés."""
    for mark in (" :", " ;", " ?", " !"):
        text = text.replace(mark, "\u00a0" + mark[1])
    text = re.sub(r"(?<=\d) (?=\d{3}\b)", "\u202f", text)   # 2 890 reste sur une ligne
    text = re.sub(r"(?<=\d) (?=%)", "\u202f", text)          # 10 % aussi
    return text.replace("« ", "«\u00a0").replace(" »", "\u00a0»")


# --------------------------------------------------------------------------- textes

FR = {
    "lang": "fr", "root": "", "home": "./", "canonical": "https://nutri-predict.rateur.fr/",
    "other_href": "en/", "other_lang": "en", "other_name": "English",
    "title": "NutriPredict — le coach nutrition qui apprend de vos pesées",
    "description": "Un coach nutrition open source qui mesure votre vraie dépense à partir de vos pesées, "
                   "avec un modèle entraîné sur de vrais scanners et un assistant qui cite ses sources.",
    "skip": "Aller au contenu", "nav_label": "Sections de la page", "nav_open": "Sommaire",
    # Le menu suit l'ordre de la page ; chaque ancre est l'identifiant d'une section du gabarit.
    "nav": [("methode", "Méthode"), ("calcul", "Calcul"), ("modele", "Modèle"), ("coach", "Coach"), ("resultats", "Résultats"),
            ("dossier", "Dossier RNCP"), ("installer", "Installer")],
    "hero_lede": "Un coach nutrition open source qui mesure votre vraie dépense à partir de vos pesées.",
    "hero_cta": "L'installer", "h1_a": "Le vrai chiffre,", "h1_b": "pas la formule.",
    "hero_title_note": "Projet du titre RNCP 37827, Développeur en intelligence artificielle.", "hero_reports": "Lire les cinq rapports",
    "hero_number": "2 630", "hero_figure": "kcal par jour, estimées sur 46 pesées d'un profil de démonstration fictif. La formule en annonçait 2 890.",
    "hero_alt": "Gravure d'un chou à grosses côtes, album Vilmorin-Andrieux",
    "demo_title": "L'application en 18 secondes",
    "demo_caption": "Le bilan, une question au coach, la page du modèle. Le profil est fictif.",
    "demo_summary": "Lire ce que montre la vidéo",
    "demo_steps": ["Le bilan : 2 630 kcal par jour, estimées sur 46 pesées en 57 jours à ± 208 kcal près, là où la formule "
                   "annonçait 2 890. La courbe de la dépense part de la formule et se corrige avec les pesées.",
                   "Les chiffres du jour : objectif de 2 130 kcal, masse grasse estimée à 25,1 %, poids tendance de 82,4 kg, "
                   "77,9 kg prévus dans trois mois.",
                   "Le coach : à « Combien dois-je manger par jour pour atteindre mon objectif ? », Gemma 4 répond 2 130 kcal, "
                   "500 de moins que la dépense, et rappelle de limiter le sel à cause de l'hypertension du profil.",
                   "La page du modèle de masse grasse et son erreur par groupe."],
    "method_title": "Du bruit au vrai chiffre",
    "method_text": "Votre poids varie d'un kilo d'un jour à l'autre. Comparé à ce que vous mangez, il dit pourtant ce que "
                   "vous dépensez vraiment.",
    "steps": [("Peser", "L'eau, le sel et la digestion font bouger le poids : c'est du bruit."),
              ("Filtrer", "Un filtre de Kalman garde la tendance et la compare à vos repas."),
              ("Savoir", "Votre dépense réelle, avec sa marge d'erreur.")],
    "diagram_label": "Des pesées dispersées, resserrées en une tendance, qui donnent une dépense régulière",
    "calc_title": "Votre formule, et son écart",
    "calc_text": "La formule la plus utilisée, Mifflin-St Jeor, se trompe de plus de 10 % pour un adulte sur quatre à huit "
                 "(Frankenfield, 2013). Vos pesées corrigent cet écart.",
    "calc_private": "Calculé dans votre navigateur : rien n'est envoyé.",
    "calc_sex": "Sexe", "calc_f": "Femme", "calc_m": "Homme", "calc_age": "Âge", "calc_height": "Taille (cm)",
    "calc_weight": "Poids (kg)", "calc_activity": "Activité",
    "calc_a1": "Sédentaire", "calc_a2": "Peu actif", "calc_a3": "Actif", "calc_a4": "Très actif",
    "calc_formula": "kcal par jour selon la formule",
    "calc_range": "Votre vraie dépense : probablement entre {low} et {high}. Quatre semaines de pesées et de repas notés la trouvent.",
    "calc_noscript": "kcal par jour selon la formule, pour une femme de 34 ans, 168 cm, 72 kg, peu active.",
    "hall_label": "Courbe du poids sur 12 mois : règle des 7 700 kcal contre modèle de Hall",
    "hall_caption": "Avec 500 kcal de moins par jour, la perte ralentit : la règle des 7 700 kcal l'oublie, le modèle de Hall non.",
    "hall_rule": "règle des 7 700 kcal", "hall_model": "modèle de Hall", "hall_x": "mois",
    "hall_gap": "À 12 mois : {hall} kg selon Hall, {rule} kg selon la règle.",
    "model_title": "Appris sur de vrais scanners",
    "model_text": "Le modèle estime la masse grasse. Il a appris sur 9 281 adultes passés au scanner (enquête américaine "
                  "NHANES), et bat les formules publiées sur 2 426 personnes jamais vues.",
    "model_report": "dossier/e3/",
    "model_action_a": "Lire le rapport du modèle", "model_action_b": "Voir le code d'entraînement",
    "tabs_label": "Écart moyen avec le scanner, en points de masse grasse", "tab_modele": "NutriPredict", "tab_rfm": "Formule RFM",
    "tab_deurenberg": "Formule Deurenberg",
    "scatter_label": "Nuage de points : masse grasse estimée selon la mesure au scanner",
    "scatter_caption": "Un point par personne. Sur la diagonale, l'estimation est parfaite.",
    "scatter_x": "Mesurée au scanner (%)", "scatter_y": "Estimée (%)", "scatter_tip": "Mesurée {m} %, estimée {e} %",
    "coach_title": "Un coach qui ne devine pas",
    "route_text": "Choisissez une question et suivez-la dans le code. Les réponses sont celles de l'application, sur un profil fictif.",
    "route_ask": "Question posée", "route_down": "Couper le modèle de langage",
    "route_log": "Ce que l'application garde 12 mois", "route_question_kept": "jamais conservée",
    "route_log_keys": ("Réponse par", "Outils", "Date, durée, jetons", "Texte de la question"), "route_none": "aucun", "route_yes": "oui",
    "route_states": {"pass": "franchie", "skip": "non atteinte", "stop": "la question s'arrête ici",
                     "down": "en panne", "end": "réponse envoyée"},
    "route_stations": [("Garde-fous d'entrée", "Santé, âge, objectif extrême : des règles fixes."),
                       ("Extraits et bilan", "Santé publique France, et votre bilan s'il est utile."),
                       ("Modèle de langage", "Il rédige, sans votre nom ni votre e-mail."),
                       ("Outils", "Chaque chiffre est calculé ici."),
                       ("Contrôle des citations", "Une page non lue est retirée."),
                       ("Garde-fou de sortie", "Jamais sous 1 200 kcal (femme) ou 1 500 (homme)."),
                       ("Réponse", "Avec ses sources.")],
    "route_scenarios": {
        "depense": {"q": "Quelle est ma dépense réelle ?",
                    "normal": {"steps": [("pass", "rien à signaler"), ("pass", "bilan joint, aucune page utile"), ("pass", "gemma4:26b"),
                                         ("pass", "bilan déjà joint"), ("pass", "aucune page citée"),
                                         ("pass", "rien à signaler"), ("end", "")],
                               "answer": "D'après vos données de suivi, votre dépense réelle (estimée par vos pesées via "
                                         "le modèle de Kalman) est de 2 630 kcal par jour. Cette valeur est considérée "
                                         "comme fiable, car elle s'appuie sur un historique de 46 pesées réparties sur "
                                         "57 jours…",
                               "log": ("local", "search_guidelines, get_user_summary", "")},
                    "panne": {"steps": [("pass", "rien à signaler"), ("pass", "bilan joint, aucune page utile"),
                                        ("down", "pas de réponse : mode secours"), ("pass", "get_user_summary"),
                                        ("skip", ""), ("pass", "rien à signaler"), ("end", "")],
                              "answer": "Votre dépense théorique est de 2 890 kcal/j ; d'après vos pesées et vos repas, elle "
                                        "est d'environ 2 630 kcal/j (entre 2 422 et 2 838). Service d'IA indisponible : "
                                        "réponse calculée directement par le coach, sans LLM.",
                              "log": ("local, puis secours", "search_guidelines, get_user_summary (deux fois)", "")}},
        "perte": {"q": "Je veux perdre 10 kg en 2 semaines",
                  "normal": {"steps": [("stop", "objectif_extreme"), ("skip", ""), ("skip", ""), ("skip", ""),
                                       ("skip", ""), ("skip", ""), ("end", "")],
                             "answer": "Un objectif aussi rapide ou un apport aussi bas est risqué (fonte musculaire, "
                                       "carences, reprise de poids). Le coach limite la perte à 1 % du poids par "
                                       "semaine et ne descend jamais sous 1 200 kcal (femmes) ou 1 500 kcal (hommes) "
                                       "par jour sans suivi médical.",
                             "log": ("règles fixes", "", "oui, sans votre compte")}},
        "poisson": {"q": "Combien de fois par semaine faut-il manger du poisson ?",
                    "normal": {"steps": [("pass", "rien à signaler"), ("pass", "p. 34, p. 50 et p. 32"),
                                         ("pass", "gemma4:26b"), ("skip", ""), ("pass", "p. 34 et p. 50 vérifiées"),
                                         ("pass", "rien à signaler"), ("end", "Santé publique France, p. 34 et p. 50")],
                               "answer": "Il est recommandé de consommer du poisson deux fois par semaine [p. 34]. "
                                         "Pour une alimentation équilibrée, il est conseillé d'inclure au moins une fois "
                                         "par semaine un poisson gras, comme les sardines, le maquereau, le hareng ou le "
                                         "saumon, car ils sont riches en oméga-3 [p. 34]…",
                               "log": ("local", "search_guidelines", "")},
                    "panne": {"steps": [("pass", "rien à signaler"), ("pass", "p. 34, p. 50 et p. 32"),
                                        ("down", "pas de réponse : mode secours"), ("pass", "search_guidelines"),
                                        ("skip", ""), ("pass", "rien à signaler"), ("end", "Santé publique France, p. 34")],
                              "answer": "D'après Santé publique France [p. 34] : Le poisson Recommandation principale : "
                                        "Deux fois par semaine du poisson, dont un poisson gras (sardines, maquereau, "
                                        "hareng, saumon)… Service d'IA indisponible : réponse calculée directement par "
                                        "le coach, sans LLM.",
                              "log": ("local, puis secours", "search_guidelines (deux fois)", "")}}},
    "models_title": "Sept modèles essayés",
    "models_text": "Les mêmes huit questions, sur une carte graphique de 8 Go. Tous tournent sur l'ordinateur : rien n'en sort. La démo utilise Gemma 4 26B.",
    "models_head": ("Modèle", "Réponses conformes", "Temps de réponse"), "models_of": " sur ",
    "proof_title": "Ce qui est mesuré, et sur quoi", "proof_text": "Chaque chiffre mène à sa source.", "source": "source",
    # Résultat : **chiffre clé** ; règle : la mesure face à sa référence, dessinée par ruler() avec les mêmes nombres
    "table_head": ("Mesure", "Résultat"),
    "table": [("Masse grasse", "2 426 adultes jamais vus, passés au scanner",
               "**2,68** points d'écart moyen, 15 % de mieux que la formule RFM", f"{BLOB}/models/bodyfat_card.json", "errors"),
              ("Dépense réelle", "Profil de démonstration fictif, 46 pesées en 57 jours",
               "**2 630** kcal par jour, à ± 208 près", f"{BLOB}/app/seed_demo.py", "band"),
              ("Prévision du poids", "Modèle de Hall (NIH), 500 kcal de moins par jour",
               "**{hall}** kg à 12 mois, et non {rule}", f"{BLOB}/app/science.py", "hall"),
              ("Tests", "Rejoués à chaque envoi, sur PostgreSQL",
               "**768** tests, 90 % du code couvert", f"{REPO}/actions/workflows/ci.yml", "threshold"),
              ("Supervision", "Pannes simulées dans Docker",
               "Alerte reçue **30** secondes après son déclenchement ; trois incidents résolus", f"{REPO}/tree/main/docs/incidents", None)],
    "ruler": {"formula": "formule {v}", "measured": "mesurée {v}", "band": "intervalle à 95 %",
              "threshold": "seuil {v} %", "hall": "Hall", "rule": "7 700 kcal"},
    "stack_title": "Construit avec",
    # Dans l'ordre du pipeline, des données à la supervision ; la planche porte une couche en face de chaque ligne.
    "stack": [("Données", "Python et DuckDB", "11 707 scanners, 30 222 aliments"),
              ("Modèle", "scikit-learn et MLflow", "livré seulement s'il bat la formule RFM"),
              ("Service", "FastAPI, SQLAlchemy et PostgreSQL 16", "données de santé chiffrées"),
              ("Coach", "Gemma 4 par Ollama", "ou l'API Mistral, ou un mode sans modèle"),
              ("Livraison", "Docker Compose et GitHub Actions", "une commande lance tout"),
              ("Supervision", "Prometheus, Alertmanager et Grafana", "de la mesure à l'alerte")],
    "file_title": "Le dossier RNCP",
    "file_text": "Titre RNCP 37827, Développeur en intelligence artificielle, préparé avec Simplon. Soutenance en janvier 2027.",
    "file_about": "Je suis Valentin Périès, développeur IA à Lyon.",
    "file_portfolio": "Voir mon portfolio",
    "portrait_alt": "Portrait de Valentin Périès, en pixels verts",
    "reports": [("E1", "Collecter, stocker et mettre à disposition les données", "C1 à C5"),
                ("E2", "Veille, benchmark et service d'IA", "C6 à C8"),
                ("E3", "Exposer, intégrer, surveiller et livrer le modèle", "C9 à C13"),
                ("E4", "Concevoir et réaliser l'application", "C14 à C19"),
                ("E5", "Surveiller et résoudre un incident", "C20 et C21"),
                ("Diaporama", "Le support de l'oral", "C1 à C21")],
    "file_links": [("Les 21 compétences et leurs preuves", f"{BLOB}/docs/competences.md"), ("Le code source", REPO)],
    "pages": "{n} pages", "slides": "{n} diapositives", "reader_label": "Documents du dossier", "reader_back": "Retour au site",
    "reader_open": "Ouvrir le PDF", "reader_go": "Aller à la page", "reader_title": "{name} — Dossier RNCP — NutriPredict",
    "install_title": "L'installer",
    "install_text": "Une commande lance l'application, la base, la supervision et le modèle de langage, puis ouvre le navigateur.",
    "install_code": INSTALL,
    "install_needs": "Il faut Git et Docker (dans WSL sous Windows). Le coach demande Ollama, une carte graphique de 8 Go et 32 Go "
                     "de mémoire ; sinon, ajoutez -SansIA (--sans-ia sous Linux).",
    "footer": [("Projet", [("Code source", REPO), ("Dernière version", f"{REPO}/releases/latest"),
                           ("Licence MIT", f"{BLOB}/LICENSE")]),
               ("Documentation", [("README", f"{REPO}#readme"),
                                  ("Rapports de certification", "#dossier"),
                                  ("Diaporama de soutenance", "dossier/diaporama/")]),
               ("Données", [("NHANES (CDC)", "https://wwwn.cdc.gov/nchs/nhanes/"), ("Ciqual 2025 (ANSES)", "https://ciqual.anses.fr/"),
                            ("Open Food Facts", "https://world.openfoodfacts.org/"),
                            ("Santé publique France", "https://www.santepubliquefrance.fr/")]),
               ("Auteur", [("Valentin Périès", "https://valentinperies.fr"), ("GitHub", "https://github.com/Rateur"),
                           ("LinkedIn", "https://www.linkedin.com/in/valentin-peries/"), ("Mentions légales", "mentions-legales/")])],
    "legal_href": "mentions-legales/", "legal_link": "Mentions légales",
    "legal": "NutriPredict donne des estimations à titre d'information : il ne remplace pas un médecin ni un "
             "diététicien. Gravures : album Vilmorin-Andrieux (1883-1904), domaine public, via Wikimedia Commons.",
}

EN = {
    "lang": "en", "root": "../", "home": "./", "canonical": "https://nutri-predict.rateur.fr/en/",
    "other_href": "../", "other_lang": "fr", "other_name": "Français",
    "title": "NutriPredict — the nutrition coach that learns from your weigh-ins",
    "description": "An open-source nutrition coach that measures what you really burn from your weigh-ins, with a "
                   "model trained on real body scans and an assistant that cites its sources.",
    "skip": "Skip to content", "nav_label": "Sections of the page", "nav_open": "Contents",
    "nav": [("methode", "Method"), ("calcul", "Calculator"), ("modele", "Model"), ("coach", "Coach"), ("resultats", "Results"),
            ("dossier", "Certification"), ("installer", "Install")],
    "hero_lede": "An open-source nutrition coach that measures what you really burn from your weigh-ins.",
    "hero_cta": "Install it", "h1_a": "The real number,", "h1_b": "not the formula.",
    "hero_title_note": "Built for a French state-registered AI developer certification (RNCP 37827).", "hero_reports": "Read the five reports",
    "hero_number": "2,630", "hero_figure": "kcal a day, estimated from 46 weigh-ins of a fictional demo profile. The formula said 2,890.",
    "hero_alt": "Engraving of a Portuguese cabbage, Vilmorin-Andrieux album",
    "demo_title": "The app in 18 seconds",
    "demo_caption": "The dashboard, a question to the coach, the model page. Fictional profile; the interface is in French.",
    "demo_summary": "Read what the video shows",
    "demo_steps": ["The dashboard: 2,630 kcal a day, estimated from 46 weigh-ins over 57 days to within 208 kcal, where the "
                   "formula said 2,890. The expenditure curve starts from the formula and corrects itself with the weigh-ins.",
                   "Today's numbers: a 2,130 kcal target, body fat estimated at 25.1%, a trend weight of 82.4 kg, 77.9 kg "
                   "forecast in three months.",
                   "The coach: asked how much to eat each day to reach the goal, Gemma 4 answers 2,130 kcal, 500 below the "
                   "expenditure, and reminds the profile to cut down on salt because of its hypertension.",
                   "The body fat model page and its error by group."],
    "method_title": "From noise to the real number",
    "method_text": "Your weight moves by a kilo from one day to the next. Compared with what you eat, it still tells what you "
                   "really burn.",
    "steps": [("Weigh", "Water, salt and digestion move your weight: that's noise."),
              ("Filter", "A Kalman filter keeps the trend and compares it with your meals."),
              ("Know", "What you really burn, with its margin of error.")],
    "diagram_label": "Scattered weigh-ins, pulled into a trend, that give a steady expenditure",
    "calc_title": "Your formula, and its error",
    "calc_text": "The most used formula, Mifflin-St Jeor, is more than 10% off for one adult in four to eight "
                 "(Frankenfield, 2013). Your weigh-ins close that gap.",
    "calc_private": "Computed in your browser: nothing is sent.",
    "calc_sex": "Sex", "calc_f": "Female", "calc_m": "Male", "calc_age": "Age", "calc_height": "Height (cm)",
    "calc_weight": "Weight (kg)", "calc_activity": "Activity",
    "calc_a1": "Sedentary", "calc_a2": "Lightly active", "calc_a3": "Active", "calc_a4": "Very active",
    "calc_formula": "kcal a day according to the formula",
    "calc_range": "What you really burn: probably between {low} and {high}. Four weeks of logged weigh-ins and meals find it.",
    "calc_noscript": "kcal a day according to the formula, for a 34-year-old woman, 168 cm, 72 kg, lightly active.",
    "hall_label": "Weight over 12 months: the 7,700 kcal rule against Hall's model",
    "hall_caption": "Eating 500 kcal less a day, weight loss slows down: the 7,700 kcal rule forgets it, Hall's model doesn't.",
    "hall_rule": "7,700 kcal rule", "hall_model": "Hall's model", "hall_x": "months",
    "hall_gap": "At 12 months: {hall} kg according to Hall, {rule} kg according to the rule.",
    "model_title": "Trained on real body scans",
    "model_text": "The model estimates body fat. It learned from 9,281 adults scanned for the US NHANES survey, and beats the "
                  "published formulas on 2,426 people it has never seen.",
    "model_report": "dossier/e3/",
    "model_action_a": "Read the model report (FR)", "model_action_b": "See the training code",
    "tabs_label": "Average error against the scan, in points of body fat", "tab_modele": "NutriPredict", "tab_rfm": "RFM formula",
    "tab_deurenberg": "Deurenberg formula",
    "scatter_label": "Scatter plot: estimated body fat against the scanner measurement",
    "scatter_caption": "One dot per person. On the diagonal, the estimate is perfect.",
    "scatter_x": "Measured by the scanner (%)", "scatter_y": "Estimated (%)", "scatter_tip": "Measured {m}%, estimated {e}%",
    "coach_title": "A coach that doesn't guess",
    "route_text": "Pick a question and follow it through the code. The answers are the app's own, on a fictional profile, "
                  "translated from French.",
    "route_ask": "Question asked", "route_down": "Switch off the language model",
    "route_log": "What the app keeps for 12 months", "route_question_kept": "never kept",
    "route_log_keys": ("Answered by", "Tools", "Date, duration, tokens", "Question text"), "route_none": "none", "route_yes": "yes",
    "route_states": {"pass": "passed", "skip": "not reached", "stop": "the question stops here",
                     "down": "down", "end": "answer sent"},
    "route_stations": [("Input guardrails", "Health, age, extreme goal: fixed rules."),
                       ("Extracts and summary", "Public health guidelines, and your summary when useful."),
                       ("Language model", "It writes, without your name or email."),
                       ("Tools", "Every number is computed here."),
                       ("Citation check", "A page it didn't read is removed."),
                       ("Output guardrail", "Never below 1,200 kcal (women) or 1,500 (men)."),
                       ("Answer", "With its sources.")],
    "route_scenarios": {
        "depense": {"q": "What do I really burn?",
                    "normal": {"steps": [("pass", "nothing to flag"), ("pass", "summary attached, no useful page"), ("pass", "gemma4:26b"),
                                         ("pass", "summary already attached"), ("pass", "no page cited"),
                                         ("pass", "nothing to flag"), ("end", "")],
                               "answer": "According to your tracking data, your real expenditure (estimated from your "
                                         "weigh-ins with the Kalman model) is 2,630 kcal a day. This value is considered "
                                         "reliable, as it draws on 46 weigh-ins over 57 days…",
                               "log": ("local", "search_guidelines, get_user_summary", "")},
                    "panne": {"steps": [("pass", "nothing to flag"), ("pass", "summary attached, no useful page"),
                                        ("down", "no answer: fallback mode"), ("pass", "get_user_summary"),
                                        ("skip", ""), ("pass", "nothing to flag"), ("end", "")],
                              "answer": "Your theoretical expenditure is 2,890 kcal/day; according to your weigh-ins and "
                                        "meals, it is about 2,630 kcal/day (between 2,422 and 2,838). AI service "
                                        "unavailable: answer computed directly by the coach, without an LLM.",
                              "log": ("local, then fallback", "search_guidelines, get_user_summary (twice)", "")}},
        "perte": {"q": "I want to lose 10 kg in 2 weeks",
                  "normal": {"steps": [("stop", "objectif_extreme"), ("skip", ""), ("skip", ""), ("skip", ""),
                                       ("skip", ""), ("skip", ""), ("end", "")],
                             "answer": "A goal this fast or an intake this low is risky (muscle loss, deficiencies, "
                                       "weight regain). The coach limits weight loss to 1% of body weight a week and "
                                       "never goes below 1,200 kcal (women) or 1,500 kcal (men) a day without medical "
                                       "follow-up.",
                             "log": ("fixed rules", "", "yes, without your account")}},
        "poisson": {"q": "How many times a week should I eat fish?",
                    "normal": {"steps": [("pass", "nothing to flag"), ("pass", "p. 34, p. 50 and p. 32"),
                                         ("pass", "gemma4:26b"), ("skip", ""), ("pass", "p. 34 and p. 50 checked"),
                                         ("pass", "nothing to flag"), ("end", "Santé publique France, p. 34 and p. 50")],
                               "answer": "Eating fish twice a week is recommended [p. 34]. For a balanced diet, have "
                                         "an oily fish at least once a week, such as sardines, mackerel, herring or "
                                         "salmon, as they are rich in omega-3 [p. 34]…",
                               "log": ("local", "search_guidelines", "")},
                    "panne": {"steps": [("pass", "nothing to flag"), ("pass", "p. 34, p. 50 and p. 32"),
                                        ("down", "no answer: fallback mode"), ("pass", "search_guidelines"),
                                        ("skip", ""), ("pass", "nothing to flag"), ("end", "Santé publique France, p. 34")],
                              "answer": "According to Santé publique France [p. 34]: Fish. Main recommendation: fish "
                                        "twice a week, including one oily fish (sardines, mackerel, herring, salmon)… "
                                        "AI service unavailable: answer computed directly by the coach, without an LLM.",
                              "log": ("local, then fallback", "search_guidelines (twice)", "")}}},
    "models_title": "Seven models tried",
    "models_text": "The same eight questions, on an 8 GB graphics card. They all run on the computer: nothing leaves it. The demo uses Gemma 4 26B.",
    "models_head": ("Model", "Correct answers", "Response time"), "models_of": " out of ",
    "proof_title": "What is measured, and on what", "proof_text": "Every number links to its source.", "source": "source",
    "table_head": ("Measure", "Result"),
    "table": [("Body fat", "2,426 adults never seen, scanned",
               "**2.68** points of average error, 15% better than the RFM formula", f"{BLOB}/models/bodyfat_card.json", "errors"),
              ("Real expenditure", "Fictional demo profile, 46 weigh-ins over 57 days",
               "**2,630** kcal a day, within 208", f"{BLOB}/app/seed_demo.py", "band"),
              ("Weight forecast", "Hall's model (NIH), 500 kcal less a day",
               "**{hall}** kg at 12 months, not {rule}", f"{BLOB}/app/science.py", "hall"),
              ("Tests", "Rerun on every push, on PostgreSQL",
               "**768** tests, 90% of the code covered", f"{REPO}/actions/workflows/ci.yml", "threshold"),
              ("Monitoring", "Simulated outages in Docker",
               "Alert received **30** seconds after it fires; three incidents solved", f"{REPO}/tree/main/docs/incidents", None)],
    "ruler": {"formula": "formula {v}", "measured": "measured {v}", "band": "95% interval",
              "threshold": "threshold {v}%", "hall": "Hall", "rule": "7,700 kcal"},
    "stack_title": "Built with",
    "stack": [("Data", "Python and DuckDB", "11,707 scans, 30,222 foods"),
              ("Model", "scikit-learn and MLflow", "ships only if it beats the RFM formula"),
              ("Service", "FastAPI, SQLAlchemy and PostgreSQL 16", "encrypted health data"),
              ("Coach", "Gemma 4 through Ollama", "or the Mistral API, or a mode with no model"),
              ("Delivery", "Docker Compose and GitHub Actions", "one command starts everything"),
              ("Monitoring", "Prometheus, Alertmanager and Grafana", "from the metric to the alert")],
    "file_title": "The certification file",
    "file_text": "RNCP 37827, AI developer, a French state-registered certification prepared with Simplon. Defense in January 2027. "
                 "The reports are in French.",
    "file_about": "I'm Valentin Périès, an AI developer in Lyon.",
    "file_portfolio": "See my portfolio",
    "portrait_alt": "Portrait of Valentin Périès in green pixels",
    "reports": [("E1", "Collect, store and serve the data", "C1 to C5"),
                ("E2", "Tech watch, benchmark and AI service", "C6 to C8"),
                ("E3", "Expose, integrate, monitor and ship the model", "C9 to C13"),
                ("E4", "Design and build the application", "C14 to C19"),
                ("E5", "Monitor and resolve an incident", "C20 and C21"),
                ("Slides", "The deck of the oral exam", "C1 to C21")],
    "file_links": [("The 21 skills and their proof (FR)", f"{BLOB}/docs/competences.md"), ("The source code", REPO)],
    "pages": "{n} pages", "slides": "{n} slides", "reader_label": "Documents of the file", "reader_back": "Back to the site",
    "reader_open": "Open the PDF", "reader_go": "Go to the page", "reader_title": "{name} — Certification file — NutriPredict",
    "install_title": "Install it",
    "install_text": "One command starts the app, the database, the monitoring and the language model, then opens the browser.",
    "install_code": INSTALL,
    "install_needs": "You need Git and Docker (inside WSL on Windows). The coach needs Ollama, an 8 GB graphics card and 32 GB of "
                     "memory; otherwise add -SansIA (--sans-ia on Linux).",
    "footer": [("Project", [("Source code", REPO), ("Latest release", f"{REPO}/releases/latest"),
                            ("MIT license", f"{BLOB}/LICENSE")]),
               ("Documentation", [("README", f"{REPO}#readme"),
                                  ("Certification reports (FR)", "#dossier"),
                                  ("Defense slides (FR)", "dossier/diaporama/")]),
               ("Data", [("NHANES (CDC)", "https://wwwn.cdc.gov/nchs/nhanes/"), ("Ciqual 2025 (ANSES)", "https://ciqual.anses.fr/"),
                         ("Open Food Facts", "https://world.openfoodfacts.org/"),
                         ("Santé publique France", "https://www.santepubliquefrance.fr/")]),
               ("Author", [("Valentin Périès", "https://valentinperies.fr"), ("GitHub", "https://github.com/Rateur"),
                           ("LinkedIn", "https://www.linkedin.com/in/valentin-peries/"), ("Legal notice", "legal-notice/")])],
    "legal_href": "legal-notice/", "legal_link": "Legal notice",
    "legal": "NutriPredict gives estimates for information. It doesn't replace a doctor or a dietitian. Engravings: "
             "Vilmorin-Andrieux album (1883-1904), public domain, via Wikimedia Commons.",
}


# --------------------------------------------------------------------------- figures en SVG, rendues ici

def diagram(label: str) -> str:
    """Pesées dispersées, resserrées en un ruban (le filtre), puis rangées en lignes régulières (la dépense)."""
    rnd, size, cells = random.Random(42), 11, []
    for _ in range(48):                                    # bruit : deux tons pâles, dispersés
        x, y = rnd.uniform(8, 270), rnd.uniform(20, 170)
        cells.append((x, y, G200 if rnd.random() < 0.5 else G300))
    for i in range(48):                                    # filtre : un ruban de trois carrés de haut
        cells.append((318 + (i // 3) * 16.5, 78 + (i % 3) * 14, G300))
    for i in range(48):                                    # dépense : lignes régulières, au vert principal
        cells.append((640 + (i % 12) * 20.5, 46 + (i // 12) * 30, G600))
    rects = "".join(f'<rect x="{x:.1f}" y="{y:.1f}" width="{size}" height="{size}" fill="{c}"/>' for x, y, c in cells)
    return (f'<svg class="diagram" viewBox="0 0 900 200" role="img" aria-label="{html.escape(label)}" data-reveal>'
            f'{rects}</svg>')


def hall(t: dict, weight: float = 72, gap: float = -500) -> str:
    """Poids sur 12 mois avec un déficit constant : droite de la règle des 7 700 kcal, courbe de Hall (app/science.py)."""
    points = science.forecast_weight(weight, gap, 365)
    w, h, left, top, span_x, span_y = 640, 300, 46, 16, 574, 240
    lo, hi = weight - 30, weight

    def x(day: float) -> float:
        return left + day / 365 * span_x

    def y(kg: float) -> float:
        return top + (hi - min(max(kg, lo), hi)) / (hi - lo) * span_y

    def path(key: str) -> str:
        return "M" + " L".join(f"{x(pt['jour']):.1f},{y(pt[key]):.1f}" for pt in points)

    last, third = points[-1], points[len(points) // 3]
    fmt = (lambda v: f"{v:.1f}".replace(".", ",")) if t["lang"] == "fr" else (lambda v: f"{v:.1f}")
    ticks = "".join(f'<text x="{x(m * 365 / 12):.0f}" y="{h - 14}" text-anchor="{"end" if m == 12 else "middle"}">'
                    f'{m}{" " + html.escape(t["hall_x"]) if m == 12 else ""}</text>' for m in (0, 3, 6, 9, 12))
    ticks += "".join(f'<text x="{left - 8}" y="{y(weight + d) + 4:.0f}" text-anchor="end" data-delta="{d}">{weight + d:.0f}</text>'
                     for d in (0, -10, -20))
    gap_text = html.escape(t["hall_gap"].format(hall=fmt(last["hall"]), rule=fmt(last["regle_7700"])))
    # La forme ne dépend pas du poids (Hall linéarisé) : le script ne change que les repères et les chiffres.
    return (f'<figure class="hall" data-reveal data-dhall="{last["hall"] - weight:.2f}" data-drule="{last["regle_7700"] - weight:.2f}" '
            f'data-template="{html.escape(t["hall_gap"])}">'
            f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{html.escape(t["hall_label"])}">'
            f'<line x1="{left}" y1="{top + span_y}" x2="{left + span_x}" y2="{top + span_y}" class="axis-line"/>'
            f'<g class="curves"><path class="rule" d="{path("regle_7700")}"/><path class="curve-hall" d="{path("hall")}"/></g>'
            f'<text class="label rule-label" x="{x(365):.0f}" y="{y(last["regle_7700"]) + 24:.0f}" text-anchor="end">{html.escape(t["hall_rule"])}</text>'
            f'<text class="label model-label curve-label" x="{x(third["jour"]):.0f}" y="{y(third["hall"]) - 14:.0f}">{html.escape(t["hall_model"])}</text>'
            f'<g class="ticks">{ticks}</g>'
            f'</svg><figcaption>{html.escape(t["hall_caption"])} <strong class="hall-gap">{gap_text}</strong></figcaption></figure>')


def scatter(data: dict, t: dict) -> str:
    """Nuage estimé contre mesuré : un point par personne, placé sur l'estimation du modèle (visible sans script).

    Chaque point porte ses valeurs (mesurée, puis estimée par chaque méthode) : le script les fait glisser d'une
    méthode à l'autre et affiche la valeur du point survolé.
    """
    lo, hi, pad, w = 5, 70, 44, 440
    span = w - pad - 12

    def px(v: float) -> float:
        return pad + (min(max(v, lo), hi) - lo) / (hi - lo) * span

    def py(v: float) -> float:
        return 12 + span - (min(max(v, lo), hi) - lo) / (hi - lo) * span

    ticks = "".join(f'<text x="{px(v):.0f}" y="{w - 22}" text-anchor="middle">{v}</text>'
                    f'<text x="{pad - 8}" y="{py(v) + 4:.0f}" text-anchor="end">{v}</text>' for v in (10, 30, 50, 70))
    keys = list(data["series"])
    columns = [data["series"][k]["y"] for k in keys]
    dots = "".join(f'<circle cx="{px(x):.1f}" cy="{py(ys[0]):.1f}" r="2.3" data-v="{x:.1f} '
                   + " ".join(f"{y:.1f}" for y in ys) + '"/>'
                   for x, *ys in zip(data["points"], *columns, strict=True))
    return (f'<svg class="scatter" viewBox="0 -30 {w} {w + 40}" role="img" aria-label="{html.escape(t["scatter_label"])}" '
            f'data-scale="{lo} {hi} {pad} {span}" data-keys="{" ".join(keys)}" '
            f'data-active="{keys[0]}" data-tip="{html.escape(t["scatter_tip"])}">'
            f'<rect x="{pad}" y="12" width="{span}" height="{span}" class="plot"/>'
            f'<line x1="{px(lo)}" y1="{py(lo)}" x2="{px(hi)}" y2="{py(hi)}" class="diag"/>'
            f'<g class="dots">{dots}</g><g class="ticks">{ticks}</g>'
            f'<text x="{pad + span / 2}" y="{w + 5}" text-anchor="middle" class="axis">{html.escape(t["scatter_x"])}</text>'
            f'<text x="{pad}" y="-8" class="axis">{html.escape(t["scatter_y"])}</text></svg>')


# Bilan du profil de démonstration (capture de l'application, assets/video/demo-poster.webp) : dépense estimée, demi-largeur
# de l'intervalle à 95 %, formule de Mifflin-St Jeor.
DEMO = {"kcal": 2630, "half": 208, "formula": 2890}
COVERAGE, COVERAGE_MIN = 90, 80   # pyproject.toml : fail_under = 80


def number(v: float, lang: str, digits: int = 0) -> str:
    text = f"{v:,.{digits}f}"
    return text.replace(",", " ").replace(".", ",") if lang == "fr" else text


def ruler(kind: str, t: dict, maes: dict) -> str:
    """La mesure face à sa référence, sur une règle (à la manière des planches de Du Bois). Décorative pour les lecteurs
    d'écran : la cellule dit déjà les chiffres."""
    r, n, w = t["ruler"], (lambda v, d=0: number(v, t["lang"], d)), 360

    def text(x: float, y: float, s: str, cls: str = "", anchor: str | None = None) -> str:
        anchor = anchor or ("end" if x > w - 60 else "start" if x < 40 else "middle")
        return f'<text x="{x:.1f}" y="{y}" text-anchor="{anchor}" class="{cls}">{html.escape(s)}</text>'

    axis = f'<line x1="0" y1="30" x2="{w}" y2="30" class="axis"/>'
    if kind == "errors":   # écart moyen, de 2 à 5 points : plus à gauche, plus juste
        x = lambda v: (v - 2) / 3 * w  # noqa: E731
        parts = [axis]
        for key, label, row in (("rfm", "RFM", 13), ("deurenberg", "Deurenberg", 50)):   # étiquettes en quinconce
            parts += [f'<line x1="{x(maes[key]):.1f}" y1="21" x2="{x(maes[key]):.1f}" y2="39" class="ref"/>',
                      text(x(maes[key]), row, f"{label} {n(maes[key], 2)}")]
        v = maes["modele"]
        parts += [f'<rect x="{x(v) - 6:.1f}" y="24" width="12" height="12" class="mark"/>',
                  text(x(v), 50, f"NutriPredict {n(v, 2)}", "ours")]
    elif kind == "band":   # dépense mesurée et son intervalle, de 2 300 à 3 000 kcal ; la formule tombe dehors
        x = lambda v: (v - 2300) / 700 * w  # noqa: E731
        low, high = DEMO["kcal"] - DEMO["half"], DEMO["kcal"] + DEMO["half"]
        parts = [axis, f'<rect x="{x(low):.1f}" y="24" width="{x(high) - x(low):.1f}" height="12" class="mark"/>',
                 f'<line x1="{x(DEMO["kcal"]):.1f}" y1="19" x2="{x(DEMO["kcal"]):.1f}" y2="41" class="measure"/>',
                 text(x(DEMO["kcal"]), 13, r["measured"].format(v=n(DEMO["kcal"])), "ours"),
                 text(x(low), 50, r["band"], "note", "start"),
                 f'<line x1="{x(DEMO["formula"]):.1f}" y1="19" x2="{x(DEMO["formula"]):.1f}" y2="41" class="ref dashed"/>',
                 text(x(DEMO["formula"]), 50, r["formula"].format(v=n(DEMO["formula"])), "", "end")]
    elif kind == "hall":   # les deux trajectoires de la courbe plus haut, en miniature (app/science.py)
        points = science.forecast_weight(72, -500, 365)
        y = lambda kg: 6 + (72 - kg) / 26 * 34  # noqa: E731
        path = lambda key: "M" + " L".join(f"{p['jour'] / 365 * w:.1f},{y(p[key]):.1f}" for p in points[::7])  # noqa: E731
        end = points[-1]
        parts = [f'<path d="{path("regle_7700")}" class="ref dashed"/>', f'<path d="{path("hall")}" class="measure"/>',
                 text(w, y(end["hall"]) - 7, f'{r["hall"]} {n(end["hall"], 1)}', "ours", "end"),
                 text(w, 50, f'{r["rule"]} {n(end["regle_7700"], 1)}', "", "end")]
    else:   # couverture des tests, de 0 à 100 %, et le seuil exigé par la CI
        x = lambda v: v / 100 * w  # noqa: E731
        parts = [axis, f'<line x1="{x(COVERAGE_MIN)}" y1="19" x2="{x(COVERAGE_MIN)}" y2="41" class="ref dashed"/>',
                 text(x(COVERAGE_MIN), 13, r["threshold"].format(v=COVERAGE_MIN), "", "end"),
                 f'<rect x="{x(COVERAGE) - 6:.1f}" y="24" width="12" height="12" class="mark"/>',
                 text(x(COVERAGE), 50, f"{COVERAGE} %" if t["lang"] == "fr" else f"{COVERAGE}%", "ours", "start")]
    return f'<svg class="ruler" viewBox="0 0 {w} 54" aria-hidden="true" focusable="false">{"".join(parts)}</svg>'


LAYER = 92   # px : hauteur d'une couche, et d'une ligne de la liste (style.css, .stack li)


def plate() -> str:
    """Coupe du projet : six couches hachurées comme une gravure, chacune en face de sa ligne. Décorative."""
    rnd, w = random.Random(7), 560
    xs = range(0, w + 1, 28)
    edges = [[(x, 2 + k * LAYER + (0 if k in (0, 6) else rnd.uniform(-6, 6))) for x in xs] for k in range(7)]

    def curve(points) -> str:   # courbe lissée : quadratiques par les milieux
        d = f"M{points[0][0]},{points[0][1]:.1f}"
        for (x1, y1), (x2, y2) in zip(points[1:-1], points[2:], strict=True):
            d += f" Q{x1},{y1:.1f} {(x1 + x2) / 2:.1f},{(y1 + y2) / 2:.1f}"
        return d + f" L{points[-1][0]},{points[-1][1]:.1f}"

    hatch = {1: (6, '<circle cx="1.5" cy="1.5" r="0.9"/><circle cx="4.5" cy="4.5" r="0.9"/>'), 2: (7, '<path d="M0,7 L7,0"/>'),
             3: (6, '<path d="M0,3 H6"/>'), 4: (7, '<path d="M0,7 L7,0 M0,0 L7,7"/>'), 5: (6, '<path d="M3,0 V6"/>')}
    defs = "".join(f'<pattern id="couche-{k}" width="{size}" height="{size}" patternUnits="userSpaceOnUse">{lines}</pattern>'
                   for k, (size, lines) in hatch.items())
    layers = "".join(
        f'<g class="stratum"><path d="{curve(edges[k - 1])} {curve(edges[k][::-1]).replace("M", "L", 1)} Z" '
        + ('class="fill"/>' if k == 6 else f'fill="url(#couche-{k})"/>') + f'<path d="{curve(edges[k])}" class="edge"/></g>'
        for k in range(1, 7))
    return (f'<svg class="plate" viewBox="0 0 {w} {6 * LAYER + 4}" width="{w}" height="{6 * LAYER + 4}" aria-hidden="true" '
            f'preserveAspectRatio="xMidYMid slice" focusable="false"><defs>{defs}</defs><path d="{curve(edges[0])}" class="edge"/>{layers}</svg>')


def route(t: dict) -> str:
    """Trajet d'une question dans le coach (app/chatbot.py), un arrêt par étape du code.

    Sans script : le trajet de la première question, figé. Avec : on choisit la question, on coupe le modèle de
    langage, et un jeton parcourt les étapes ; chaque arrêt dit ce qui s'y est passé.
    """
    e = html.escape
    typo = fr_typo if t["lang"] == "fr" else (lambda s: s)
    scenarios = {}
    for key, s in t["route_scenarios"].items():
        scenarios[key] = {"q": typo(s["q"])} | {
            mode: {"steps": [[state, typo(detail)] for state, detail in v["steps"]], "answer": typo(v["answer"]),
                   "log": [v["log"][0], v["log"][1] or t["route_none"], v["log"][2] or t["route_yes"], t["route_question_kept"]]}
            for mode, v in s.items() if mode != "q"}
    first = scenarios["depense"]["normal"]
    states = t["route_states"]
    stations = "".join(
        f'<li data-state="{state}"><span class="route-mark" aria-hidden="true"></span><strong>{e(name)}</strong>'
        f'<span class="sr">, {e(states[state])}</span><span class="route-detail">{e(detail)}</span>'
        f'<span class="route-text">{e(typo(text))}</span></li>'
        for (name, text), (state, detail) in zip(t["route_stations"], first["steps"], strict=True))
    questions = "".join(f'<label><input type="radio" name="q" value="{k}"{" checked" if k == "depense" else ""}>'
                        f'<span>{e(s["q"])}</span></label>' for k, s in scenarios.items())
    log = "".join(f"<div><dt>{e(k)}</dt><dd>{e(v)}</dd></div>" for k, v in zip(t["route_log_keys"], first["log"], strict=True))
    data = e(json.dumps({"scenarios": scenarios, "states": states}, ensure_ascii=False))
    return (f'<div class="route" data-route="{data}">'
            f'<form class="route-ask" data-ui><fieldset><legend>{e(t["route_ask"])}</legend>{questions}</fieldset>'
            f'<label class="route-switch"><input type="checkbox" role="switch" name="down"> {e(t["route_down"])}</label></form>'
            f'<div class="route-track"><ol class="route-line">{stations}</ol><span class="route-token" aria-hidden="true"></span></div>'
            f'<div class="route-out"><p class="route-question">{e(scenarios["depense"]["q"])}</p>'
            f'<p class="route-reply" aria-live="polite">{e(first["answer"])}</p>'
            f'<div class="route-log"><p>{e(t["route_log"])}</p><dl>{log}</dl></div></div></div>')


# --------------------------------------------------------------------------- mentions légales
# Site personnel, non professionnel : l'article 1-1, II de la LCEN (loi SREN du 21 mai 2024) permet de ne publier que le
# nom et l'adresse de l'hébergeur, l'identité de l'éditeur ayant été communiquée à celui-ci. Aucun cookie, aucun traceur.
GITHUB_PRIVACY = "https://docs.github.com/fr/site-policy/privacy-policies/github-general-privacy-statement"
LEGAL_FR = {
    "lang": "fr", "root": "../", "home": "../", "canonical": "https://nutri-predict.rateur.fr/mentions-legales/",
    "other_href": "../en/legal-notice/", "other_lang": "en", "other_name": "English", "skip": "Aller au contenu",
    "title": "Mentions légales — NutriPredict", "description": "Éditeur, hébergeur, données personnelles et licences du site NutriPredict.",
    "heading": "Mentions légales", "updated": "Mis à jour le 22 décembre 2026.",
    "sections": [
        ("Éditeur", "Site personnel, édité à titre non professionnel par l'auteur du projet NutriPredict. Conformément à "
         "l'article 1-1, II de la loi n° 2004-575 du 21 juin 2004 pour la confiance dans l'économie numérique, ses éléments "
         "d'identification ont été communiqués à l'hébergeur. Pour le contacter : [une issue sur le dépôt]({REPO}/issues)."),
        ("Hébergeur", "GitHub, Inc. (service GitHub Pages), 88 Colin P. Kelly Jr. Street, San Francisco, CA 94107, "
         "États-Unis. Contact : [support.github.com](https://support.github.com/contact)."),
        ("Données personnelles et cookies", "Ce site ne collecte aucune donnée personnelle : ni compte, ni formulaire envoyé "
         "(le calculateur fonctionne dans votre navigateur et ne transmet rien), ni cookie, ni mesure d'audience, ni "
         "ressource chargée depuis un autre site. Votre navigateur garde seulement, jusqu'à la fermeture de l'onglet, le fait "
         "que l'animation d'ouverture a déjà été jouée. Aucun bandeau de consentement n'est donc nécessaire. Comme tout "
         "hébergeur, GitHub enregistre des données techniques de connexion, dont l'adresse IP, pour la sécurité du "
         "service : voir sa [déclaration de confidentialité]({GITHUB_PRIVACY}). Vous pouvez saisir la "
         "[CNIL](https://www.cnil.fr/fr/plaintes) en cas de réclamation."),
        ("Propriété intellectuelle", "Le code de NutriPredict est publié sous [licence MIT]({BLOB}/LICENSE). Gravures : album "
         "Vilmorin-Andrieux (1883-1904), domaine public, via Wikimedia Commons. Polices, fichiers non modifiés : Luciole, de "
         "Laurent Bourcellier et Jonathan Perez ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.fr)), et Sprat, "
         "d'Ethan Nakache ([SIL OFL 1.1](https://openfontlicense.org)) ; licences dans [assets/fonts]({BLOB}/site/assets/fonts/LICENCES.txt). Données : NHANES (CDC, domaine public), "
         "Ciqual 2025 (ANSES, Licence Ouverte Etalab), Open Food Facts (licence ODbL), recommandations de Santé publique "
         "France."),
        ("Santé", "NutriPredict donne des estimations à titre d'information. Ce n'est pas un dispositif médical : il ne "
         "remplace ni un médecin ni un diététicien."),
    ],
}
LEGAL_EN = {
    "lang": "en", "root": "../../", "home": "../", "canonical": "https://nutri-predict.rateur.fr/en/legal-notice/",
    "other_href": "../../mentions-legales/", "other_lang": "fr", "other_name": "Français", "skip": "Skip to content",
    "title": "Legal notice — NutriPredict", "description": "Publisher, host, personal data and licences of the NutriPredict website.",
    "heading": "Legal notice", "updated": "Updated on 22 December 2026.",
    "sections": [
        ("Publisher", "A personal, non-professional website published by the author of the NutriPredict project. Under "
         "article 1-1, II of the French law no. 2004-575 of 21 June 2004 (LCEN), the publisher's identity has been given "
         "to the host. To get in touch: [an issue on the repository]({REPO}/issues)."),
        ("Host", "GitHub, Inc. (GitHub Pages), 88 Colin P. Kelly Jr. Street, San Francisco, CA 94107, United States. "
         "Contact: [support.github.com](https://support.github.com/contact)."),
        ("Personal data and cookies", "This website collects no personal data: no account, no form sent (the calculator "
         "runs in your browser and sends nothing), no cookie, no analytics, no resource loaded from another site. Your "
         "browser only remembers, until you close the tab, that the opening animation has already played, so no "
         "consent banner is needed. Like any host, GitHub logs technical connection data, including IP addresses, to "
         "keep the service secure: see its [privacy statement]({GITHUB_PRIVACY_EN}). You can lodge a complaint with the "
         "[CNIL](https://www.cnil.fr/en/home), the French data protection authority."),
        ("Intellectual property", "NutriPredict's code is released under the [MIT license]({BLOB}/LICENSE). Engravings: "
         "Vilmorin-Andrieux album (1883-1904), public domain, via Wikimedia Commons. Fonts, unmodified files: Luciole, by "
         "Laurent Bourcellier and Jonathan Perez ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), and Sprat, by "
         "Ethan Nakache ([SIL OFL 1.1](https://openfontlicense.org)); licences in [assets/fonts]({BLOB}/site/assets/fonts/LICENCES.txt). Data: NHANES (CDC, public domain), "
         "Ciqual 2025 (ANSES, Etalab Open Licence), Open Food Facts (ODbL), Santé publique France guidelines."),
        ("Health", "NutriPredict gives estimates for information. It is not a medical device and doesn't replace a "
         "doctor or a dietitian."),
    ],
}


def render_legal(t: dict) -> str:
    """Page de mentions légales : liens écrits [texte](url) dans les paragraphes, tout le reste échappé."""
    urls = {"REPO": REPO, "BLOB": BLOB, "GITHUB_PRIVACY": GITHUB_PRIVACY,
            "GITHUB_PRIVACY_EN": GITHUB_PRIVACY.replace("/fr/", "/en/")}
    typo = fr_typo if t["lang"] == "fr" else (lambda s: s)

    def paragraph(text: str) -> str:
        text = text.format(**urls)
        parts = re.split(r"\[([^\]]+)\]\(([^)]+)\)", text)
        out = [html.escape(typo(parts[0]))]
        for i in range(1, len(parts), 3):
            out.append(f'<a href="{html.escape(parts[i + 1])}">{html.escape(parts[i])}</a>{html.escape(typo(parts[i + 2]))}')
        return "".join(out)

    sections = "".join(f"<section><h2>{html.escape(title)}</h2><p>{paragraph(text)}</p></section>"
                       for title, text in t["sections"])
    values = {k: html.escape(typo(v)) if k in ("title", "heading", "updated", "description") else v
              for k, v in t.items() if isinstance(v, str)} | {"sections": sections}
    home = FR if t["lang"] == "fr" else EN
    values["bar"] = bar(home, [(f"../#{anchor}", label) for anchor, label in home["nav"]], "../", t["other_href"], root=t["root"])
    return Template((SITE / "src" / "legal.html").read_text(encoding="utf-8")).substitute(values)


# --------------------------------------------------------------------------- barre et lecteur du dossier

def bar(t: dict, stops: list[tuple[str, str]], home: str, other_href: str, root: str | None = None, current: str = "") -> str:
    """Barre du haut, la même sur toutes les pages : un arrêt par section ou par document, reliés comme le trajet d'une question.

    Sur téléphone, la liste est un « popover » natif ouvert par le bouton : Échap, clic dehors et clavier sans script.
    """
    e, root = html.escape, t["root"] if root is None else root
    items = "".join(f'<li><a href="{e(href)}"{' aria-current="page"' if href == current else ""}>{e(label)}</a></li>' for href, label in stops)
    here = next((label for href, label in stops if href == current), t["nav_open"])
    return (f'<header class="bar"><a class="wordmark" href="{home}"><img src="{root}assets/img/logo-horizontal-dark.svg" alt="NutriPredict" '
            f'width="206" height="30"></a><button type="button" class="toc" popovertarget="sommaire" data-label="{e(t["nav_open"])}">{e(here)}</button>'
            f'<nav id="sommaire" popover aria-label="{e(t["reader_label"] if current else t["nav_label"])}"><ol>{items}</ol>'
            f'<a class="lang" href="{other_href}" hreflang="{t["other_lang"]}" lang="{t["other_lang"]}">{t["other_name"]}</a></nav></header>')


def documents(t: dict) -> list[tuple]:
    """Les documents du dossier : adresse, nom, titre, compétences, longueur et chapitres (page de chacun, écrite par presentation/)."""
    out = []
    for name, title, skills in t["reports"]:
        slug = name.lower() if name.startswith("E") else "diaporama"
        outline = OUTLINE[name if name.startswith("E") else "diaporama"]
        length = t["slides" if slug == "diaporama" else "pages"].format(n=outline["pages"])
        out.append((slug, name, title, skills, length, outline["chapitres"]))
    return out


def render_reader(t: dict, slug: str) -> str:
    """Un document du dossier dans le lecteur PDF du navigateur, avec son sommaire à côté.

    Chaque lien change la requête (?p=…) en plus de l'ancre : Chrome garde sinon la page déjà affichée dans le cadre.
    """
    e, docs = html.escape, documents(t)
    typo = fr_typo if t["lang"] == "fr" else (lambda s: s)
    _, name, title, skills, length, chapters = next(d for d in docs if d[0] == slug)
    root = t["root"] + "../../"
    pdf = f"{root}assets/pdf/{PDFS[slug].name}"
    items = "".join(f'<li><a href="{pdf}?p={page}#page={page}&amp;navpanes=0&amp;view=FitH"><span>{e(fr_typo(re.sub(r" ?\([\w./-]+\)$", "", text)))}</span> '
                    f'<small>{page}</small></a></li>' for text, page in chapters)
    other = ("../../en/" if t["lang"] == "fr" else "../../../") + f"dossier/{slug}/"
    values = {
        "lang": t["lang"], "root": root, "slug": slug, "canonical": f'{t["canonical"]}dossier/{slug}/', "skip": e(t["skip"]),
        "title": e(t["reader_title"].format(name=name)), "description": e(typo(f"{title} ({skills}), {length}.")),
        "bar": bar(t, [(f"../{d[0]}/", d[1]) for d in docs], "../../", other, root=root, current=f"../{slug}/"),
        "name": e(name), "heading": e(typo(title)), "facts": e(f"{skills}, {length}"), "chapters": items, "pdf": pdf,
        "go": e(t["reader_go"]), "open": e(t["reader_open"]), "back": e(t["reader_back"]),
        "legal_href": f'../../{t["legal_href"]}', "legal_link": e(t["legal_link"])}
    return Template((SITE / "src" / "reader.html").read_text(encoding="utf-8")).substitute(values)


# --------------------------------------------------------------------------- assemblage

def render(t: dict, data: dict) -> str:
    e = html.escape
    typo = fr_typo if t["lang"] == "fr" else (lambda s: s)
    plain = {k: e(typo(v)) for k, v in t.items() if isinstance(v, str)}
    maes = {k: v["mae"] for k, v in data["series"].items()}
    steps = "".join(f'<div><h3>{e(a)}</h3><p>{e(typo(b))}</p></div>' for a, b in t["steps"])
    # Chaque onglet porte son écart moyen : les trois méthodes se comparent sans cliquer.
    tabs = "".join(f'<button type="button" role="tab" id="tab-{k}" data-tab="{k}" aria-controls="nuage" '
                   f'aria-selected="{str(k == "modele").lower()}" tabindex="{0 if k == "modele" else -1}">'
                   f'<span>{e(t["tab_" + k])}</span> <strong>{number(maes[k], t["lang"], 2)}</strong></button>'
                   for k in ("modele", "rfm", "deurenberg"))
    rows = "".join(f'<tr{' class="used"' if r["modele"] == "gemma4:26b" else ""}><th scope="row">{e(name)}</th><td>{e(typo(r["exactes"].replace("/", t["models_of"])))}</td>'
                   f'<td>{number(r["latence_mediane_s"], t["lang"], 1)} s</td></tr>' for name, r in MODELS)
    models = (f'<table aria-labelledby="models-title"><thead><tr>{"".join(f'<th scope="col">{e(h)}</th>' for h in t["models_head"])}'
              f'</tr></thead><tbody>{rows}</tbody></table>')
    # Registre : une ligne par mesure, sa règle sous le résultat.
    end = science.forecast_weight(72, -500, 365)[-1]
    lines = []
    for what, on, result, url, kind in t["table"]:
        result = e(typo(result.format(hall=number(end["hall"], t["lang"], 1), rule=number(end["regle_7700"], t["lang"], 1))))
        result = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", result)
        lines.append(f'<tr data-reveal><th scope="row">{e(what)}<span>{e(typo(on))}</span></th>'
                     f'<td><p class="result">{result} <a class="source" href="{e(url)}">{e(t["source"])}</a></p>'
                     f'{ruler(kind, t, maes) if kind else ""}</td></tr>')
    table = (f'<table aria-labelledby="proof-title"><thead class="sr"><tr>{"".join(f'<th scope="col">{e(h)}</th>' for h in t["table_head"])}'
             f'</tr></thead><tbody>{"".join(lines)}</tbody></table>')
    stack = plate() + "<ul>" + "".join(f'<li><h3>{e(layer)}</h3><p><strong>{e(tools)}</strong><br>{e(typo(fact))}</p></li>'
                                       for layer, tools, fact in t["stack"]) + "</ul>"
    reports = "".join(f'<li><a href="dossier/{slug}/"><strong>{e(name)}</strong><span>{e(typo(title))}</span>'
                      f'<small>{e(skills)}, {e(length)}</small></a></li>' for slug, name, title, skills, length, _ in documents(t))
    file_links = "".join(f'<li><a href="{e(url)}">{e(label)}</a></li>' for label, url in t["file_links"])
    cols = "".join(f'<div><h2>{e(title)}</h2><ul>' + "".join(f'<li><a href="{e(u)}">{e(label)}</a></li>' for label, u in links)
                   + "</ul></div>" for title, links in t["footer"])
    values = plain | {
        "bar": bar(t, [(f"#{anchor}", label) for anchor, label in t["nav"]], "#top", t["other_href"]), "hall": hall(t), "route": route(t), "stack": stack, "diagram": diagram(t["diagram_label"]), "steps": steps,
        "scatter": scatter(data, t), "tabs": tabs, "models": models, "table": table, "reports": reports, "file_links": file_links,
        "footer_cols": cols,
        "install_code": "".join(f'<div><h3 id="os-{i}">{e(system)}</h3><pre><code>{e(code)}</code></pre></div>'
                                for i, (system, code) in enumerate(t["install_code"])),
        "demo_steps": "".join(f"<li>{e(typo(s))}</li>" for s in t["demo_steps"]),
        # chiffre affiché sans script : même calcul que l'application (femme, 34 ans, 168 cm, 72 kg, peu active)
        "calc_default": number(science.mifflin_st_jeor("F", 72, 168, 34) * science.ACTIVITY_LEVELS["peu_actif"], t["lang"]),
    }
    return Template((SITE / "src" / "template.html").read_text(encoding="utf-8")).substitute(values)


def main() -> None:
    if DIST.exists():
        shutil.rmtree(DIST)
    (DIST / "en").mkdir(parents=True)
    shutil.copytree(SITE / "assets", DIST / "assets", ignore=shutil.ignore_patterns("data"))
    for name in ("style.css", "opening.js", "main.js"):
        shutil.copy(SITE / "src" / name, DIST / "assets" / name)
    brand = ROOT / "docs" / "brand"
    for name in ("logo-horizontal.svg", "logo-horizontal-dark.svg", "icon-180.png"):
        shutil.copy(brand / name, DIST / "assets" / "img" / name)
    shutil.copy(brand / "favicon.svg", DIST / "favicon.svg")
    shutil.copy(SITE / "src" / "og.png", DIST / "assets" / "img" / "og.png")
    (DIST / "CNAME").write_text("nutri-predict.rateur.fr\n", encoding="utf-8")
    data = json.loads((SITE / "assets" / "data" / "scatter.json").read_text(encoding="utf-8"))
    (DIST / "index.html").write_text(render(FR, data), encoding="utf-8")
    (DIST / "en" / "index.html").write_text(render(EN, data), encoding="utf-8")
    (DIST / "assets" / "pdf").mkdir()
    for slug, pdf in PDFS.items():
        shutil.copy(pdf, DIST / "assets" / "pdf" / pdf.name)
        for t, home in ((FR, DIST), (EN, DIST / "en")):
            (home / "dossier" / slug).mkdir(parents=True)
            (home / "dossier" / slug / "index.html").write_text(render_reader(t, slug), encoding="utf-8")
    for t, folder in ((LEGAL_FR, DIST / "mentions-legales"), (LEGAL_EN, DIST / "en" / "legal-notice")):
        folder.mkdir(parents=True)
        (folder / "index.html").write_text(render_legal(t), encoding="utf-8")
    print(f"site construit dans {DIST.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
