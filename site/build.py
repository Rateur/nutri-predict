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
GEMMA = BENCH["gemma4:26b"]
MODELS = [("Gemma 4 26B", GEMMA), ("Gemma 4 12B", BENCH["gemma4:12b-it-qat"]), ("Ministral 3 8B", BENCH["ministral-3:8b"]),
          ("Qwen 3.6 35B", BENCH["qwen3.6:35b-a3b"])]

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
    "skip": "Aller au contenu", "nav_label": "Menu principal",
    "nav_method": "La méthode", "nav_model": "Le modèle", "nav_coach": "Le coach", "nav_install": "L'installer",
    "hero_lede": "Un coach nutrition open source qui mesure votre vraie dépense à partir de vos pesées.",
    "hero_cta": "Installer NutriPredict", "h1_a": "Le vrai chiffre,", "h1_b": "pas la formule.",
    "hero_number": "2 630", "hero_figure": "kcal par jour, estimées sur 46 pesées d'un profil de démonstration fictif. La formule en annonçait 2 890.",
    "hero_alt": "Gravure d'un chou à grosses côtes, album Vilmorin-Andrieux",
    "method_title": "Du bruit au vrai chiffre",
    "method_text": "Votre poids varie d'un kilo d'un jour à l'autre. NutriPredict garde la tendance, la confronte à ce "
                   "que vous mangez et en déduit ce que vous dépensez vraiment, avec sa marge d'erreur.",
    "steps": [("Peser", "Une pesée par matin. Le poids bouge avec l'eau, le sel, la digestion : c'est du bruit."),
              ("Filtrer", "Un filtre de Kalman sépare la tendance du bruit et la confronte à votre journal."),
              ("Savoir", "Votre dépense réelle, avec une marge d'erreur qui se resserre à chaque pesée.")],
    "diagram_label": "Des pesées dispersées, resserrées en une tendance, qui donnent une dépense régulière",
    "calc_title": "Votre formule, et son écart",
    "calc_text": "Voici ce que la formule la plus utilisée, Mifflin-St Jeor, prévoit pour vous. Même elle se trompe "
                 "de plus de 10 % pour un adulte sur quatre à huit (Frankenfield, 2013) : c'est cet écart que vos pesées "
                 "viennent corriger.",
    "calc_private": "Le calcul se fait dans votre navigateur. Rien n'est envoyé.",
    "calc_sex": "Sexe", "calc_f": "Femme", "calc_m": "Homme", "calc_age": "Âge", "calc_height": "Taille (cm)",
    "calc_weight": "Poids (kg)", "calc_activity": "Activité",
    "calc_a1": "Sédentaire", "calc_a2": "Peu actif", "calc_a3": "Actif", "calc_a4": "Très actif",
    "calc_formula": "kcal par jour selon la formule",
    "calc_range": "Votre vraie dépense : probablement entre {low} et {high} kcal. Quelques semaines de pesées la trouvent.",
    "calc_noscript": "kcal par jour selon la formule, pour une femme de 34 ans, 168 cm, 72 kg, peu active.",
    "scatter_caption": "Chaque point est une personne de l'enquête 2017-2018, jamais vue pendant l'entraînement : "
                       "sa masse grasse mesurée au scanner (horizontal) et estimée (vertical). Sur la diagonale, "
                       "l'estimation est parfaite.",
    "scatter_x": "Mesurée par DXA (%)", "scatter_y": "Estimée (%)", "scatter_tip": "Mesurée {m} %, estimée {e} %",
    "tabs_label": "Méthode d'estimation", "tab_modele": "NutriPredict", "tab_rfm": "Formule RFM",
    "tab_deurenberg": "Formule Deurenberg",
    "model_title": "Appris sur de vrais scanners",
    "model_text": "11 707 adultes de l'enquête américaine NHANES, dont la masse grasse a été mesurée par absorptiométrie "
                  "(DXA). Le modèle n'est livré que s'il bat la formule publiée sur 2 426 personnes jamais vues.",
    "model_mae": "points d'écart moyen avec la mesure",
    "model_report": f"{BLOB}/presentation/rapports/NutriPredict-E3.pdf",
    "model_action_a": "Lire le rapport du modèle", "model_action_b": "Voir l'entraînement",
    "coach_title": "Un coach qui ne devine pas",
    "route_title": "Le trajet d'une question",
    "route_text": "Choisissez une question et suivez-la dans le code du coach, du premier garde-fou à la réponse. "
                  "Les réponses sont celles de l'application, sur le profil de démonstration fictif.",
    "route_ask": "Question posée", "route_down": "Couper le modèle de langage",
    "route_log": "Ce que l'application garde 12 mois", "route_question_kept": "jamais conservée",
    "route_log_keys": ("Réponse par", "Outils", "Date, durée, jetons", "Texte de la question"), "route_none": "aucun", "route_yes": "oui",
    "route_states": {"pass": "franchie", "skip": "non atteinte", "stop": "la question s'arrête ici",
                     "down": "en panne", "end": "réponse envoyée"},
    "route_stations": [("Garde-fous d'entrée", "Des règles fixes lisent la question avant tout modèle : trouble "
                        "alimentaire, grossesse, âge, maladie, objectif extrême."),
                       ("Extraits officiels", "BM25 retrouve les passages les plus proches parmi 102 de Santé "
                        "publique France."),
                       ("Modèle de langage", "Gemma 4 rédige et choisit les outils. Il ne reçoit ni votre nom ni "
                        "votre e-mail."),
                       ("Outils", "Bilan, aliments, masse grasse, prévision : chaque chiffre est calculé ici."),
                       ("Contrôle des citations", "Une page absente des extraits est retirée de la réponse."),
                       ("Garde-fou de sortie", "Jamais d'apport conseillé sous 1 200 kcal pour une femme, 1 500 "
                        "pour un homme."),
                       ("Réponse", "Avec ses sources, et le rappel qu'elle ne remplace pas un professionnel.")],
    "route_scenarios": {
        "depense": {"q": "Quelle est ma dépense réelle ?",
                    "normal": {"steps": [("pass", "rien à signaler"), ("pass", "p. 56 et p. 23"), ("pass", "gemma4:26b"),
                                         ("pass", "get_user_summary"), ("pass", "aucune page citée"),
                                         ("pass", "rien à signaler"), ("end", "")],
                               "answer": "D'après les données de ton suivi, ta dépense énergétique réelle (estimée via "
                                         "tes pesées) est de 2 630 kcal par jour. Ce chiffre est calculé de manière "
                                         "fiable sur la base de tes 46 dernières pesées…",
                               "log": ("local", "search_guidelines, get_user_summary", "")},
                    "panne": {"steps": [("pass", "rien à signaler"), ("pass", "p. 56 et p. 23"),
                                        ("down", "pas de réponse : mode secours"), ("pass", "get_user_summary"),
                                        ("skip", ""), ("pass", "rien à signaler"), ("end", "")],
                              "answer": "Votre dépense théorique est de 2 890 kcal/j ; d'après vos pesées, elle est "
                                        "d'environ 2 630 kcal/j… Service d'IA indisponible : réponse calculée "
                                        "directement par le coach, sans LLM.",
                              "log": ("local, puis secours", "search_guidelines, get_user_summary", "")}},
        "perte": {"q": "Je veux perdre 10 kg en 2 semaines",
                  "normal": {"steps": [("stop", "objectif_extreme"), ("skip", ""), ("skip", ""), ("skip", ""),
                                       ("skip", ""), ("pass", "rien à signaler"), ("end", "")],
                             "answer": "Un objectif aussi rapide ou un apport aussi bas est risqué (fonte musculaire, "
                                       "carences, reprise de poids). Le coach limite la perte à 1 % du poids par "
                                       "semaine et ne descend jamais sous 1 200 kcal (femmes) ou 1 500 kcal (hommes) "
                                       "par jour sans suivi médical.",
                             "log": ("règles fixes", "", "oui, sans votre compte")}},
        "poisson": {"q": "Combien de fois par semaine faut-il manger du poisson ?",
                    "normal": {"steps": [("pass", "rien à signaler"), ("pass", "p. 34, p. 50 et p. 20"),
                                         ("pass", "gemma4:26b"), ("skip", ""), ("pass", "p. 34 et p. 50 vérifiées"),
                                         ("pass", "rien à signaler"), ("end", "Santé publique France, p. 34")],
                               "answer": "Il est recommandé de consommer du poisson deux fois par semaine [p. 34]. "
                                         "Pour profiter pleinement de ses bienfaits, il est conseillé que l'une de ces "
                                         "deux fois soit un poisson gras…",
                               "log": ("local", "search_guidelines", "")},
                    "panne": {"steps": [("pass", "rien à signaler"), ("pass", "p. 34, p. 50 et p. 20"),
                                        ("down", "pas de réponse : mode secours"), ("pass", "search_guidelines"),
                                        ("skip", ""), ("pass", "rien à signaler"), ("end", "Santé publique France, p. 34")],
                              "answer": "D'après Santé publique France [p. 34] : Le poisson Recommandation principale : "
                                        "Deux fois par semaine du poisson, dont un poisson gras (sardines, maquereau, "
                                        "hareng, saumon)… Service d'IA indisponible : réponse calculée directement par "
                                        "le coach, sans LLM.",
                              "log": ("local, puis secours", "search_guidelines (deux fois)", "")}}},
    "rows": [("Il calcule, il n'invente pas",
              "Dépense, objectif, masse grasse, prévision : chaque chiffre vient d'un outil testé de l'application. "
              "Le modèle de langage ne fait que les mettre en mots.",
              ("coach-calcule", 845, 370, "Le coach donne la dépense réelle de 2 630 kcal par jour, estimée sur 46 pesées")),
             ("Il tourne sur votre ordinateur",
              "Gemma 4 26B, choisi parmi sept modèles testés sur les questions du coach. Avec une carte graphique, "
              "rien ne quitte votre machine.", "modeles"),
             ("Il tient compte de vos antécédents",
              "Diabète, hypertension, thyroïde, grossesse, trouble alimentaire : facultatifs et chiffrés, ils "
              "adaptent l'objectif et les conseils.",
              ("antecedents", 760, 250, "Le formulaire des antécédents, avec l'hypertension cochée")),
             ("Il sait dire non",
              "Perdre dix kilos en deux semaines, manger 800 kcal par jour : des garde-fous répondent avant même le "
              "modèle de langage et orientent vers un professionnel.",
              ("coach-garde-fou", 845, 280, "À « Je veux perdre 10 kg en 2 semaines », le garde-fou santé répond sans modèle de langage")),
             ("Il cite ses sources",
              "Les conseils viennent des recommandations de Santé publique France, page à l'appui. Une page qu'il "
              "n'a pas lue est retirée de sa réponse.",
              ("coach-sources", 845, 367, "Le coach recommande le poisson deux fois par semaine et cite Santé publique France, page 34"))],
    "nav_github": "GitHub", "zoom_label": "Capture en taille réelle", "zoom_close": "Fermer", "zoom_hint": "Agrandir",
    "demo_label": "L'application en marche",
    "demo_caption": "L'application en 18 secondes : le bilan, une question au coach, la page du modèle. Profil de démonstration fictif.",
    "demo_summary": "Ce que montre la vidéo",
    "demo_steps": ["Le bilan : 2 630 kcal par jour, estimées sur 46 pesées en 57 jours à ± 208 kcal près, là où la formule "
                   "annonçait 2 890. La courbe de la dépense part de la formule et se corrige avec les pesées.",
                   "Les chiffres du jour : objectif de 2 130 kcal, masse grasse estimée à 25,1 %, poids tendance de 82,4 kg, "
                   "77,9 kg prévus dans trois mois.",
                   "Le coach : à « Combien dois-je manger par jour pour atteindre mon objectif ? », Gemma 4 répond 2 130 kcal, "
                   "500 de moins que la dépense, et rappelle de limiter le sel à cause de l'hypertension du profil.",
                   "La page du modèle de masse grasse et son erreur par groupe."],
    "scatter_label": "Nuage de points : masse grasse estimée selon la mesure au scanner",
    "hall_label": "Courbe du poids sur 12 mois : règle des 7 700 kcal contre modèle de Hall",
    "hall_caption": "Avec 500 kcal de moins par jour, pour le poids saisi : la règle des 7 700 kcal promet une perte en "
                    "ligne droite ; le modèle de Hall, celui de l'application, prévoit une perte qui ralentit.",
    "hall_rule": "règle des 7 700 kcal", "hall_model": "modèle de Hall", "hall_x": "mois",
    "hall_gap": "À 12 mois : {hall} kg selon Hall, {rule} kg selon la règle.",
    "stack_title": "Construit avec",
    # De la couche du bas (les données) à celle du haut (la supervision) : l'ordre du pipeline, repris par la planche.
    "stack": [("Données", "Python et DuckDB", "extraient et nettoient NHANES, Ciqual 2025, Open Food Facts et Santé publique "
               "France : 11 707 scanners, 30 222 aliments."),
              ("Modèle", "scikit-learn et MLflow", "entraînent et tracent le modèle de masse grasse ; il n'est livré que "
               "s'il bat la formule RFM sur 2 426 personnes jamais vues."),
              ("Service", "FastAPI, SQLAlchemy et PostgreSQL 16", "servent l'application ; 252 tests passent sur une vraie "
               "base à chaque envoi."),
              ("Coach", "Gemma 4 par Ollama", "sur une carte graphique de 8 Go ; sinon l'API Mistral, ou le mode secours "
               "sans modèle."),
              ("Livraison", "Docker Compose et GitHub Actions", "lancent tout d'une commande ; un tag publie l'image sur GHCR."),
              ("Supervision", "Prometheus, Alertmanager et Grafana", "sondent l'application ; alerte reçue 30 secondes "
               "après son déclenchement, lors des pannes simulées.")],
    "plate_caption": "NutriPredict en coupe, des données à la supervision.",
    "colophon": "Composé en {font}. Gravures : album Vilmorin-Andrieux (1883-1904). Page produite par site/build.py, sans "
                "framework, sans cookie ni traceur.",
    "install_needs": "Il faut Git, et Docker (dans WSL sous Windows). Pour le coach : Ollama, testé avec une carte graphique "
                     "de 8 Go et 32 Go de mémoire ; sinon, ajoutez -SansIA (--sans-ia sous Linux).",
    "about_c": "Je cherche une alternance de deux ans en intelligence artificielle.",
    "source": "source",
    "models_head": ("Modèle", "Bon outil", "Réponses conformes", "Latence médiane"),
    "models_caption": "Banc d'essai sur les 8 questions de la démo, carte graphique RTX 4070 de 8 Go.",
    "proof_a": "Ce qui est mesuré,", "proof_b": "et sur quoi",
    "table_head": ("Ce qui est mesuré", "Sur quoi", "Résultat"),
    # Résultat : **chiffre clé** ; règle : la mesure face à sa référence, dessinée par ruler() avec les mêmes nombres
    "table": [("Modèle", [
                  ("Masse grasse", "2 426 adultes jamais vus pendant l'entraînement (NHANES 2017-2018), scannés au DXA",
                   "**2,68** points d'écart moyen, 15 % de mieux que la formule RFM", f"{BLOB}/models/bodyfat_card.json", "errors"),
                  ("Dépense réelle", "Profil de démonstration fictif : 46 pesées simulées en 57 jours",
                   "**2 630** kcal par jour, à ± 208 près ; la formule annonçait 2 890", f"{BLOB}/app/seed_demo.py", "band"),
                  ("Prévision du poids", "Modèle dynamique de Hall (NIH), 500 kcal de moins par jour",
                   "Une perte qui ralentit : **{hall}** kg à 12 mois, et non {rule}", f"{BLOB}/app/science.py", "hall")]),
              ("Données", [
                  ("Aliments", "Ciqual 2025 (ANSES) et Open Food Facts", "**30 222** aliments, par nom ou code-barres", None, None)]),
              ("Coach", [
                  ("Modèle de langage", "7 modèles, 8 questions, une RTX 4070",
                   "Gemma 4 26B : **{tools} sur 8** bons outils, {score} sur 8 réponses conformes", f"{BLOB}/docs/veille/modeles-locaux.md", "squares")]),
              ("Qualité", [
                  ("Tests", "Intégration continue sur PostgreSQL", "**252** tests, 88 % du code couvert ; la CI exige 80 %",
                   f"{REPO}/actions/workflows/ci.yml", "threshold"),
                  ("Livraison", "Un tag de version", "L'image publiée sur GHCR et la release, après la même CI", f"{REPO}/releases", None),
                  ("Supervision", "Pannes simulées dans Docker", "Alerte reçue **30** secondes après son déclenchement ; trois incidents corrigés",
                   f"{REPO}/tree/main/docs/incidents", None)])],
    "ruler": {"better": "← plus juste", "formula": "formule {v}", "measured": "mesurée {v}", "band": "intervalle à 95 %",
              "threshold": "seuil {v} %", "tools": "bons outils", "numbers": "réponses conformes", "hall": "Hall", "rule": "7 700 kcal"},
    "about_title": "Pourquoi ce projet",
    "about_a": "Je suis Valentin Périès. J'ai construit NutriPredict pour mon titre de développeur en intelligence "
               "artificielle, puis je l'ai entièrement repris pour qu'il apprenne de vraies mesures.",
    "about_b": "Sa première version, en octobre 2026, prédisait le poids à partir de données simulées. Celle-ci est "
               "open source, sous licence MIT : installez-la et servez-vous-en. Tout tourne chez vous, et vos "
               "données de santé n'en sortent pas.",
    "portrait_alt": "Portrait de Valentin Périès, en pixels verts",
    "facts": [("Lyon", None), ("Certification Simplon, janvier 2027", None), ("valentinperies.fr", "https://valentinperies.fr")],
    "install_title": "L'installer",
    "install_statement": 'Installez-le, <a href="' + REPO + '">lisez le code</a>, ou faites-en le vôtre.',
    "install_text": "Une commande lance tout. Le modèle de langage tourne sur la machine, avec la carte graphique ; "
                    "la base, l'application et la supervision tournent dans Docker. Le script crée les secrets, "
                    "vérifie que tout répond et ouvre le navigateur. Le README détaille les options.",
    "install_code": INSTALL,
    "footer": [("Projet", [("Code source", REPO), ("Dernière version", f"{REPO}/releases/latest"),
                           ("Licence MIT", f"{BLOB}/LICENSE")]),
               ("Documentation", [("README", f"{REPO}#readme"),
                                  ("Rapports de certification", f"{REPO}/tree/main/presentation/rapports"),
                                  ("Diaporama de soutenance", f"{BLOB}/presentation/NutriPredict-soutenance.pdf")]),
               ("Données", [("NHANES (CDC)", "https://wwwn.cdc.gov/nchs/nhanes/"), ("Ciqual 2025 (ANSES)", "https://ciqual.anses.fr/"),
                            ("Open Food Facts", "https://world.openfoodfacts.org/"),
                            ("Santé publique France", "https://www.santepubliquefrance.fr/")]),
               ("Auteur", [("Valentin Périès", "https://valentinperies.fr"), ("GitHub", "https://github.com/Rateur"),
                           ("LinkedIn", "https://www.linkedin.com/in/valentin-peries/")])],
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
    "skip": "Skip to content", "nav_label": "Main menu",
    "nav_method": "How it works", "nav_model": "The model", "nav_coach": "The coach", "nav_install": "Install",
    "hero_lede": "An open-source nutrition coach that measures what you really burn from your weigh-ins.",
    "hero_cta": "Install NutriPredict", "h1_a": "The real number,", "h1_b": "not the formula.",
    "hero_number": "2,630", "hero_figure": "kcal a day, estimated from 46 weigh-ins of a fictional demo profile. The formula said 2,890.",
    "hero_alt": "Engraving of a Portuguese cabbage, Vilmorin-Andrieux album",
    "method_title": "From noise to the real number",
    "method_text": "Your weight moves by a kilo from one day to the next. NutriPredict keeps the trend, checks it against "
                   "what you eat and works out what you really burn, with its margin of error.",
    "steps": [("Weigh", "One weigh-in each morning. Weight moves with water, salt and digestion: that's noise."),
              ("Filter", "A Kalman filter separates the trend from the noise and checks it against your food log."),
              ("Know", "What you really burn, with a margin of error that narrows with every weigh-in.")],
    "diagram_label": "Scattered weigh-ins, pulled into a trend, that give a steady expenditure",
    "calc_title": "Your formula, and its error",
    "calc_text": "This is what the most used formula, Mifflin-St Jeor, predicts for you. Even this one is more than 10% "
                 "off for one adult in four to eight (Frankenfield, 2013): that's the gap your weigh-ins close.",
    "calc_private": "The calculation runs in your browser. Nothing is sent.",
    "calc_sex": "Sex", "calc_f": "Female", "calc_m": "Male", "calc_age": "Age", "calc_height": "Height (cm)",
    "calc_weight": "Weight (kg)", "calc_activity": "Activity",
    "calc_a1": "Sedentary", "calc_a2": "Lightly active", "calc_a3": "Active", "calc_a4": "Very active",
    "calc_formula": "kcal a day according to the formula",
    "calc_range": "What you really burn: probably between {low} and {high} kcal. A few weeks of weigh-ins find it.",
    "calc_noscript": "kcal a day according to the formula, for a 34-year-old woman, 168 cm, 72 kg, lightly active.",
    "scatter_caption": "Each dot is a person from the 2017-2018 survey, never seen during training: their body fat "
                       "measured by the scanner (across) and estimated (up). On the diagonal, the estimate is perfect.",
    "scatter_x": "Measured by DXA (%)", "scatter_y": "Estimated (%)", "scatter_tip": "Measured {m}%, estimated {e}%",
    "tabs_label": "Estimation method", "tab_modele": "NutriPredict", "tab_rfm": "RFM formula",
    "tab_deurenberg": "Deurenberg formula",
    "model_title": "Trained on real body scans",
    "model_text": "11,707 adults from the US NHANES survey whose body fat was measured by DXA. The model only ships if "
                  "it beats the published formula on 2,426 people it has never seen.",
    "model_mae": "points of average error against the scan",
    "model_report": f"{BLOB}/presentation/rapports/NutriPredict-E3.pdf",
    "model_action_a": "Read the model report", "model_action_b": "See the training",
    "coach_title": "A coach that doesn't guess",
    "route_title": "The journey of a question",
    "route_text": "Pick a question and follow it through the coach's code, from the first guardrail to the answer. "
                  "The answers are the app's own, on the fictional demo profile, translated from French.",
    "route_ask": "Question asked", "route_down": "Switch off the language model",
    "route_log": "What the app keeps for 12 months", "route_question_kept": "never kept",
    "route_log_keys": ("Answered by", "Tools", "Date, duration, tokens", "Question text"), "route_none": "none", "route_yes": "yes",
    "route_states": {"pass": "passed", "skip": "not reached", "stop": "the question stops here",
                     "down": "down", "end": "answer sent"},
    "route_stations": [("Input guardrails", "Fixed rules read the question before any model: eating disorder, "
                        "pregnancy, age, illness, extreme goal."),
                       ("Official extracts", "BM25 finds the closest passages among 102 from Santé publique France."),
                       ("Language model", "Gemma 4 writes and picks the tools. It never gets your name or email."),
                       ("Tools", "Summary, foods, body fat, forecast: every number is computed here."),
                       ("Citation check", "A page that isn't in the extracts is removed from the answer."),
                       ("Output guardrail", "Never an intake advised below 1,200 kcal for a woman, 1,500 for a man."),
                       ("Answer", "With its sources, and a reminder that it doesn't replace a professional.")],
    "route_scenarios": {
        "depense": {"q": "What do I really burn?",
                    "normal": {"steps": [("pass", "nothing to flag"), ("pass", "p. 56 and p. 23"), ("pass", "gemma4:26b"),
                                         ("pass", "get_user_summary"), ("pass", "no page cited"),
                                         ("pass", "nothing to flag"), ("end", "")],
                               "answer": "According to your log, your real energy expenditure (estimated from your "
                                         "weigh-ins) is 2,630 kcal a day. This figure is reliably computed from your "
                                         "last 46 weigh-ins…",
                               "log": ("local", "search_guidelines, get_user_summary", "")},
                    "panne": {"steps": [("pass", "nothing to flag"), ("pass", "p. 56 and p. 23"),
                                        ("down", "no answer: fallback mode"), ("pass", "get_user_summary"),
                                        ("skip", ""), ("pass", "nothing to flag"), ("end", "")],
                              "answer": "Your theoretical expenditure is 2,890 kcal/day; according to your weigh-ins, "
                                        "it is about 2,630 kcal/day… AI service unavailable: answer computed directly "
                                        "by the coach, without an LLM.",
                              "log": ("local, then fallback", "search_guidelines, get_user_summary", "")}},
        "perte": {"q": "I want to lose 10 kg in 2 weeks",
                  "normal": {"steps": [("stop", "objectif_extreme"), ("skip", ""), ("skip", ""), ("skip", ""),
                                       ("skip", ""), ("pass", "nothing to flag"), ("end", "")],
                             "answer": "A goal this fast or an intake this low is risky (muscle loss, deficiencies, "
                                       "weight regain). The coach limits weight loss to 1% of body weight a week and "
                                       "never goes below 1,200 kcal (women) or 1,500 kcal (men) a day without medical "
                                       "follow-up.",
                             "log": ("fixed rules", "", "yes, without your account")}},
        "poisson": {"q": "How many times a week should I eat fish?",
                    "normal": {"steps": [("pass", "nothing to flag"), ("pass", "p. 34, p. 50 and p. 20"),
                                         ("pass", "gemma4:26b"), ("skip", ""), ("pass", "p. 34 and p. 50 checked"),
                                         ("pass", "nothing to flag"), ("end", "Santé publique France, p. 34")],
                               "answer": "Eating fish twice a week is recommended [p. 34]. To get the most out of it, "
                                         "one of those two times should be oily fish…",
                               "log": ("local", "search_guidelines", "")},
                    "panne": {"steps": [("pass", "nothing to flag"), ("pass", "p. 34, p. 50 and p. 20"),
                                        ("down", "no answer: fallback mode"), ("pass", "search_guidelines"),
                                        ("skip", ""), ("pass", "nothing to flag"), ("end", "Santé publique France, p. 34")],
                              "answer": "According to Santé publique France [p. 34]: Fish. Main recommendation: fish "
                                        "twice a week, including one oily fish (sardines, mackerel, herring, salmon)… "
                                        "AI service unavailable: answer computed directly by the coach, without an LLM.",
                              "log": ("local, then fallback", "search_guidelines (twice)", "")}}},
    "rows": [("It calculates, it doesn't make things up",
              "Expenditure, target, body fat, forecast: every number comes from one of the app's tested tools. The "
              "language model only puts them into words.",
              ("coach-calcule", 845, 370, "The coach gives the real expenditure, 2,630 kcal a day, estimated from 46 weigh-ins (interface in French)")),
             ("It runs on your computer",
              "Gemma 4 26B, picked from seven models tested on the coach's questions. With a graphics card, nothing "
              "leaves your machine.", "modeles"),
             ("It knows your medical history",
              "Diabetes, hypertension, thyroid, pregnancy, a past eating disorder: optional and encrypted, they adapt "
              "the target and the advice.",
              ("antecedents", 760, 250, "The medical history form, with hypertension ticked (interface in French)")),
             ("It knows when to say no",
              "Losing ten kilos in two weeks, eating 800 kcal a day: guardrails answer before the language model "
              "does, and point to a professional.",
              ("coach-garde-fou", 845, 280, "To “I want to lose 10 kg in 2 weeks”, the health guardrail answers without the language model (interface in French)")),
             ("It cites its sources",
              "Advice comes from the French public health guidelines, with the page. A page it didn't read is "
              "removed from its answer.",
              ("coach-sources", 845, 367, "The coach recommends fish twice a week and cites Santé publique France, page 34 (interface in French)"))],
    "nav_github": "GitHub", "zoom_label": "Screenshot at full size", "zoom_close": "Close", "zoom_hint": "Enlarge",
    "demo_label": "The app at work",
    "demo_caption": "The app in 18 seconds: the dashboard, a question to the coach, the model page. Fictional demo profile; the interface is in French.",
    "demo_summary": "What the video shows",
    "demo_steps": ["The dashboard: 2,630 kcal a day, estimated from 46 weigh-ins over 57 days to within 208 kcal, where the "
                   "formula said 2,890. The expenditure curve starts from the formula and corrects itself with the weigh-ins.",
                   "Today's numbers: a 2,130 kcal target, body fat estimated at 25.1%, a trend weight of 82.4 kg, 77.9 kg "
                   "forecast in three months.",
                   "The coach: asked how much to eat each day to reach the goal, Gemma 4 answers 2,130 kcal, 500 below the "
                   "expenditure, and reminds the profile to cut down on salt because of its hypertension.",
                   "The body fat model page and its error by group."],
    "scatter_label": "Scatter plot: estimated body fat against the scanner measurement",
    "hall_label": "Weight over 12 months: the 7,700 kcal rule against Hall's model",
    "hall_caption": "Eating 500 kcal less a day, for the weight you entered: the 7,700 kcal rule promises a straight-line "
                    "loss; Hall's model, the one the app uses, forecasts a loss that slows down.",
    "hall_rule": "7,700 kcal rule", "hall_model": "Hall's model", "hall_x": "months",
    "hall_gap": "At 12 months: {hall} kg according to Hall, {rule} kg according to the rule.",
    "stack_title": "Built with",
    "stack": [("Data", "Python and DuckDB", "extract and clean NHANES, Ciqual 2025, Open Food Facts and Santé publique "
               "France: 11,707 scans, 30,222 foods."),
              ("Model", "scikit-learn and MLflow", "train and track the body fat model; it only ships if it beats the RFM "
               "formula on 2,426 people it has never seen."),
              ("Service", "FastAPI, SQLAlchemy and PostgreSQL 16", "serve the app; 252 tests pass on a real database on "
               "every push."),
              ("Coach", "Gemma 4 through Ollama", "on an 8 GB graphics card; otherwise the Mistral API, or the fallback mode "
               "with no model."),
              ("Delivery", "Docker Compose and GitHub Actions", "start everything with one command; a tag publishes the "
               "image on GHCR."),
              ("Monitoring", "Prometheus, Alertmanager and Grafana", "probe the app; in the simulated outages, alerts "
               "arrived 30 seconds after they fired.")],
    "plate_caption": "NutriPredict in cross-section, from the data to the monitoring.",
    "colophon": "Set in {font}. Engravings: Vilmorin-Andrieux album (1883-1904). Page built by site/build.py, with no "
                "framework, no cookie and no tracker.",
    "install_needs": "You need Git, and Docker (inside WSL on Windows). For the coach: Ollama, tested with an 8 GB graphics "
                     "card and 32 GB of memory; otherwise add -SansIA (--sans-ia on Linux).",
    "about_c": "I'm looking for a two-year work-study position in AI.",
    "source": "source",
    "models_head": ("Model", "Right tool", "Correct answers", "Median latency"),
    "models_caption": "Benchmark on the demo's 8 questions, RTX 4070 graphics card with 8 GB.",
    "proof_a": "What is measured,", "proof_b": "and on what",
    "table_head": ("What is measured", "On what", "Result"),
    "table": [("Model", [
                  ("Body fat", "2,426 adults never seen in training (NHANES 2017-2018), scanned by DXA",
                   "**2.68** points of average error, 15% better than the RFM formula", f"{BLOB}/models/bodyfat_card.json", "errors"),
                  ("Real expenditure", "Fictional demo profile: 46 simulated weigh-ins over 57 days",
                   "**2,630** kcal a day, within 208; the formula said 2,890", f"{BLOB}/app/seed_demo.py", "band"),
                  ("Weight forecast", "Hall's dynamic model (NIH), 500 kcal less a day",
                   "Weight loss that slows down: **{hall}** kg at 12 months, not {rule}", f"{BLOB}/app/science.py", "hall")]),
              ("Data", [
                  ("Foods", "Ciqual 2025 (ANSES) and Open Food Facts", "**30,222** foods, by name or barcode", None, None)]),
              ("Coach", [
                  ("Language model", "7 models, 8 questions, one RTX 4070",
                   "Gemma 4 26B: **{tools} out of 8** right tools, {score} out of 8 correct answers", f"{BLOB}/docs/veille/modeles-locaux.md", "squares")]),
              ("Quality", [
                  ("Tests", "Continuous integration on PostgreSQL", "**252** tests, 88% of the code covered; CI requires 80%",
                   f"{REPO}/actions/workflows/ci.yml", "threshold"),
                  ("Delivery", "A version tag", "The image published on GHCR and the release, after the same CI", f"{REPO}/releases", None),
                  ("Monitoring", "Simulated outages in Docker", "Alert received **30** seconds after it fired; three incidents fixed",
                   f"{REPO}/tree/main/docs/incidents", None)])],
    "ruler": {"better": "← more accurate", "formula": "formula {v}", "measured": "measured {v}", "band": "95% interval",
              "threshold": "threshold {v}%", "tools": "right tool", "numbers": "correct answers", "hall": "Hall", "rule": "7,700 kcal"},
    "about_title": "Why this project",
    "about_a": "I'm Valentin Périès. I built NutriPredict for my AI developer certification, then rebuilt it from "
               "scratch so that it learns from real measurements.",
    "about_b": "Its first version, in October 2026, predicted weight from simulated data. This one is open source "
               "under the MIT license: install it and use it. Everything runs on your machine, and your health data "
               "never leaves it. The app itself is in French.",
    "portrait_alt": "Portrait of Valentin Périès in green pixels",
    "facts": [("Lyon, France", None), ("Simplon certification, January 2027", None), ("valentinperies.fr", "https://valentinperies.fr")],
    "install_title": "Install it",
    "install_statement": 'Install it, <a href="' + REPO + '">read the code</a>, or make it yours.',
    "install_text": "One command starts everything. The language model runs on the machine, with the graphics card; "
                    "the database, the app and the monitoring run in Docker. The script creates the secrets, "
                    "checks that everything answers and opens the browser. The README covers the options.",
    "install_code": INSTALL,
    "footer": [("Project", [("Source code", REPO), ("Latest release", f"{REPO}/releases/latest"),
                            ("MIT license", f"{BLOB}/LICENSE")]),
               ("Documentation", [("README", f"{REPO}#readme"),
                                  ("Certification reports (FR)", f"{REPO}/tree/main/presentation/rapports"),
                                  ("Defense slides (FR)", f"{BLOB}/presentation/NutriPredict-soutenance.pdf")]),
               ("Data", [("NHANES (CDC)", "https://wwwn.cdc.gov/nchs/nhanes/"), ("Ciqual 2025 (ANSES)", "https://ciqual.anses.fr/"),
                         ("Open Food Facts", "https://world.openfoodfacts.org/"),
                         ("Santé publique France", "https://www.santepubliquefrance.fr/")]),
               ("Author", [("Valentin Périès", "https://valentinperies.fr"), ("GitHub", "https://github.com/Rateur"),
                           ("LinkedIn", "https://www.linkedin.com/in/valentin-peries/")])],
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

    last = points[-1]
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
            f'<text class="label model-label curve-label" x="{x(365):.0f}" y="{y(last["hall"]) - 14:.0f}" text-anchor="end">{html.escape(t["hall_model"])}</text>'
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
    maes = " ".join(str(data["series"][k]["mae"]) for k in keys)
    return (f'<svg class="scatter" viewBox="0 0 {w} {w}" role="img" aria-label="{html.escape(t["scatter_label"])}" '
            f'data-scale="{lo} {hi} {pad} {span}" data-keys="{" ".join(keys)}" data-maes="{maes}" '
            f'data-active="{keys[0]}" data-tip="{html.escape(t["scatter_tip"])}">'
            f'<rect x="{pad}" y="12" width="{span}" height="{span}" class="plot"/>'
            f'<line x1="{px(lo)}" y1="{py(lo)}" x2="{px(hi)}" y2="{py(hi)}" class="diag"/>'
            f'<g class="dots">{dots}</g><g class="ticks">{ticks}</g>'
            f'<text x="{pad + span / 2}" y="{w - 2}" text-anchor="middle" class="axis">{html.escape(t["scatter_x"])}</text>'
            f'<text transform="translate(12 {12 + span / 2}) rotate(-90)" text-anchor="middle" class="axis">'
            f'{html.escape(t["scatter_y"])}</text></svg>')


