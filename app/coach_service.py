"""Logique métier du coach : assemble le profil, le modèle, les formules et le filtre de Kalman."""
import time
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import science
from app.bodyfat import BodyFatModel
from app.kalman import DayLog, estimate_expenditure
from app.models import MealEntry, Measurement, PredictionLog, User
from app.monitoring import PREDICTED_BODYFAT, PREDICTION_LATENCY, PREDICTIONS, DriftMonitor

HISTORY_DAYS = 120
REACHED = "Poids visé atteint : l'objectif passe au maintien. Pour continuer, choisissez un autre poids visé dans Mon compte."
# Dernier profil compté par utilisateur pour le bilan : (jour, entrées du modèle).
# Incident du 05/12/2026 (docs/incidents/2026-12-05-derive-faux-positif.md) : chaque affichage du bilan
# comptait une prédiction, et un seul utilisateur qui rechargeait la page faisait « dériver » les entrées.
# shortcut: mémoire du processus ; à déplacer dans Redis si l'API tourne sur plusieurs workers.
_COUNTED: dict[int, tuple[date, tuple]] = {}


def predict_bodyfat(session: Session, model: BodyFatModel, drift: DriftMonitor | None, **inputs) -> dict:
    """Prédiction instrumentée : métriques Prometheus, suivi de dérive, journal anonyme (arrondi)."""
    start = time.perf_counter()
    result = model.predict(**inputs)
    elapsed = time.perf_counter() - start
    PREDICTIONS.labels(result.model_version).inc()
    PREDICTION_LATENCY.observe(elapsed)
    PREDICTED_BODYFAT.observe(result.body_fat_pct)
    if drift:
        drift.observe(inputs)
    session.add(PredictionLog(model_version=result.model_version, sex=inputs["sex"], age=int(inputs["age"]),
                              weight_kg=round(inputs["weight_kg"]), height_cm=round(inputs["height_cm"]),
                              waist_cm=round(inputs["waist_cm"]), body_fat_pct=result.body_fat_pct,
                              latency_ms=round(elapsed * 1000, 3)))
    session.commit()
    return {**result.__dict__, "warnings": domain_warnings(inputs)}


def domain_warnings(inputs: dict) -> list[str]:
    if inputs["age"] > 59:
        return ["Âge hors du domaine d'entraînement (18-59 ans) : estimation moins fiable."]
    return []


