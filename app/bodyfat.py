"""Modèle de % de masse grasse : variables, formules de référence et chargement du modèle entraîné.

Le modèle est entraîné par ml/train_bodyfat.py sur NHANES (DXA mesurée) et doit faire mieux
que la formule publiée RFM (Woolcott & Bergman, 2018) pour être livré.
"""
import json
from dataclasses import dataclass
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

MODEL_DIR = Path(__file__).resolve().parents[1] / "models"
INPUTS = ["sex", "age", "weight_kg", "height_cm", "waist_cm"]
FEATURE_NAMES = ["femme", "age", "poids_kg", "taille_cm", "tour_taille_cm", "imc", "taille_sur_tour"]


def make_features(frame: pd.DataFrame) -> np.ndarray:
    """Variables du modèle. L'IMC et le rapport taille / tour de taille aident le modèle linéaire."""
    female = (frame["sex"] == "F").astype(float)
    bmi = frame["weight_kg"] / (frame["height_cm"] / 100) ** 2
    return np.column_stack([female, frame["age"], frame["weight_kg"], frame["height_cm"],
                            frame["waist_cm"], bmi, frame["height_cm"] / frame["waist_cm"]]).astype(float)


def rfm(frame: pd.DataFrame) -> pd.Series:
    """Relative Fat Mass (Woolcott & Bergman 2018) : 64 − 20 × taille / tour de taille + 12 × femme."""
    return 64 - 20 * frame["height_cm"] / frame["waist_cm"] + 12 * (frame["sex"] == "F")


def deurenberg(frame: pd.DataFrame) -> pd.Series:
    """Deurenberg 1991, à partir de l'IMC : 1,2 × IMC + 0,23 × âge − 10,8 × homme − 5,4."""
    bmi = frame["weight_kg"] / (frame["height_cm"] / 100) ** 2
    return 1.2 * bmi + 0.23 * frame["age"] - 10.8 * (frame["sex"] == "M") - 5.4


@dataclass
class BodyFatPrediction:
    body_fat_pct: float
    low: float
    high: float
    rfm_pct: float
    model_version: str


class BodyFatModel:
    def __init__(self, pipeline, card: dict):
        self.pipeline = pipeline
        self.card = card
        self.version = card["version"]
        self.interval = card["interval_90"]

    @classmethod
    def load(cls, directory: Path = MODEL_DIR) -> "BodyFatModel":
        card = json.loads((directory / "bodyfat_card.json").read_text(encoding="utf-8"))
        return cls(joblib.load(directory / "bodyfat.joblib"), card)

    def predict(self, **inputs) -> BodyFatPrediction:
        frame = pd.DataFrame([inputs], columns=INPUTS)
        value = float(np.clip(self.pipeline.predict(frame)[0], 3, 65))
        return BodyFatPrediction(
            body_fat_pct=round(value, 1),
            low=round(max(3.0, value - self.interval), 1),
            high=round(min(65.0, value + self.interval), 1),
            rfm_pct=round(float(rfm(frame).iloc[0]), 1),
            model_version=self.version,
        )
