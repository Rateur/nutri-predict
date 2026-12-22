"""Tests des formules publiées et du filtre de Kalman.

Les trajectoires du filtre sont SIMULÉES ici avec le modèle de Hall, uniquement pour vérifier que le
filtre retrouve une dépense connue d'avance. Aucun modèle n'est entraîné sur ces données.
"""
import random

import pytest

from app import science
from app.kalman import DayLog, estimate_expenditure


def test_mifflin_st_jeor():
    assert science.mifflin_st_jeor("M", 80, 180, 30) == pytest.approx(1780)
    assert science.mifflin_st_jeor("F", 60, 165, 30) == pytest.approx(600 + 1031.25 - 150 - 161)


def test_harris_benedict():
    assert science.harris_benedict("M", 80, 180, 30) == pytest.approx(1853.632, abs=0.01)


def test_black_1996():
    expected_mj = 1.083 * 80 ** 0.48 * 1.80 ** 0.5 * 30 ** -0.13
    assert science.black_1996("M", 80, 180, 30) == pytest.approx(expected_mj * 239.006)
    assert 1700 < science.black_1996("M", 80, 180, 30) < 1950


def test_katch_mcardle():
    assert science.katch_mcardle(80, 20) == pytest.approx(370 + 21.6 * 64)


@pytest.mark.parametrize("value, label", [(17, "maigreur"), (22, "corpulence normale"), (27, "surpoids"), (32, "obésité")])
def test_bmi_category(value, label):
    assert science.bmi_category(value) == label


def test_calorie_target_respects_floor_and_rate():
    target = science.calorie_target("F", 50, 1400, "perte")
    assert target["kcal"] == 1200 and target["plancher_applique"]
    heavy = science.calorie_target("M", 120, 3000, "perte")
    assert heavy["ecart_kcal"] == -500
    light = science.calorie_target("M", 38, 2000, "perte")
    assert light["ecart_kcal"] == pytest.approx(-0.01 * 38 * science.RHO_KCAL_PER_KG / 7, abs=1)


def test_no_deficit_for_an_underweight_person():
    # QA du 21/12 : IMC 16,9 et objectif « perte » donnaient 500 kcal de moins par jour, à côté d'un avertissement contraire
    target = science.calorie_target("F", 46, 1900, "perte", bmi=16.9)
    assert target["ecart_kcal"] == 0 and target["objectif_applique"] == "maintien"
    assert "18,5" in target["adaptations"][0]
    assert science.calorie_target("F", 52, 1900, "perte", bmi=18.5)["objectif_applique"] == "perte"
    assert science.calorie_target("F", 46, 1900, "prise", bmi=16.9)["ecart_kcal"] == 300


def test_forecast_hall_slows_down_vs_7700():
    points = science.forecast_weight(90, -500, 365)
    last = points[-1]
    assert last["jour"] == 365 and science.forecast_weight(90, -500, 90)[-1]["jour"] == 90   # s'arrêtait au jour 364, ou 84
    assert last["regle_7700"] < last["hall"] < 90          # Hall perd moins que la règle linéaire
    first_month = points[4]["hall"] - points[0]["hall"]
    last_month = points[-1]["hall"] - points[-5]["hall"]
    assert abs(last_month) < abs(first_month)               # et la perte ralentit


def simulate(days, true_expenditure, intake, start_weight=85.0, noise=0.7, seed=1, missing=0.0):
    """Trajectoire synthétique : dépense qui s'adapte au poids (Hall), pesées bruitées, trous aléatoires."""
    rng = random.Random(seed)
    weight, logs, expenditures = start_weight, [], []
    for _ in range(days):
        expenditure = true_expenditure + science.EPSILON_KCAL_PER_KG_DAY * (weight - start_weight)
        expenditures.append(expenditure)
        observed = weight + rng.gauss(0, noise) if rng.random() >= missing else None
        logs.append(DayLog(weight_kg=observed, intake_kcal=intake))
        weight += (intake - expenditure) / science.RHO_KCAL_PER_KG
    return logs, expenditures[-1]


def test_kalman_recovers_true_expenditure():
    logs, true_final = simulate(70, true_expenditure=2600, intake=2100)
    estimate = estimate_expenditure(logs, prior_kcal=2200)   # point de départ volontairement faux de 400 kcal
    assert abs(estimate.kcal - true_final) < 150
    assert estimate.low < true_final < estimate.high
    assert estimate.reliable


def test_kalman_uncertainty_shrinks_with_data():
    logs, _ = simulate(60, true_expenditure=2400, intake=1900)
    early = estimate_expenditure(logs[:7], prior_kcal=2400)
    late = estimate_expenditure(logs, prior_kcal=2400)
    assert (late.high - late.low) < (early.high - early.low) / 2
    assert not early.reliable


def test_kalman_handles_missing_days():
    logs, true_final = simulate(80, true_expenditure=2500, intake=2000, missing=0.4, seed=7)
    logs[10] = DayLog(weight_kg=None, intake_kcal=None)       # jour totalement vide
    estimate = estimate_expenditure(logs, prior_kcal=2300)
    assert estimate.weighings < 80
    assert abs(estimate.kcal - true_final) < 250


def test_kalman_requires_one_weighing():
    with pytest.raises(ValueError):
        estimate_expenditure([DayLog(intake_kcal=2000)], prior_kcal=2000)


def test_calorie_target_adapts_to_declared_conditions():
    base = science.calorie_target("M", 90, 2800, "perte")
    assert base["ecart_kcal"] == -500 and base["adaptations"] == [] and base["objectif_applique"] == "perte"
    eating_disorder = science.calorie_target("F", 60, 2100, "perte", ("tca",))
    assert eating_disorder["ecart_kcal"] == 0 and eating_disorder["objectif_applique"] == "maintien"
    assert "trouble du comportement alimentaire" in eating_disorder["adaptations"][0]
    assert science.calorie_target("F", 60, 2100, "perte", ("grossesse_allaitement",))["ecart_kcal"] == 0
    diabetes = science.calorie_target("M", 90, 2800, "perte", ("diabete", "hypertension"))
    assert diabetes["ecart_kcal"] == -300 and len(diabetes["adaptations"]) == 2
    assert science.calorie_target("M", 90, 2800, "prise", ("diabete",))["ecart_kcal"] == 300   # pas de perte : rien à plafonner
    assert science.calorie_target("M", 90, 2800, "perte", ("thyroide",))["ecart_kcal"] == -500  # information seulement
