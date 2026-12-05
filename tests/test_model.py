"""Tests du modèle de % de masse grasse (C12) : données, variables, qualité, comportement attendu."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from app.bodyfat import INPUTS, BodyFatModel, deurenberg, make_features, rfm

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed" / "bodyfat.parquet"


@pytest.fixture(scope="module")
def data() -> pd.DataFrame:
    return pd.read_parquet(DATA)


@pytest.fixture(scope="module")
def model() -> BodyFatModel:
    return BodyFatModel.load()


# --- Validation des données d'entraînement -----------------------------------------------------

def test_data_schema_and_completeness(data):
    expected = {"participant_id", "cycle", "sex", "age", "weight_kg", "height_cm", "bmi", "waist_cm", "body_fat_pct"}
    assert expected <= set(data.columns)
    assert data[list(expected)].notna().all().all()
    assert data["participant_id"].is_unique


def test_data_ranges(data):
    assert data["age"].between(18, 59).all()
    assert data["body_fat_pct"].between(3, 65).all()
    assert set(data["sex"]) == {"F", "M"}
    assert set(data["cycle"]) == {"2011-2012", "2013-2014", "2015-2016", "2017-2018"}
    assert len(data) > 10_000


# --- Variables et formules de référence ---------------------------------------------------------

PERSON = pd.DataFrame([{"sex": "F", "age": 30, "weight_kg": 60.0, "height_cm": 165.0, "waist_cm": 75.0}])


def test_make_features():
    features = make_features(PERSON)
    assert features.shape == (1, 7)
    assert features[0, 0] == 1.0                                  # femme
    assert features[0, 5] == pytest.approx(60 / 1.65 ** 2)        # IMC
    assert features[0, 6] == pytest.approx(165 / 75)              # taille / tour de taille


def test_reference_formulas():
    assert rfm(PERSON).iloc[0] == pytest.approx(64 - 20 * 165 / 75 + 12)
    assert deurenberg(PERSON).iloc[0] == pytest.approx(1.2 * 60 / 1.65 ** 2 + 0.23 * 30 - 5.4)


# --- Qualité sur le test temporel 2017-2018 (jamais vu à l'entraînement) -----------------------

def test_model_beats_rfm_on_holdout(data, model):
    test = data[data["cycle"] == "2017-2018"]
    pred = model.pipeline.predict(test[INPUTS])
    mae_model = np.abs(pred - test["body_fat_pct"]).mean()
    mae_rfm = np.abs(rfm(test) - test["body_fat_pct"]).mean()
    assert mae_model < mae_rfm, f"le modèle ({mae_model:.2f}) doit battre RFM ({mae_rfm:.2f})"
    assert mae_model < 3.0
    r2 = 1 - ((pred - test["body_fat_pct"]) ** 2).sum() / ((test["body_fat_pct"] - test["body_fat_pct"].mean()) ** 2).sum()
    assert r2 > 0.75


def test_prediction_interval_coverage(data, model):
    test = data[data["cycle"] == "2017-2018"]
    pred = model.pipeline.predict(test[INPUTS])
    coverage = (np.abs(pred - test["body_fat_pct"]) <= model.interval).mean()
    assert 0.85 <= coverage <= 0.95


def test_card_matches_artifact(data, model):
    test = data[data["cycle"] == "2017-2018"]
    pred = model.pipeline.predict(test[INPUTS])
    assert np.abs(pred - test["body_fat_pct"]).mean() == pytest.approx(model.card["test"]["modele"]["mae"], abs=1e-6)


# --- Comportement attendu (tests directionnels) -------------------------------------------------

def test_waist_increases_body_fat(model):
    base = dict(sex="M", age=40, weight_kg=80.0, height_cm=178.0)
    slim, round_ = model.predict(**base, waist_cm=80.0), model.predict(**base, waist_cm=105.0)
    assert round_.body_fat_pct > slim.body_fat_pct + 3


def test_women_have_higher_body_fat_at_same_measurements(model):
    measures = dict(age=35, weight_kg=70.0, height_cm=170.0, waist_cm=85.0)
    assert model.predict(sex="F", **measures).body_fat_pct > model.predict(sex="M", **measures).body_fat_pct


def test_prediction_output(model):
    result = model.predict(sex="F", age=30, weight_kg=60.0, height_cm=165.0, waist_cm=75.0)
    assert result.low < result.body_fat_pct < result.high
    assert 15 < result.body_fat_pct < 40
    assert result.model_version.startswith("bodyfat-")
