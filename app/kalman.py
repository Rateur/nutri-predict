"""Estimation adaptative de la dépense énergétique réelle à partir des pesées et des apports.

Filtre de Kalman à deux états : x = [poids réel (kg), dépense totale (kcal/j)].
- Prédiction : poids(t+1) = poids(t) + (apport(t) − dépense(t)) / ρ ; la dépense suit une marche aléatoire.
- Mise à jour : la pesée observée = poids réel + bruit (eau, glycogène, transit : ~0,7 kg d'écart-type).

Le filtre part de l'estimation théorique (Mifflin × NAP) et la corrige avec les vraies données de
l'utilisateur : c'est la partie « le modèle apprend de toi ». Il gère les jours sans pesée ou sans saisie.
Hall & Chow (2011) montrent qu'il faut environ 4 semaines de pesées quotidiennes pour un intervalle
à 95 % sous 300 kcal/j : l'incertitude est donc toujours affichée.
"""
from dataclasses import dataclass

import numpy as np

from app.science import RHO_KCAL_PER_KG

WEIGHT_NOISE_KG = 0.7          # écart-type d'une pesée autour du poids réel
WEIGHT_DRIFT_KG = 0.05         # variation quotidienne non expliquée par le bilan énergétique
EXPENDITURE_DRIFT_KCAL = 15    # adaptation lente de la dépense d'un jour à l'autre
PRIOR_EXPENDITURE_SD = 300     # incertitude de l'estimation théorique de départ


@dataclass
class DayLog:
    weight_kg: float | None = None
    intake_kcal: float | None = None


@dataclass
class ExpenditureEstimate:
    kcal: float
    low: float
    high: float
    trend_weight_kg: float
    days_used: int
    weighings: int
    trajectory: list[dict]

    @property
    def reliable(self) -> bool:
        return self.high - self.low < 600


def estimate_expenditure(days: list[DayLog], prior_kcal: float) -> ExpenditureEstimate:
    """`days` : un élément par jour calendaire, dans l'ordre, avec des trous éventuels."""
    first_weight = next((d.weight_kg for d in days if d.weight_kg is not None), None)
    if first_weight is None:
        raise ValueError("au moins une pesée est nécessaire")
    x = np.array([first_weight, prior_kcal], dtype=float)
    p = np.diag([WEIGHT_NOISE_KG ** 2, PRIOR_EXPENDITURE_SD ** 2])
    h = np.array([[1.0, 0.0]])
    r = WEIGHT_NOISE_KG ** 2
    trajectory = []
    for index, day in enumerate(days):
        if index > 0:
            # Sans saisie de repas, on ne sait rien du bilan : pas de variation attendue, plus d'incertitude.
            known_intake = day.intake_kcal is not None
            intake = day.intake_kcal if known_intake else x[1]
            f = np.array([[1.0, -1.0 / RHO_KCAL_PER_KG if known_intake else 0.0], [0.0, 1.0]])
            x = np.array([x[0] + (intake - x[1]) / RHO_KCAL_PER_KG, x[1]])
            weight_drift = WEIGHT_DRIFT_KG if known_intake else 4 * WEIGHT_DRIFT_KG
            p = f @ p @ f.T + np.diag([weight_drift ** 2, EXPENDITURE_DRIFT_KCAL ** 2])
        if day.weight_kg is not None:
            innovation = day.weight_kg - x[0]
            s = (h @ p @ h.T)[0, 0] + r
            k = (p @ h.T)[:, 0] / s
            x = x + k * innovation
            p = (np.eye(2) - np.outer(k, h[0])) @ p
        trajectory.append({"jour": index, "poids_tendance": round(float(x[0]), 2),
                           "depense": round(float(x[1])), "depense_sd": round(float(np.sqrt(p[1, 1])))})
    sd = float(np.sqrt(p[1, 1]))
    return ExpenditureEstimate(
        kcal=round(float(x[1])), low=round(float(x[1] - 1.96 * sd)), high=round(float(x[1] + 1.96 * sd)),
        trend_weight_kg=round(float(x[0]), 2), days_used=len(days),
        weighings=sum(d.weight_kg is not None for d in days), trajectory=trajectory)
