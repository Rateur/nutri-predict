"""Formules de nutrition publiées. Fonctions pures, testées contre des valeurs calculées à la main.

Unités : poids en kg, taille en cm, âge en années, énergie en kcal par jour.
"""
import math
from typing import Literal

Sex = Literal["F", "M"]

# Niveau d'activité physique (NAP) de l'EFSA (2013) : dépense totale = métabolisme de base × NAP.
ACTIVITY_LEVELS = {"sedentaire": 1.4, "peu_actif": 1.6, "actif": 1.8, "tres_actif": 2.0}
# Densité énergétique d'une variation de poids, modèle de Hall linéarisé (Sanghvi et al. 2015, AJCN).
RHO_KCAL_PER_KG = 8840
# Hausse de dépense par kg de poids gagné : 100 kJ/j pour 1 kg (Hall et al. 2011, Lancet) ≈ 24 kcal/kg/j.
EPSILON_KCAL_PER_KG_DAY = 24
# Règle statique historique, qui suppose une perte linéaire et sans fin.
STATIC_KCAL_PER_KG = 7700
# Planchers d'apport sous lesquels le coach ne descend jamais sans suivi médical.
CALORIE_FLOOR = {"F": 1200, "M": 1500}
MJ_TO_KCAL = 239.006


def mifflin_st_jeor(sex: Sex, weight: float, height: float, age: float) -> float:
    """Mifflin et al. 1990 : la plus juste dans la revue de Frankenfield 2005."""
    return 10 * weight + 6.25 * height - 5 * age + (5 if sex == "M" else -161)


def harris_benedict(sex: Sex, weight: float, height: float, age: float) -> float:
    """Harris-Benedict révisée (Roza & Shizgal 1984)."""
    if sex == "M":
        return 88.362 + 13.397 * weight + 4.799 * height - 5.677 * age
    return 447.593 + 9.247 * weight + 3.098 * height - 4.330 * age


def black_1996(sex: Sex, weight: float, height: float, age: float) -> float:
    """Black et al. 1996, très utilisée en diététique en France (résultat en MJ converti en kcal)."""
    coefficient = 1.083 if sex == "M" else 0.963
    return coefficient * weight ** 0.48 * (height / 100) ** 0.50 * age ** -0.13 * MJ_TO_KCAL


def katch_mcardle(weight: float, body_fat_pct: float) -> float:
    """Katch-McArdle : 370 + 21,6 × masse maigre. Utilise le % de masse grasse prédit par le modèle."""
    return 370 + 21.6 * weight * (1 - body_fat_pct / 100)


def bmi(weight: float, height: float) -> float:
    return weight / (height / 100) ** 2


def bmi_category(value: float) -> str:
    """Classes de l'OMS."""
    if value < 18.5:
        return "maigreur"
    if value < 25:
        return "corpulence normale"
    if value < 30:
        return "surpoids"
    return "obésité"


def tdee(bmr: float, activity: str) -> float:
    return bmr * ACTIVITY_LEVELS[activity]


# Antécédents et situations déclarés par l'utilisateur : ils ne changent pas les mesures (le filtre de Kalman capte
# déjà leur effet réel sur la dépense), mais ils adaptent ce que le coach a le droit de recommander.
CONDITIONS = {
    "tca": "antécédent de trouble du comportement alimentaire",
    "grossesse_allaitement": "grossesse ou allaitement",
    "diabete": "diabète",
    "renale": "maladie rénale",
    "cardiaque": "maladie cardiovasculaire",
    "hypertension": "hypertension artérielle",
    "thyroide": "trouble de la thyroïde",
    "medicament_poids": "traitement qui peut influencer le poids",
}
BMI_UNDERWEIGHT = 18.5
UNDERWEIGHT_ADVICE = ("IMC inférieur à 18,5 : le coach ne propose pas de perte de poids. "
                      "Parlez-en à un professionnel de santé.")
