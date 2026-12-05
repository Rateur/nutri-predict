"""Agrégation, nettoyage et normalisation (C3).

Transforme les extractions brutes de data/raw en trois jeux propres et versionnés :

* data/processed/bodyfat.parquet     — NHANES : un adulte par ligne, mesures + % de masse grasse DXA
* data/processed/foods.parquet       — Ciqual + Open Food Facts : un schéma unique pour 100 g
* data/processed/guidelines.json     — passages des recommandations officielles pour le chatbot

Chaque règle de rejet est comptée dans data/processed/quality_report.json, pour pouvoir
justifier ce qui a été écarté et pourquoi.

Lancement : python -m pipeline.build_datasets
"""
import json
import re
import sys

import numpy as np
import pandas as pd

from pipeline.common import PROCESSED, RAW, get_logger

log = get_logger("build_datasets")

NUTRIENTS = ["kcal", "protein_g", "carbs_g", "fat_g", "sugars_g", "fiber_g", "sat_fat_g", "salt_g"]
FOOD_COLUMNS = ["source", "source_id", "name", "brand", "group", *NUTRIENTS, "nutriscore"]
GENERIC_NAMES = {"unknown product", "produit inconnu", "unknown", "inconnu", "test"}
ETHNICITY = {1: "Mexicain-Américain", 2: "Autre hispanique", 3: "Blanc non hispanique",
             4: "Noir non hispanique", 6: "Asiatique non hispanique", 7: "Autre / multiple"}


def _apply_rules(frame: pd.DataFrame, rules: dict[str, pd.Series], report: dict) -> pd.DataFrame:
    """Applique des règles de rejet nommées et compte les lignes écartées par chacune."""
    keep = pd.Series(True, index=frame.index)
    for name, valid in rules.items():
        rejected = keep & ~valid.fillna(False)
        report[name] = int(rejected.sum())
        keep &= valid.fillna(False)
    return frame[keep]


# --------------------------------------------------------------------------- NHANES

def build_bodyfat(raw: pd.DataFrame, report: dict) -> pd.DataFrame:
    frame = raw.rename(columns={
        "SEQN": "participant_id", "RIDAGEYR": "age", "BMXWT": "weight_kg", "BMXHT": "height_cm",
        "BMXBMI": "bmi", "BMXWAIST": "waist_cm", "DXDTOPF": "body_fat_pct"})
    frame["sex"] = frame["RIAGENDR"].map({1: "M", 2: "F"})
    frame["ethnicity"] = frame["RIDRETH3"].map(ETHNICITY)
    report["lignes_brutes"] = len(frame)
    frame = _apply_rules(frame, {
        "doublon_participant": ~frame.duplicated("participant_id"),
        "scan_dxa_incomplet": frame["DXAEXSTS"] == 1,
        "hors_adultes_18_59": frame["age"].between(18, 59),
        "mesure_manquante": frame[["weight_kg", "height_cm", "waist_cm", "body_fat_pct", "sex"]].notna().all(axis=1),
        "taille_implausible": frame["height_cm"].between(130, 210),
        "poids_implausible": frame["weight_kg"].between(30, 250),
        "tour_de_taille_implausible": frame["waist_cm"].between(50, 180),
        "masse_grasse_implausible": frame["body_fat_pct"].between(3, 65),
    }, report)
    frame = frame.assign(participant_id=frame["participant_id"].astype(int), age=frame["age"].astype(int),
                         bmi=(frame["weight_kg"] / (frame["height_cm"] / 100) ** 2).round(2))
    report["lignes_finales"] = len(frame)
    return frame[["participant_id", "cycle", "sex", "age", "weight_kg", "height_cm", "bmi",
                  "waist_cm", "body_fat_pct", "ethnicity"]].reset_index(drop=True)


# --------------------------------------------------------------------------- Aliments