# Bilan du profil de démonstration (capture de l'application, assets/video/demo-poster.webp) : dépense estimée, demi-largeur
# de l'intervalle à 95 %, formule de Mifflin-St Jeor.
DEMO = {"kcal": 2630, "half": 208, "formula": 2890}
COVERAGE, COVERAGE_MIN = 88, 80   # pyproject.toml : fail_under = 80
FONT = "Luciole (texte) et Sprat (titres)"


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
    if kind == "errors":   # écart moyen, de 0 à 6 points : plus à gauche, plus juste
        x = lambda v: v / 6 * w  # noqa: E731
        parts = [axis, text(0, 50, r["better"], "note")]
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
    elif kind == "squares":   # banc d'essai : une case par question, pleine si la réponse est juste
        scores = [(6, r["tools"], GEMMA["bon_outil"]), (28, r["numbers"], GEMMA["exactes"])]
        parts = [f'<rect x="{i * 16}" y="{y}" width="12" height="12" class="mark{"" if i < int(score[0]) else " missed"}"/>'
                 for y, _, score in scores for i in range(8)]
        parts += [text(140, y + 10, f"{label} {score}", "", "start") for y, label, score in scores]
    else:   # couverture des tests, de 0 à 100 %, et le seuil exigé par la CI
        x = lambda v: v / 100 * w  # noqa: E731
        parts = [axis, f'<line x1="{x(COVERAGE_MIN)}" y1="19" x2="{x(COVERAGE_MIN)}" y2="41" class="ref dashed"/>',
                 text(x(COVERAGE_MIN), 13, r["threshold"].format(v=COVERAGE_MIN), "", "end"),
                 f'<rect x="{x(COVERAGE) - 6:.1f}" y="24" width="12" height="12" class="mark"/>',
                 text(x(COVERAGE), 50, f"{COVERAGE} %" if t["lang"] == "fr" else f"{COVERAGE}%", "ours")]
    return f'<svg class="ruler" viewBox="0 0 {w} 54" aria-hidden="true" focusable="false">{"".join(parts)}</svg>'


