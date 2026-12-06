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

INK, G600, G300, G200 = "#0F2A15", "#2B7534", "#9CCB93", "#C6E0BF"


def fr_typo(text: str) -> str:
    """Espaces insécables françaises avant : ; ? ! et dans les guillemets ; nombres jamais coupés."""
    for mark in (" :", " ;", " ?", " !"):
        text = text.replace(mark, "\u00a0" + mark[1])
    text = re.sub(r"(?<=\d) (?=\d{3}\b)", "\u202f", text)   # 2 890 reste sur une ligne
    return text.replace("« ", "«\u00a0").replace(" »", "\u00a0»")


# --------------------------------------------------------------------------- textes

FR = {
    "lang": "fr", "root": "", "home": "./", "canonical": "https://nutri-predict.rateur.fr/",
    "other_href": "en/", "other_lang": "en", "other_name": "English",
    "title": "NutriPredict — le coach nutrition qui apprend de vos pesées",
    "description": "Un coach nutrition open source qui mesure votre vraie dépense à partir de vos pesées, "
                   "avec un modèle entraîné sur de vrais scanners et un assistant qui cite ses sources.",
    "skip": "Aller au contenu", "nav_label": "Navigation",
    "nav_method": "La méthode", "nav_model": "Le modèle", "nav_coach": "Le coach", "nav_install": "L'installer",
    "hero_lede": "Un coach nutrition open source qui mesure votre vraie dépense à partir de vos pesées.",
    "hero_cta": "Installer NutriPredict", "h1_a": "Le vrai chiffre,", "h1_b": "pas la formule.",
    "hero_figure": "kcal par jour, estimées sur 46 pesées d'un profil de démonstration fictif. La formule en annonçait 2 890.",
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
    "hall_caption": "Avec 500 kcal de moins par jour, pour le poids saisi : la règle des 7 700 kcal promet une perte en "
                    "ligne droite ; le modèle de Hall, celui de l'application, prévoit une perte qui ralentit.",
    "hall_rule": "règle des 7 700 kcal", "hall_model": "modèle de Hall", "hall_x": "mois",
    "hall_gap": "À 12 mois : {hall} kg selon Hall, {rule} kg selon la règle.",
    "stack_title": "Construit avec",
    "stack": [("Données", "Python, DuckDB"), ("Modèle", "scikit-learn, MLflow"), ("Service", "FastAPI, SQLAlchemy, PostgreSQL 16"),
              ("Coach", "Ollama (Gemma 4) ou l'API Mistral"), ("Livraison", "Docker Compose, GitHub Actions, GHCR"),
              ("Supervision", "Prometheus, Alertmanager, Grafana")],
    "install_needs": "Il faut Docker. Pour le coach : une carte graphique de 8 Go pour Gemma 4, sinon l'option -SansIA ou l'API Mistral.",
    "about_c": "Je cherche une alternance de deux ans en intelligence artificielle.",
    "source": "source",
    "models_head": ("Modèle", "Bon outil", "Chiffres exacts", "Latence médiane"),
    "models_caption": "Banc d'essai sur les 8 questions de la démo, carte graphique RTX 4070 de 8 Go.",
    "proof_a": "Ce qui est mesuré,", "proof_b": "et sur quoi",
    "table_head": ("Domaine", "Ce qui est mesuré", "Sur quoi", "Résultat"),
    "table": [("Modèle", "Masse grasse", "11 707 adultes passés au scanner DXA (NHANES)",
               "2,68 points d'écart, 15 % de mieux que la formule RFM", f"{BLOB}/models/bodyfat_card.json"),
              ("Modèle", "Dépense réelle", "Profil de démonstration fictif (pesées simulées)", "2 630 ± 208 kcal, quand la formule annonçait 2 890", f"{BLOB}/app/seed_demo.py"),
              ("Modèle", "Prévision du poids", "Modèle dynamique de Hall (NIH)", "Une perte qui ralentit, comme dans la réalité"),
              ("Données", "Aliments", "Ciqual 2025 (ANSES) et Open Food Facts", "30 222 aliments, par nom ou code-barres"),
              ("Coach", "Modèle de langage", "7 modèles, 8 questions, une RTX 4070",
               "Gemma 4 26B : 8 bons outils sur 8, 8 chiffres exacts sur 8", f"{BLOB}/docs/veille/modeles-locaux.md"),
              ("Qualité", "Tests", "Intégration continue sur PostgreSQL", "126 tests, 87 % du code couvert", f"{REPO}/actions/workflows/ci.yml"),
              ("Qualité", "Livraison", "Un tag de version", "L'image publiée sur GHCR et la release, après la même CI", f"{REPO}/releases"),
              ("Qualité", "Supervision", "Pannes simulées dans Docker", "Alerte reçue en 30 secondes ; trois incidents corrigés", f"{REPO}/tree/main/docs/incidents")],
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
    "install_code": "git clone https://github.com/Rateur/nutri-predict\n"
                    ".\\scripts\\start.ps1        # Windows\n"
                    "bash scripts/start.sh      # Linux, macOS",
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
    "skip": "Skip to content", "nav_label": "Navigation",
    "nav_method": "How it works", "nav_model": "The model", "nav_coach": "The coach", "nav_install": "Install",
    "hero_lede": "An open-source nutrition coach that measures what you really burn from your weigh-ins.",
    "hero_cta": "Install NutriPredict", "h1_a": "The real number,", "h1_b": "not the formula.",
    "hero_figure": "kcal a day, estimated from 46 weigh-ins of a fictional demo profile. The formula said 2,890.",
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
    "hall_caption": "Eating 500 kcal less a day, for the weight you entered: the 7,700 kcal rule promises a straight-line "
                    "loss; Hall's model, the one the app uses, forecasts a loss that slows down.",
    "hall_rule": "7,700 kcal rule", "hall_model": "Hall's model", "hall_x": "months",
    "hall_gap": "At 12 months: {hall} kg according to Hall, {rule} kg according to the rule.",
    "stack_title": "Built with",
    "stack": [("Data", "Python, DuckDB"), ("Model", "scikit-learn, MLflow"), ("Service", "FastAPI, SQLAlchemy, PostgreSQL 16"),
              ("Coach", "Ollama (Gemma 4) or the Mistral API"), ("Delivery", "Docker Compose, GitHub Actions, GHCR"),
              ("Monitoring", "Prometheus, Alertmanager, Grafana")],
    "install_needs": "You need Docker. For the coach: an 8 GB graphics card for Gemma 4, or else the -SansIA option or the Mistral API.",
    "about_c": "I'm looking for a two-year work-study position in AI.",
    "source": "source",
    "models_head": ("Model", "Right tool", "Exact numbers", "Median latency"),
    "models_caption": "Benchmark on the demo's 8 questions, RTX 4070 graphics card with 8 GB.",
    "proof_a": "What is measured,", "proof_b": "and on what",
    "table_head": ("Area", "What is measured", "On what", "Result"),
    "table": [("Model", "Body fat", "11,707 adults scanned by DXA (NHANES)",
               "2.68 points of error, 15% better than the RFM formula", f"{BLOB}/models/bodyfat_card.json"),
              ("Model", "Real expenditure", "Fictional demo profile (simulated weigh-ins)", "2,630 ± 208 kcal, where the formula said 2,890", f"{BLOB}/app/seed_demo.py"),
              ("Model", "Weight forecast", "Hall's dynamic model (NIH)", "Weight loss that slows down, as it really does"),
              ("Data", "Foods", "Ciqual 2025 (ANSES) and Open Food Facts", "30,222 foods, by name or barcode"),
              ("Coach", "Language model", "7 models, 8 questions, one RTX 4070",
               "Gemma 4 26B: right tool 8 times out of 8, exact numbers 8 out of 8", f"{BLOB}/docs/veille/modeles-locaux.md"),
              ("Quality", "Tests", "Continuous integration on PostgreSQL", "126 tests, 87% of the code covered", f"{REPO}/actions/workflows/ci.yml"),
              ("Quality", "Delivery", "A version tag", "The image published on GHCR and the release, after the same CI", f"{REPO}/releases"),
              ("Quality", "Monitoring", "Simulated outages in Docker", "Alert received in 30 seconds; three incidents fixed", f"{REPO}/tree/main/docs/incidents")],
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
    "install_code": "git clone https://github.com/Rateur/nutri-predict\n"
                    ".\\scripts\\start.ps1        # Windows\n"
                    "bash scripts/start.sh      # Linux, macOS",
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
            f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{html.escape(t["hall_caption"])}">'
            f'<line x1="{left}" y1="{top + span_y}" x2="{left + span_x}" y2="{top + span_y}" class="axis-line"/>'
            f'<g class="curves"><path class="rule" d="{path("regle_7700")}"/><path class="model" d="{path("hall")}"/></g>'
            f'<text class="label rule-label" x="{x(365):.0f}" y="{y(last["regle_7700"]) + 24:.0f}" text-anchor="end">{html.escape(t["hall_rule"])}</text>'
            f'<text class="label model-label" x="{x(365):.0f}" y="{y(last["hall"]) - 14:.0f}" text-anchor="end">{html.escape(t["hall_model"])}</text>'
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
    return (f'<svg class="scatter" viewBox="0 0 {w} {w}" role="img" aria-label="{html.escape(t["scatter_caption"])}" '
            f'data-scale="{lo} {hi} {pad} {span}" data-keys="{" ".join(keys)}" data-maes="{maes}" '
            f'data-active="{keys[0]}" data-tip="{html.escape(t["scatter_tip"])}">'
            f'<rect x="{pad}" y="12" width="{span}" height="{span}" class="plot"/>'
            f'<line x1="{px(lo)}" y1="{py(lo)}" x2="{px(hi)}" y2="{py(hi)}" class="diag"/>'
            f'<g class="dots">{dots}</g><g class="ticks">{ticks}</g>'
            f'<text x="{pad + span / 2}" y="{w - 2}" text-anchor="middle" class="axis">{html.escape(t["scatter_x"])}</text>'
            f'<text transform="translate(12 {12 + span / 2}) rotate(-90)" text-anchor="middle" class="axis">'
            f'{html.escape(t["scatter_y"])}</text></svg>')


# --------------------------------------------------------------------------- mentions légales
# Site personnel, non professionnel : l'article 1-1, II de la LCEN (loi SREN du 21 mai 2024) permet de ne publier que le
# nom et l'adresse de l'hébergeur, l'identité de l'éditeur ayant été communiquée à celui-ci. Aucun cookie, aucun traceur.
MODELS = {"fr": [("Gemma 4 26B", "8/8", "8/8", "10,6 s"), ("Gemma 4 12B", "8/8", "8/8", "12,3 s"),
                 ("Ministral 3 8B", "8/8", "7/8", "9,1 s"), ("Qwen 3.6 35B", "5/8", "5/8", "6,7 s")],
          "en": [("Gemma 4 26B", "8/8", "8/8", "10.6 s"), ("Gemma 4 12B", "8/8", "8/8", "12.3 s"),
                 ("Ministral 3 8B", "8/8", "7/8", "9.1 s"), ("Qwen 3.6 35B", "5/8", "5/8", "6.7 s")]}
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
         "ressource chargée depuis un autre site. Aucun bandeau de consentement n'est donc nécessaire. Comme tout "
         "hébergeur, GitHub enregistre des données techniques de connexion, dont l'adresse IP, pour la sécurité du "
         "service : voir sa [déclaration de confidentialité]({GITHUB_PRIVACY}). Vous pouvez saisir la "
         "[CNIL](https://www.cnil.fr/fr/plaintes) en cas de réclamation."),
        ("Propriété intellectuelle", "Le code de NutriPredict est publié sous [licence MIT]({BLOB}/LICENSE). Gravures : album "
         "Vilmorin-Andrieux (1883-1904), domaine public, via Wikimedia Commons. Données : NHANES (CDC, domaine public), "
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
         "runs in your browser and sends nothing), no cookie, no analytics, no resource loaded from another site, so no "
         "consent banner is needed. Like any host, GitHub logs technical connection data, including IP addresses, to "
         "keep the service secure: see its [privacy statement]({GITHUB_PRIVACY_EN}). You can lodge a complaint with the "
         "[CNIL](https://www.cnil.fr/en/home), the French data protection authority."),
        ("Intellectual property", "NutriPredict's code is released under the [MIT license]({BLOB}/LICENSE). Engravings: "
         "Vilmorin-Andrieux album (1883-1904), public domain, via Wikimedia Commons. Data: NHANES (CDC, public domain), "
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
    plain = {k: e(typo(v)) for k, v in t.items() if isinstance(v, str) and k not in ("install_statement", "install_code")}
    steps = "".join(f'<div><h3>{e(a)}</h3><p>{e(typo(b))}</p></div>' for a, b in t["steps"])
    tabs = "".join(f'<button type="button" role="tab" id="tab-{k}" data-tab="{k}" aria-controls="nuage" '
                   f'aria-selected="{str(k == "modele").lower()}" tabindex="{0 if k == "modele" else -1}">'
                   f'{e(t["tab_" + k])}</button>' for k in ("modele", "rfm", "deurenberg"))
    def media(m) -> str:
        if m == "modeles":   # même tableau que le README (docs/veille/modeles-locaux.md)
            rows_ = "".join(f"<tr><th scope=\"row\">{e(n)}</th><td>{a}</td><td>{b}</td><td>{c}</td></tr>"
                            for n, a, b, c in MODELS[t["lang"]])
            heads = "".join(f'<th scope="col">{e(h)}</th>' for h in t["models_head"])
            return (f'<figure class="bench"><table><thead><tr>{heads}</tr></thead><tbody>{rows_}</tbody></table>'
                    f'<figcaption>{e(typo(t["models_caption"]))} <a href="{BLOB}/docs/veille/modeles-locaux.md">'
                    f'{e(t["source"])}</a></figcaption></figure>')
        img, w, h, alt = m
        src = f'{t["root"]}assets/img/{img}.webp'
        return (f'<a class="zoom capture" href="{src}" data-hint="{e(t["zoom_hint"])}"><img src="{src}" alt="{e(alt)}" width="{w}" height="{h}" '
                f'loading="lazy"></a>')

    rows = "".join(f'<article class="row"><div><h3>{e(typo(title))}</h3><p>{e(typo(text))}</p></div>{media(m)}</article>'
                   for title, text, m in t["rows"])
    head = "".join(f"<th scope=\"col\">{e(h)}</th>" for h in t["table_head"])
    body, previous = [], None
    for area, what, on, result, *url in t["table"]:
        link = f' <a class="source" href="{e(url[0])}">{e(t["source"])}</a>' if url else ""
        body.append(f'<tr><th scope="row">{e(area) if area != previous else ""}</th><td>{e(what)}</td>'
                    f'<td>{e(typo(on))}</td><td>{e(typo(result))}{link}</td></tr>')
        previous = area
    table = f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table>"
    stack = "".join(f"<div><dt>{e(a)}</dt><dd>{e(b)}</dd></div>" for a, b in t["stack"])
    facts = "".join(f'<li><a href="{e(url)}">{e(text)}</a></li>' if url else f"<li>{e(text)}</li>" for text, url in t["facts"])
    cols = "".join(f'<div><h2>{e(title)}</h2><ul>' + "".join(f'<li><a href="{e(u)}">{e(label)}</a></li>' for label, u in links)
                   + "</ul></div>" for title, links in t["footer"])
    values = plain | {
        "hall": hall(t), "stack": stack, "nav_github_href": REPO,
        "diagram": diagram(t["diagram_label"]), "steps": steps, "scatter": scatter(data, t), "tabs": tabs, "rows": rows,
        "table": table, "facts": facts, "footer_cols": cols, "install_statement": typo(t["install_statement"]),
        "install_code": e(t["install_code"]), "calc_range": e(typo(t["calc_range"])),
    }
    return Template((SITE / "src" / "template.html").read_text(encoding="utf-8")).substitute(values)


def main() -> None:
    if DIST.exists():
        shutil.rmtree(DIST)
    (DIST / "en").mkdir(parents=True)
    shutil.copytree(SITE / "assets", DIST / "assets", ignore=shutil.ignore_patterns("data"))
    for name in ("style.css", "main.js"):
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
