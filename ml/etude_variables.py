"""Étude des variables candidates du modèle de masse grasse (C12) : chaque variable doit prouver son utilité.

Question : faut-il ajouter au modèle des antécédents médicaux (diabète déclaré, NHANES DIQ010) ou l'origine ?
Méthode : même gradient boosting que le modèle livré, même validation croisée 5 plis sur l'entraînement
(2011-2016), puis contrôle sur le test 2017-2018. Une variable n'entre que si elle fait baisser l'erreur
de façon nette (> 0,05 point) : sinon, on ne la demande pas à l'utilisateur (minimisation RGPD).

Lancement : python -m ml.etude_variables   (résultats : docs/etude-variables.json)
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error
from sklearn.model_selection import KFold, cross_val_score

from app.bodyfat import make_features
from pipeline.common import RAW, download

ROOT = Path(__file__).resolve().parents[1]
CYCLES = {"2011-2012": ("2011", "G"), "2013-2014": ("2013", "H"), "2015-2016": ("2015", "I"), "2017-2018": ("2017", "J")}
URL = "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/{year}/DataFiles/DIQ_{suffix}.xpt"
MIN_GAIN = 0.05


def diabetes() -> pd.DataFrame:
    frames = []
    for year, suffix in CYCLES.values():
        path = download(URL.format(year=year, suffix=suffix), RAW / "nhanes" / f"DIQ_{suffix}.xpt")
        frames.append(pd.read_sas(path, format="xport")[["SEQN", "DIQ010"]])
    data = pd.concat(frames)
    # 1 = oui, 3 = « limite » (prédiabète) : comptés comme antécédent ; 2 = non ; autres = inconnu
    data["diabete"] = data["DIQ010"].map({1: 1.0, 3: 1.0, 2: 0.0})
    return data.rename(columns={"SEQN": "participant_id"})[["participant_id", "diabete"]]


def features(frame: pd.DataFrame, extra: list[str]) -> np.ndarray:
    base = make_features(frame)
    columns = [base]
    if "diabete" in extra:
        columns.append(frame[["diabete"]].to_numpy())
    if "origine" in extra:
        columns.append(pd.get_dummies(frame["ethnicity"]).to_numpy(dtype=float))
    return np.column_stack(columns)


def main() -> int:
    card = json.loads((ROOT / "models" / "bodyfat_card.json").read_text(encoding="utf-8"))
    params = card["parametres"]
    data = pd.read_parquet(ROOT / "data" / "processed" / "bodyfat.parquet")
    data["participant_id"] = data["participant_id"].astype(float)
    data = data.merge(diabetes(), on="participant_id", how="left").dropna(subset=["diabete"])
    train, test = data[data["cycle"] != "2017-2018"], data[data["cycle"] == "2017-2018"]
    cv = KFold(5, shuffle=True, random_state=42)
    results = {"n_entrainement": len(train), "n_test": len(test),
               "part_diabete": round(float(data["diabete"].mean()), 3), "variantes": {}}
    for name, extra in {"variables actuelles": [], "+ diabète": ["diabete"], "+ origine": ["origine"]}.items():
        model = HistGradientBoostingRegressor(random_state=42, **params)
        folds = cross_val_score(model, features(train, extra), train["body_fat_pct"], cv=cv, n_jobs=-1,
                                scoring="neg_mean_absolute_error")
        model.fit(features(train, extra), train["body_fat_pct"])
        results["variantes"][name] = {
            "mae_validation_croisee": round(-float(folds.mean()), 3),
            "mae_test": round(float(mean_absolute_error(test["body_fat_pct"], model.predict(features(test, extra)))), 3)}
        print(f"{name:20s} {results['variantes'][name]}")
    base = results["variantes"]["variables actuelles"]["mae_validation_croisee"]
    for name, scores in results["variantes"].items():
        gain = base - scores["mae_validation_croisee"]
        scores["gain_vs_actuel"] = round(gain, 3)
        scores["retenue"] = name == "variables actuelles" or gain > MIN_GAIN
    (ROOT / "docs" / "etude-variables.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