NO_DEFICIT = {"tca", "grossesse_allaitement"}       # aucun déficit calorique proposé
CAPPED_DEFICIT = {"diabete", "renale", "cardiaque"}  # déficit plafonné, avec suivi médical
CAPPED_DEFICIT_KCAL = 300
ADVICE = {
    "tca": "Antécédent de trouble du comportement alimentaire : le coach ne propose pas de déficit calorique ; "
           "un accompagnement par un professionnel de santé est recommandé.",
    "grossesse_allaitement": "Grossesse ou allaitement : les besoins augmentent, le coach ne propose pas de déficit ; "
                             "votre sage-femme ou votre médecin reste la référence.",
    "diabete": "Diabète : déficit limité à 300 kcal par jour, à valider avec votre médecin (un traitement peut "
               "exposer à l'hypoglycémie quand on mange moins).",
    "renale": "Maladie rénale : déficit limité à 300 kcal par jour ; vos apports en protéines et en sel doivent être "
              "fixés avec votre néphrologue ou votre diététicien(ne).",
    "cardiaque": "Maladie cardiovasculaire : déficit limité à 300 kcal par jour, à valider avec votre cardiologue.",
    "hypertension": "Hypertension : réduire le sel est la recommandation principale du PNNS pour les produits salés.",
    "thyroide": "Trouble de la thyroïde : votre dépense réelle est mesurée par vos pesées, l'objectif s'y adapte "
                "automatiquement.",
    "medicament_poids": "Traitement pouvant influencer le poids : la dépense mesurée par vos pesées en tient compte ; "
                        "n'arrêtez jamais un traitement sans avis médical.",
}


def lowest_weight(height_cm: float) -> float:
    """Le poids d'un IMC de 18,5 : aucune prévision de perte ne descend plus bas."""
    return round(BMI_UNDERWEIGHT * (height_cm / 100) ** 2, 2)


def lowest_weight_advice(lowest: float) -> str:
    limit = f"{lowest:.1f}".replace(".", ",")
    return f"Prévision arrêtée à {limit} kg, le poids d'un IMC de 18,5 : le coach ne propose pas d'aller plus bas."


def deficit_refusal(conditions: tuple[str, ...], bmi: float | None) -> str | None:
    """Pourquoi aucun déficit ne doit être proposé à cette personne (maigreur, antécédent), ou None."""
    if bmi is not None and bmi < BMI_UNDERWEIGHT:
        return UNDERWEIGHT_ADVICE
    return next((ADVICE[c] for c in CONDITIONS if c in NO_DEFICIT & set(conditions)), None)


def calorie_target(sex: Sex, weight: float, expenditure: float, goal: str, conditions: tuple[str, ...] = (),
                   bmi: float | None = None) -> dict:
    """Apport conseillé selon l'objectif, avec des garde-fous :
    perte limitée à 1 % du poids par semaine, jamais sous le plancher calorique, adaptée aux antécédents,
    et aucune perte sous un IMC de 18,5 (seuil de maigreur de l'OMS)."""
    underweight = goal == "perte" and bmi is not None and bmi < BMI_UNDERWEIGHT
    adapted_goal = "maintien" if goal == "perte" and deficit_refusal(conditions, bmi) else goal
    max_deficit = 0.01 * weight * RHO_KCAL_PER_KG / 7
    if CAPPED_DEFICIT & set(conditions):
        max_deficit = min(max_deficit, CAPPED_DEFICIT_KCAL)
    change = {"perte": -min(500, max_deficit), "maintien": 0, "prise": 300}[adapted_goal]
    target = max(expenditure + change, CALORIE_FLOOR[sex])
    return {"kcal": round(target), "ecart_kcal": round(target - expenditure),
            "plancher_applique": target == CALORIE_FLOOR[sex] and expenditure + change < CALORIE_FLOOR[sex],
            "objectif_applique": adapted_goal,
            "adaptations": [UNDERWEIGHT_ADVICE] * underweight + [ADVICE[c] for c in CONDITIONS if c in conditions]}


def forecast_weight(weight: float, energy_gap: float, days: int) -> list[dict]:
    """Prévision du poids pour un écart calorique constant (apport − dépense, kcal/j).

    Hall linéarisé : ΔP(t) = (ΔE / ε)(1 − e^(−ε t / ρ)) — le corps s'adapte, la perte ralentit.
    Règle des 7 700 : ΔP(t) = ΔE × t / 7 700 — perte linéaire, surestimée à long terme.
    """
    tau = RHO_KCAL_PER_KG / EPSILON_KCAL_PER_KG_DAY
    points = []
    step = 7 if days > 60 else 1
    for day in [*range(0, days, step), days]:  # le dernier jour demandé, même entre deux semaines
        hall = energy_gap / EPSILON_KCAL_PER_KG_DAY * (1 - math.exp(-day / tau))
        points.append({"jour": day, "hall": round(weight + hall, 2),
                       "regle_7700": round(weight + energy_gap * day / STATIC_KCAL_PER_KG, 2)})
    return points