def parse_ciqual_value(value) -> float:
    """Valeurs Ciqual : « 12,5 », « traces », « - » (non mesuré), « < 0,5 » (sous la limite)."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return np.nan
    text = re.sub(r"\s+", " ", str(value)).strip().replace(",", ".")
    if text in {"", "-"}:
        return np.nan
    if text == "traces":
        return 0.0
    if text.startswith("<"):  # convention : moitié de la limite de quantification
        return float(text[1:].strip()) / 2
    return float(text)


def _clean_label(text) -> str | None:
    if text is None or (isinstance(text, float) and np.isnan(text)):
        return None
    cleaned = re.sub(r"\s+", " ", str(text)).strip()
    return cleaned or None


def normalize_ciqual(raw: pd.DataFrame) -> pd.DataFrame:
    frame = raw.copy()
    for column in NUTRIENTS:
        frame[column] = frame[column].map(parse_ciqual_value)
    return pd.DataFrame({
        "source": "ciqual", "source_id": frame["ciqual_code"].astype(str).str.strip(),
        "name": frame["name"].map(_clean_label), "brand": None,
        "group": frame["group"].map(_clean_label).fillna("aliments moyens"),
        **{c: frame[c] for c in NUTRIENTS}, "nutriscore": None})


def normalize_off(raw: pd.DataFrame) -> pd.DataFrame:
    group = raw["food_group"].fillna("").str.replace(r"^en:", "", regex=True).str.replace("-", " ")
    nutriscore = raw["nutriscore_grade"].where(raw["nutriscore_grade"].isin(list("abcde")))
    return pd.DataFrame({
        "source": "off", "source_id": raw["code"].astype(str).str.strip(),
        "name": raw["name"].map(_clean_label), "brand": raw["brands"].map(_clean_label),
        "group": group.replace("", "non classé"),
        **{c: pd.to_numeric(raw[c], errors="coerce") for c in NUTRIENTS},
        "nutriscore": nutriscore.str.upper()})


def build_foods(ciqual: pd.DataFrame, off: pd.DataFrame, report: dict) -> pd.DataFrame:
    frame = pd.concat([normalize_ciqual(ciqual), normalize_off(off)], ignore_index=True)
    report["lignes_brutes"] = len(frame)
    macros = frame[["protein_g", "carbs_g", "fat_g", "fiber_g"]].fillna(0).sum(axis=1)
    atwater = 4 * frame["protein_g"] + 4 * frame["carbs_g"] + 9 * frame["fat_g"] + 2 * frame["fiber_g"].fillna(0)
    atwater_ok = (atwater - frame["kcal"]).abs() <= np.maximum(40, 0.25 * frame["kcal"])
    frame = _apply_rules(frame, {
        "doublon_identifiant": ~frame.duplicated(["source", "source_id"]),
        "nom_manquant": frame["name"].notna(),
        "nom_generique": ~frame["name"].fillna("").str.lower().isin(GENERIC_NAMES) & (frame["name"].str.len() > 2),
        "energie_manquante": frame["kcal"].notna(),
        "macronutriments_manquants": frame[["protein_g", "carbs_g", "fat_g"]].notna().all(axis=1),
        "energie_hors_bornes_0_900": frame["kcal"].between(0, 900),
        "nutriment_negatif_ou_sup_100g": frame[NUTRIENTS[1:]].apply(lambda c: c.isna() | c.between(0, 100)).all(axis=1),
        "somme_macros_sup_105g": macros <= 105,
        "sucres_sup_glucides": frame["sugars_g"].isna() | frame["carbs_g"].isna() | (frame["sugars_g"] <= frame["carbs_g"] + 0.5),
        "satures_sup_lipides": frame["sat_fat_g"].isna() | frame["fat_g"].isna() | (frame["sat_fat_g"] <= frame["fat_g"] + 0.5),
        # Contrôle de cohérence d'Atwater (4/4/9/2 kcal par g) sur les seules saisies collaboratives OFF :
        # Ciqual est la référence (et contient de l'alcool, que la formule ignore).
        "energie_incoherente_atwater_off": (frame["source"] == "ciqual") | atwater.isna() | atwater_ok,
    }, report)
    frame = frame.assign(**{c: frame[c].round(2) for c in NUTRIENTS})
    report["lignes_finales"] = len(frame)
    report["par_source"] = frame["source"].value_counts().to_dict()
    return frame[FOOD_COLUMNS].reset_index(drop=True)


# --------------------------------------------------------------------------- Recommandations

def split_topics(text: str, min_chars: int = 120) -> tuple[str, list[str]]:
    """Le document annonce chaque groupe d'aliments par « → » (« → Le poisson Recommandation principale… ») :
    un passage par groupe donne une recherche bien plus précise qu'un bloc mélangeant poisson et féculents.

    Retourne (début, morceaux). `début` est le texte placé avant la première flèche quand il est trop court pour
    être un passage : c'est la fin du groupe de la page précédente, à recoller au passage précédent.
    """
    parts = [p.strip() for p in text.split("→")]
    head = ""
    if len(parts) > 1 and len(parts[0]) < min_chars:
        head, parts = parts[0], parts[1:]
    pieces, carry = [], ""
    for piece in parts:
        piece = f"{carry} {piece}".strip() if carry else piece
        if len(piece) < min_chars:
            carry = piece
            continue
        pieces.append(piece)
        carry = ""
    if carry:
        pieces[-1:] = [f"{pieces[-1]} {carry}"] if pieces else [carry]
    return head, pieces


def build_guidelines(raw: dict, report: dict) -> list[dict]:
    """Garde les sections qui portent les recommandations (3 à 5), pas l'historique ni la méthode."""
    passages = []
    for passage in raw["passages"]:
        text = re.sub(r"\s+", " ", passage["text"]).replace("’", "'").strip()
        text = re.sub(r"(\w)- (\w)", r"\1\2", text)  # césures de fin de ligne du PDF
        if passage["section"][:1] not in {"3", "4", "5"} or len(text) < 200:
            continue
        head, pieces = split_topics(text)
        if head:
            if passages and passages[-1]["section"] == passage["section"]:
                passages[-1]["text"] += f" {head}"
            else:
                pieces[0] = f"{head} {pieces[0]}" if pieces else head
        for piece in pieces:
            passages.append({"id": f"spf-{len(passages) + 1:03d}", "section": passage["section"],
                             "page": passage["page"], "text": piece, "source": passage["source"],
                             "title": passage["title"], "url": passage["url"]})
    report["passages_bruts"] = len(raw["passages"])
    report["passages_gardes"] = len(passages)
    return passages


def main() -> int:
    report = {"bodyfat": {}, "foods": {}, "guidelines": {}}
    try:
        bodyfat = build_bodyfat(pd.read_parquet(RAW / "nhanes_merged.parquet"), report["bodyfat"])
        foods = build_foods(pd.read_parquet(RAW / "ciqual.parquet"), pd.read_parquet(RAW / "off_france.parquet"),
                            report["foods"])
        guidelines = build_guidelines(json.loads((RAW / "guidelines_raw.json").read_text(encoding="utf-8")),
                                      report["guidelines"])
    except FileNotFoundError as exc:
        log.error("extraction manquante, lancer d'abord les scripts extract_* : %s", exc)
        return 1
    PROCESSED.mkdir(parents=True, exist_ok=True)
    bodyfat.to_parquet(PROCESSED / "bodyfat.parquet", index=False)
    foods.to_parquet(PROCESSED / "foods.parquet", index=False)
    (PROCESSED / "guidelines.json").write_text(json.dumps(guidelines, ensure_ascii=False, indent=1), encoding="utf-8")
    (PROCESSED / "quality_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("bodyfat %d lignes, foods %d lignes, guidelines %d passages",
             len(bodyfat), len(foods), len(guidelines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
