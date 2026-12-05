"""Tests des règles de nettoyage du pipeline (C3) sur de petits jeux construits à la main."""
import math

import pandas as pd
import pytest

from pipeline.build_datasets import build_bodyfat, build_foods, build_guidelines, parse_ciqual_value, split_topics
from pipeline.extract_ciqual import select_columns
from pipeline.scrape_guidelines import split_passages


@pytest.mark.parametrize("raw, expected", [
    ("12,5", 12.5), ("traces", 0.0), ("< 0,5", 0.25), ("<\n0,2", 0.1), ("350", 350.0)])
def test_parse_ciqual_value(raw, expected):
    assert parse_ciqual_value(raw) == pytest.approx(expected)


@pytest.mark.parametrize("raw", ["-", "", None, float("nan")])
def test_parse_ciqual_value_missing(raw):
    assert math.isnan(parse_ciqual_value(raw))


def _nhanes_row(**overrides):
    row = {"SEQN": 1.0, "RIAGENDR": 2.0, "RIDAGEYR": 35.0, "RIDRETH3": 3.0, "BMXWT": 70.0, "BMXHT": 165.0,
           "BMXBMI": 25.7, "BMXWAIST": 85.0, "DXAEXSTS": 1.0, "DXDTOPF": 33.0, "cycle": "2017-2018"}
    return {**row, **overrides}


def test_build_bodyfat_rejects_and_counts():
    raw = pd.DataFrame([
        _nhanes_row(),
        _nhanes_row(SEQN=1.0),                 # doublon
        _nhanes_row(SEQN=2.0, DXAEXSTS=2.0),   # scan incomplet
        _nhanes_row(SEQN=3.0, RIDAGEYR=12.0),  # mineur
        _nhanes_row(SEQN=4.0, BMXWAIST=None),  # mesure manquante
        _nhanes_row(SEQN=5.0, RIAGENDR=1.0),   # homme valide
    ])
    report = {}
    clean = build_bodyfat(raw, report)
    assert list(clean["participant_id"]) == [1, 5]
    assert list(clean["sex"]) == ["F", "M"]
    assert report["doublon_participant"] == 1
    assert report["scan_dxa_incomplet"] == 1
    assert report["hors_adultes_18_59"] == 1
    assert report["mesure_manquante"] == 1
    assert report["lignes_finales"] == 2


def test_build_foods_normalizes_and_filters():
    ciqual = pd.DataFrame([{"ciqual_code": "13000", "name": "Pomme,\ncrue", "group": "fruits,\nlégumes",
                            "kcal": "53,6", "protein_g": "0,25", "carbs_g": "11,6", "fat_g": "< 0,5",
                            "sugars_g": "9,35", "fiber_g": "2,4", "sat_fat_g": "traces", "salt_g": "-"}])
    off = pd.DataFrame([
        {"code": "301", "name": "Biscuit", "brands": "X", "food_group": "en:biscuits-and-cakes",
         "nutriscore_grade": "d", "kcal": 480, "protein_g": 6, "carbs_g": 65, "fat_g": 21, "sugars_g": 30,
         "fiber_g": 2, "sat_fat_g": 10, "salt_g": 0.6},
        {"code": "302", "name": "Erreur de saisie", "brands": None, "food_group": None, "nutriscore_grade": None,
         "kcal": 5, "protein_g": 6, "carbs_g": 65, "fat_g": 21, "sugars_g": 30,
         "fiber_g": 2, "sat_fat_g": 10, "salt_g": 0.6},          # énergie incohérente
        {"code": "303", "name": "Sucres > glucides", "brands": None, "food_group": None,
         "nutriscore_grade": "unknown", "kcal": 100, "protein_g": 0, "carbs_g": 10, "fat_g": 0,
         "sugars_g": 40, "fiber_g": 0, "sat_fat_g": 0, "salt_g": 0},
        {"code": "304", "name": "Unknown Product", "brands": None, "food_group": None, "nutriscore_grade": None,
         "kcal": 590, "protein_g": None, "carbs_g": None, "fat_g": None, "sugars_g": None,
         "fiber_g": None, "sat_fat_g": None, "salt_g": None},     # nom générique
    ])
    report = {}
    foods = build_foods(ciqual, off, report)
    assert list(foods["source_id"]) == ["13000", "301"]
    apple = foods.iloc[0]
    assert apple["name"] == "Pomme, crue" and apple["fat_g"] == 0.25 and apple["sat_fat_g"] == 0
    assert foods.iloc[1]["group"] == "biscuits and cakes" and foods.iloc[1]["nutriscore"] == "D"
    assert report["energie_incoherente_atwater_off"] == 1
    assert report["sucres_sup_glucides"] == 1
    assert report["nom_generique"] == 1


def test_build_guidelines_keeps_recommendation_sections():
    long_text = "Manger au moins cinq fruits et légumes par jour. " * 6
    raw = {"passages": [
        {"section": "1 HISTORIQUE", "page": 4, "text": long_text, "source": "SPF", "title": "T", "url": "u"},
        {"section": "5 FORMULATIONS FINALES", "page": 33, "text": long_text, "source": "SPF", "title": "T", "url": "u"},
        {"section": "5 FORMULATIONS FINALES", "page": 34, "text": "trop court", "source": "SPF", "title": "T", "url": "u"},
    ]}
    report = {}
    kept = build_guidelines(raw, report)
    assert [p["id"] for p in kept] == ["spf-001"] and kept[0]["page"] == 33


def test_split_topics_on_arrows():
    fish = "Le poisson Recommandation principale : deux fois par semaine du poisson, dont un poisson gras. " * 2
    starch = "Les féculents Recommandation principale : au moins un féculent complet par jour, pain, riz ou pâtes. " * 2
    head, pieces = split_topics(f"fin du groupe précédent. → {fish} → {starch} → fin")
    assert head == "fin du groupe précédent." and pieces == [fish.strip(), f"{starch.strip()} fin"]
    assert split_topics(fish) == ("", [fish.strip()])


def test_split_passages_tracks_sections():
    pages = ["5.1 Les fruits et légumes\nAu moins 5 par jour.\n", "Suite du texte."]
    passages = split_passages(pages)
    assert passages[0]["section"] == "5.1 Les fruits et légumes"
    assert "Au moins 5 par jour" in passages[0]["text"]


def test_select_columns_matches_multiline_headers():
    headers = {"alim_code": ["1"], "alim_nom_fr": ["Pomme"], "alim_grp_nom_fr": ["fruits"],
               "Energie,\nRèglement\nUE N°\n1169\n2011 (kcal\n100 g)": ["52"],
               "Protéines,\nN x\nfacteur de\nJones (g\n100 g)": ["0,3"], "Glucides\n(g\n100 g)": ["11"],
               "Lipides\n(g\n100 g)": ["0,2"], "Sucres\n(g\n100 g)": ["9"],
               "Fibres\nalimentaires\n(g\n100 g)": ["2"], "AG\nsaturés\n(g\n100 g)": ["0"],
               "Sel\nchlorure\nde\nsodium\n(g\n100 g)": ["0"], "Autre": ["x"]}
    frame = select_columns(pd.DataFrame(headers))
    assert list(frame.columns)[:4] == ["ciqual_code", "name", "group", "kcal"]
    assert frame.loc[0, "kcal"] == "52"