def build_summary(session: Session, user: User, model: BodyFatModel, drift: DriftMonitor | None = None) -> dict:
    profile = user.profile
    if profile is None:
        raise LookupError("profil à compléter avant le bilan")
    today = date.today()
    since = today - timedelta(days=HISTORY_DAYS)
    measures = session.scalars(select(Measurement).where(Measurement.user_id == user.id, Measurement.day >= since)
                               .order_by(Measurement.day)).all()
    if not measures:
        raise LookupError("au moins une pesée est nécessaire pour le bilan")
    intake = dict(session.execute(
        select(MealEntry.day, func.sum(MealEntry.kcal)).where(MealEntry.user_id == user.id, MealEntry.day >= since)
        .group_by(MealEntry.day)).all())

    age = today.year - profile.birth_year
    weight = measures[-1].weight_kg
    waist = next((m.waist_cm for m in reversed(measures) if m.waist_cm), None)
    bmi = science.bmi(weight, profile.height_cm)
    bmr = {"mifflin_st_jeor": science.mifflin_st_jeor(profile.sex, weight, profile.height_cm, age),
           "harris_benedict": science.harris_benedict(profile.sex, weight, profile.height_cm, age),
           "black_1996": science.black_1996(profile.sex, weight, profile.height_cm, age)}
    bodyfat = None
    if waist:
        inputs = {"sex": profile.sex, "age": age, "weight_kg": weight, "height_cm": profile.height_cm, "waist_cm": waist}
        if _COUNTED.get(user.id) != (today, tuple(inputs.values())):
            # Un profil compte une fois par jour pour le monitoring, sauf s'il change (nouvelle mesure).
            bodyfat = predict_bodyfat(session, model, drift, **inputs)
            _COUNTED[user.id] = (today, tuple(inputs.values()))
        else:
            bodyfat = {**model.predict(**inputs).__dict__, "warnings": domain_warnings(inputs)}
        bmr["katch_mcardle"] = science.katch_mcardle(weight, bodyfat["body_fat_pct"])

    theoretical = science.tdee(bmr["mifflin_st_jeor"], profile.activity)
    weights = {m.day: m.weight_kg for m in measures}
    start = measures[0].day
    days = [start + timedelta(days=i) for i in range((today - start).days + 1)]
    complete = {d: kcal for d, kcal in intake.items() if d < today}  # la journée en cours n'est pas finie : affichée, pas comptée
    adaptive = estimate_expenditure([DayLog(weights.get(d), complete.get(d)) for d in days], prior_kcal=theoretical)
    retained = adaptive.kcal if adaptive.reliable else round(theoretical)
    conditions, trend_bmi = tuple(profile.conditions), science.bmi(adaptive.trend_weight_kg, profile.height_cm)
    aim, now = profile.target_weight_kg, adaptive.trend_weight_kg
    reached = bool(aim) and (profile.goal == "perte" and now <= aim and not science.deficit_refusal(conditions, trend_bmi)
                             or profile.goal == "prise" and now >= aim)
    target = science.calorie_target(profile.sex, now, retained, "maintien" if reached else profile.goal, conditions, trend_bmi)
    if reached:
        target["adaptations"].insert(0, REACHED)
    points = dict(zip(days, adaptive.trajectory, strict=True))
    trend = {day: point["poids_tendance"] for day, point in points.items()}
    week_ago = trend.get(today - timedelta(days=7))
    recent_intake = [complete[d] for d in days[-14:] if d in complete]
    forecast = science.forecast_weight(adaptive.trend_weight_kg, target["ecart_kcal"], 182)
    # Le coach repasse au maintien à un IMC de 18,5 : la prévision s'arrête au même poids.
    lowest = round(science.BMI_UNDERWEIGHT * (profile.height_cm / 100) ** 2, 2)
    stopped = target["ecart_kcal"] < 0 and forecast[-1]["hall"] < lowest
    if stopped:
        forecast = [{**p, "hall": max(p["hall"], lowest), "regle_7700": max(p["regle_7700"], lowest)} for p in forecast]

    eta = None
    if aim and target["objectif_applique"] == "perte":
        eta = next((p["jour"] for p in forecast if p["hall"] <= aim), None)
    elif aim and target["objectif_applique"] == "prise":
        eta = next((p["jour"] for p in forecast if p["hall"] >= aim), None)

    warnings = list(target["adaptations"])  # la santé d'abord
    told = target["objectif_applique"] != profile.goal and not reached   # l'adaptation le dit déjà
    if bmi < science.BMI_UNDERWEIGHT and not told:
        warnings.append("IMC inférieur à 18,5 : une perte de poids n'est pas recommandée. Parlez-en à un professionnel de santé.")
    if not adaptive.reliable and "tca" not in conditions:   # pas de consigne de contrôle quotidien après un tel antécédent
        warnings.append("Dépense réelle encore incertaine : pesez-vous et notez vos repas chaque jour, environ 4 semaines.")
    if stopped:
        limit = f"{lowest:.1f}".replace(".", ",")
        warnings.append(f"Prévision arrêtée à {limit} kg, le poids d'un IMC de 18,5 : le coach ne propose pas d'aller plus bas.")
    if target["plancher_applique"]:
        warnings.append("Objectif ramené au plancher calorique de sécurité.")
    if waist is None:
        warnings.append("Ajoutez un tour de taille pour estimer votre masse grasse.")

    return {
        "profil": {"age": age, "sexe": profile.sex, "taille_cm": profile.height_cm, "poids_kg": weight,
                   "imc": round(bmi, 1), "categorie_imc": science.bmi_category(bmi), "objectif": profile.goal,
                   "poids_cible_kg": profile.target_weight_kg, "antecedents": profile.conditions},
        "masse_grasse": bodyfat,
        "metabolisme_de_base": {k: round(v) for k, v in bmr.items()},
        "depense": {"theorique": round(theoretical), "adaptative": adaptive.kcal, "basse": adaptive.low,
                    "haute": adaptive.high, "fiable": adaptive.reliable, "jours": adaptive.days_used,
                    "pesees": adaptive.weighings, "retenue": retained,
                    "source": "pesées (Kalman)" if adaptive.reliable else "formule (Mifflin × NAP)"},
        "objectif_calorique": target,
        "apport_moyen_14j": round(sum(recent_intake) / len(recent_intake)) if recent_intake else None,
        "tendance": {"poids_tendance_kg": adaptive.trend_weight_kg,
                     "variation_7j_kg": round(adaptive.trend_weight_kg - week_ago, 2) if week_ago else None,
                     "jours_avant_objectif": eta},
        "prevision": forecast,
        "historique": [{"jour": d.isoformat(), "poids": weights.get(d), "tendance": trend[d],
                        "apport": round(intake[d]) if d in intake else None,
                        "depense": points[d]["depense"], "depense_sd": points[d]["depense_sd"]} for d in days],
        "avertissements": warnings,
    }