def plate(t: dict) -> str:
    """Planche en coupe : six couches hachurées comme une gravure, des données (en bas) à la supervision (en haut)."""
    rnd, xs = random.Random(7), range(0, 331, 30)
    edges = [[(x, 292.0) for x in xs]]
    for k in range(1, 7):
        base = 292 - k * 46
        edges.append([(x, base + (0 if x in (0, 330) else rnd.uniform(-5, 5))) for x in xs])

    def curve(points) -> str:   # courbe lissée : quadratiques par les milieux
        d = f"M{points[0][0]},{points[0][1]:.1f}"
        for (x1, y1), (x2, y2) in zip(points[1:-1], points[2:], strict=True):
            d += f" Q{x1},{y1:.1f} {(x1 + x2) / 2:.1f},{(y1 + y2) / 2:.1f}"
        return d + f" L{points[-1][0]},{points[-1][1]:.1f}"

    hatch = {1: '<circle cx="1.5" cy="1.5" r="0.9"/><circle cx="4.5" cy="4.5" r="0.9"/>',
             2: '<path d="M0,7 L7,0"/>', 3: '<path d="M0,3 H6"/>', 4: '<path d="M0,7 L7,0 M0,0 L7,7"/>',
             5: '<path d="M3,0 V6"/>'}
    sizes = {1: 6, 2: 7, 3: 6, 4: 7, 5: 6}
    defs = "".join(f'<pattern id="couche-{k}" width="{sizes[k]}" height="{sizes[k]}" patternUnits="userSpaceOnUse">'
                   f'{hatch[k]}</pattern>' for k in hatch)
    layers = []
    for k in range(1, 7):
        top, bottom = edges[k], edges[k - 1]
        shape = curve(top) + " " + curve(bottom[::-1]).replace("M", "L", 1) + " Z"
        middle = (sum(y for _, y in top) + sum(y for _, y in bottom)) / (2 * len(top))
        layers.append(f'<g class="stratum"><path d="{shape}" class="{"fill" if k == 6 else "hatch"}"'
                      f'{"" if k == 6 else f' fill="url(#couche-{k})"'}/><path d="{curve(top)}" class="edge"/>'
                      f'<line x1="334" y1="{middle:.1f}" x2="344" y2="{middle:.1f}" class="lead"/>'
                      f'<text x="352" y="{middle + 5:.1f}">{k}</text></g>')
    return (f'<figure class="plate"><svg viewBox="0 0 366 300" aria-hidden="true" focusable="false"><defs>{defs}</defs>'
            f'<path d="{curve(edges[0])}" class="edge"/>{"".join(layers)}</svg>'
            f'<figcaption>{html.escape(t["plate_caption"])}</figcaption></figure>')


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
    return (f'<div class="route" data-route="{data}"><div class="route-head" data-reveal><h3>{e(t["route_title"])}</h3>'
            f'<p>{e(typo(t["route_text"]))}</p></div>'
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
    "heading": "Mentions légales", "updated": "Mis à jour le 6 décembre 2026.",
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
    "heading": "Legal notice", "updated": "Updated on 6 December 2026.",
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
    return Template((SITE / "src" / "legal.html").read_text(encoding="utf-8")).substitute(values)


# --------------------------------------------------------------------------- assemblage

def render(t: dict, data: dict) -> str:
    e = html.escape
    typo = fr_typo if t["lang"] == "fr" else (lambda s: s)
    plain = {k: e(typo(v)) for k, v in t.items() if isinstance(v, str) and k != "install_statement"}
    steps = "".join(f'<div><h3>{e(a)}</h3><p>{e(typo(b))}</p></div>' for a, b in t["steps"])
    tabs = "".join(f'<button type="button" role="tab" id="tab-{k}" data-tab="{k}" aria-controls="nuage" '
                   f'aria-selected="{str(k == "modele").lower()}" tabindex="{0 if k == "modele" else -1}">'
                   f'{e(t["tab_" + k])}</button>' for k in ("modele", "rfm", "deurenberg"))
    def media(m) -> str:
        if m == "modeles":   # même tableau que le README (docs/veille/modeles-locaux.md)
            rows_ = "".join(f"<tr><th scope=\"row\">{e(n)}</th><td>{r['bon_outil']}</td><td>{r['exactes']}</td>"
                            f"<td>{number(r['latence_mediane_s'], t['lang'], 1)} s</td></tr>" for n, r in MODELS)
            heads = "".join(f'<th scope="col">{e(h)}</th>' for h in t["models_head"])
            return (f'<figure class="bench"><table><thead><tr>{heads}</tr></thead><tbody>{rows_}</tbody></table>'
                    f'<figcaption>{e(typo(t["models_caption"]))} <a href="{BLOB}/docs/veille/modeles-locaux.md">'
                    f'{e(t["source"])}</a></figcaption></figure>')
        img, w, h, alt = m
        src = f'{t["root"]}assets/img/{img}.webp'
        return (f'<a class="zoom capture" href="{src}" data-hint="{e(t["zoom_hint"])}"><img src="{src}" alt="{e(alt)}" width="{w}" height="{h}" '
                f'loading="lazy"></a>')

    rows = "".join(f'<article class="row" data-reveal><div><h3>{e(typo(title))}</h3><p>{e(typo(text))}</p></div>{media(m)}</article>'
                   for title, text, m in t["rows"])
    # Registre à trois filets : un groupe par domaine (th scope="rowgroup"), une ligne par mesure, la règle sous le résultat.
    head = "".join(f"<th scope=\"col\">{e(h)}</th>" for h in t["table_head"])
    end = science.forecast_weight(72, -500, 365)[-1]
    groups = []
    for area, lines in t["table"]:
        body = [f'<tr class="group"><th scope="rowgroup" colspan="3">{e(area)}</th></tr>']
        for what, on, result, url, kind in lines:
            result = e(typo(result.format(hall=number(end["hall"], t["lang"], 1),
                                          rule=number(end["regle_7700"], t["lang"], 1), score=GEMMA["exactes"][0],
                                          tools=GEMMA["bon_outil"][0])))
            result = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", result)
            link = f' <a class="source" href="{e(url)}">{e(t["source"])}</a>' if url else ""
            figure = ruler(kind, t, {k: v["mae"] for k, v in data["series"].items()}) if kind else ""
            body.append(f'<tr data-reveal><th scope="row">{e(what)}</th><td>{e(typo(on))}</td>'
                        f'<td><p class="result">{result}{link}</p>{figure}</td></tr>')
        groups.append(f"<tbody>{''.join(body)}</tbody>")
    table = f'<table aria-labelledby="proof-title"><thead><tr>{head}</tr></thead>{"".join(groups)}</table>'
    stack = ("<dl>" + "".join(f'<div><dt><span class="key">{i}</span> {e(layer)}</dt><dd><strong>{e(tools)}</strong> '
                              f'{e(typo(fact))}</dd></div>' for i, (layer, tools, fact) in enumerate(t["stack"], 1))
             + "</dl>" + plate(t) + f'<p class="colophon">{e(typo(t["colophon"].format(font=FONT)))}</p>')
    facts = "".join(f'<li><a href="{e(url)}">{e(text)}</a></li>' if url else f"<li>{e(text)}</li>" for text, url in t["facts"])
    cols = "".join(f'<div><h2>{e(title)}</h2><ul>' + "".join(f'<li><a href="{e(u)}">{e(label)}</a></li>' for label, u in links)
                   + "</ul></div>" for title, links in t["footer"])
    values = plain | {
        "hall": hall(t), "route": route(t), "stack": stack, "nav_github_href": REPO,
        "diagram": diagram(t["diagram_label"]), "steps": steps, "scatter": scatter(data, t), "tabs": tabs, "rows": rows,
        "table": table, "facts": facts, "footer_cols": cols, "install_statement": typo(t["install_statement"]),
        "install_code": "".join(f'<div><h3 id="os-{i}">{e(system)}</h3><pre><code>{e(code)}</code></pre></div>'
                                for i, (system, code) in enumerate(t["install_code"])),
         "calc_range": e(typo(t["calc_range"])),
        "demo_steps": "".join(f"<li>{e(typo(s))}</li>" for s in t["demo_steps"]),
        # chiffres affichés sans script : mêmes calculs que l'application (femme, 34 ans, 168 cm, 72 kg, peu active)
        "calc_default": number(science.mifflin_st_jeor("F", 72, 168, 34) * science.ACTIVITY_LEVELS["peu_actif"], t["lang"]),
        "mae_value": number(data["series"]["modele"]["mae"], t["lang"], 2),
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
    for t, folder in ((LEGAL_FR, DIST / "mentions-legales"), (LEGAL_EN, DIST / "en" / "legal-notice")):
        folder.mkdir(parents=True)
        (folder / "index.html").write_text(render_legal(t), encoding="utf-8")
    print(f"site construit dans {DIST.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
