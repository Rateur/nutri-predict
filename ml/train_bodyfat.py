"""Entraînement, évaluation et livraison du modèle de % de masse grasse (C12, C13).

Données : data/processed/bodyfat.parquet (NHANES, % de masse grasse mesuré par DXA).
Découpage temporel : entraînement 2011-2016, test 2017-2018 (jamais vu pendant la sélection).
Références à battre : formules publiées RFM (Woolcott 2018) et Deurenberg (1991).

Étapes :
1. Sélection par validation croisée 5 plis sur l'entraînement (régression linéaire, gradient boosting).
2. Intervalle de prédiction à 90 % : quantile 90 % des erreurs hors pli de la validation croisée (méthode « CV »
   au sens de MAPIE : pas de garantie théorique, couverture mesurée sur le test).
3. Évaluation sur le test : MAE, RMSE, R², biais, Bland-Altman, erreur par sous-groupe (équité).
4. Barrière qualité : le modèle n'est livré que s'il bat RFM sur le test (code retour 1 sinon).
5. Suivi MLflow (paramètres, métriques, figures, modèle enregistré dans le registre).
6. Livraison : models/bodyfat.joblib + models/bodyfat_card.json (fiche du modèle).

Lancement : python -m ml.train_bodyfat
"""
import argparse
import hashlib
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

import joblib
import matplotlib
import mlflow
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GridSearchCV, KFold, cross_val_predict, cross_validate
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

from app.bodyfat import INPUTS, deurenberg, make_features, rfm

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402  (après le choix du moteur sans écran)

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed" / "bodyfat.parquet"
MODEL_DIR = ROOT / "models"
FIG_DIR = ROOT / "docs" / "figures"
TEST_CYCLE = "2017-2018"
CV = KFold(n_splits=5, shuffle=True, random_state=42)


def metrics(y_true, y_pred) -> dict:
    error = np.asarray(y_pred) - np.asarray(y_true)
    return {"mae": float(mean_absolute_error(y_true, y_pred)),
            "rmse": float(np.sqrt(mean_squared_error(y_true, y_pred))),
            "r2": float(r2_score(y_true, y_pred)),
            "biais": float(error.mean()),
            "part_erreur_moins_3pts": float((np.abs(error) <= 3).mean())}


def cv_scores(estimator, x, y) -> dict:
    """Moyenne des scores de chaque pli (cross_validate, l'usage conseillé par scikit-learn pour mesurer la généralisation)."""
    folds = cross_validate(estimator, x, y, cv=CV, n_jobs=-1,
                           scoring=("neg_mean_absolute_error", "neg_root_mean_squared_error", "r2"))
    return {"mae": -float(folds["test_neg_mean_absolute_error"].mean()),
            "rmse": -float(folds["test_neg_root_mean_squared_error"].mean()), "r2": float(folds["test_r2"].mean())}


def candidates() -> dict:
    features = FunctionTransformer(make_features)
    boosting = make_pipeline(features, HistGradientBoostingRegressor(random_state=42))
    grid = {"histgradientboostingregressor__learning_rate": [0.03, 0.08],
            "histgradientboostingregressor__max_leaf_nodes": [15, 31],
            "histgradientboostingregressor__max_iter": [300, 600],
            "histgradientboostingregressor__l2_regularization": [0.0, 1.0]}
    return {
        "regression_lineaire": (make_pipeline(features, StandardScaler(), LinearRegression()), None),
        "gradient_boosting": (boosting, grid),
    }


def subgroup_errors(test: pd.DataFrame, predictions: dict) -> pd.DataFrame:
    groups = {
        "sexe": test["sex"],
        "tranche_age": pd.cut(test["age"], [17, 29, 44, 59], labels=["18-29", "30-44", "45-59"]),
        "classe_imc": pd.cut(test["bmi"], [0, 25, 30, 100], labels=["<25", "25-30", ">=30"], right=False),
        "origine": test["ethnicity"],
    }
    rows = []
    for family, labels in groups.items():
        for label in labels.dropna().unique():
            mask = (labels == label).to_numpy()
            row = {"groupe": family, "valeur": str(label), "n": int(mask.sum())}
            for name, pred in predictions.items():
                row[f"mae_{name}"] = round(float(np.abs(pred[mask] - test["body_fat_pct"].to_numpy()[mask]).mean()), 2)
            rows.append(row)
    return pd.DataFrame(rows)


def save_figures(test, model_pred, rfm_pred, fairness, importance) -> list[Path]:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    y = test["body_fat_pct"].to_numpy()
    paths = []

    fig, axes = plt.subplots(1, 2, figsize=(10, 4.5), sharex=True, sharey=True)
    for ax, pred, title in [(axes[0], model_pred, "Modèle NutriPredict"), (axes[1], rfm_pred, "Formule RFM")]:
        ax.scatter(y, pred, s=4, alpha=0.3, color="#2f6f4f")
        ax.plot([5, 60], [5, 60], color="#c0392b", lw=1)
        ax.set_title(f"{title} — MAE {mean_absolute_error(y, pred):.2f} pts")
        ax.set_xlabel("% masse grasse mesuré (DXA)")
    axes[0].set_ylabel("% masse grasse prédit")
    fig.tight_layout()
    paths.append(FIG_DIR / "bodyfat_pred_vs_dxa.png")
    fig.savefig(paths[-1], dpi=150)
    plt.close(fig)

    diff, mean = model_pred - y, (model_pred + y) / 2
    fig, ax = plt.subplots(figsize=(6, 4.5))
    ax.scatter(mean, diff, s=4, alpha=0.3, color="#2f6f4f")
    for level, style in [(diff.mean(), "-"), (diff.mean() + 1.96 * diff.std(), "--"), (diff.mean() - 1.96 * diff.std(), "--")]:
        ax.axhline(level, color="#c0392b", ls=style, lw=1)
    ax.set_xlabel("Moyenne (prédit + mesuré) / 2")
    ax.set_ylabel("Prédit − mesuré (points)")
    ax.set_title("Bland-Altman sur le test 2017-2018")
    fig.tight_layout()
    paths.append(FIG_DIR / "bodyfat_bland_altman.png")
    fig.savefig(paths[-1], dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4.5))
    labels = fairness["groupe"] + " " + fairness["valeur"]
    positions = np.arange(len(fairness))
    ax.barh(positions - 0.2, fairness["mae_modele"], height=0.4, label="Modèle", color="#2f6f4f")
    ax.barh(positions + 0.2, fairness["mae_rfm"], height=0.4, label="RFM", color="#d9a441")
    ax.set_yticks(positions, labels, fontsize=8)
    ax.set_xlabel("Erreur absolue moyenne (points de % masse grasse)")
    ax.set_title("Erreur par sous-groupe (test 2017-2018)")
    ax.legend()
    fig.tight_layout()
    paths.append(FIG_DIR / "bodyfat_equite.png")
    fig.savefig(paths[-1], dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6, 3.5))
    ax.barh(list(importance), list(importance.values()), color="#2f6f4f")
    ax.set_xlabel("Hausse de la MAE quand la variable est mélangée (points)")
    ax.set_title("Importance des variables (permutation)")
    fig.tight_layout()
    paths.append(FIG_DIR / "bodyfat_importance.png")
    fig.savefig(paths[-1], dpi=150)
    plt.close(fig)
    return paths


def reference_stats(train: pd.DataFrame) -> dict:
    """Distribution d'entraînement de chaque entrée : sert au calcul de dérive en production (C11)."""
    stats = {col: {"mean": float(train[col].mean()), "std": float(train[col].std()),
                   "p05": float(train[col].quantile(0.05)), "p95": float(train[col].quantile(0.95))}
             for col in ["age", "weight_kg", "height_cm", "waist_cm"]}
    stats["part_femmes"] = float((train["sex"] == "F").mean())
    return stats


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-mlflow", action="store_true", help="ne pas journaliser dans MLflow")
    args = parser.parse_args()

    data = pd.read_parquet(DATA)
    data_hash = hashlib.sha256(DATA.read_bytes()).hexdigest()
    train, test = data[data["cycle"] != TEST_CYCLE], data[data["cycle"] == TEST_CYCLE]
    x_train, y_train = train[INPUTS], train["body_fat_pct"]
    x_test, y_test = test[INPUTS], test["body_fat_pct"]

    if not args.no_mlflow:
        mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", f"sqlite:///{ROOT / 'mlflow.db'}"))
        mlflow.set_experiment("nutripredict-bodyfat")

    results = {}
    for name, (estimator, grid) in candidates().items():
        if grid:
            search = GridSearchCV(estimator, grid, cv=CV, scoring="neg_mean_absolute_error", n_jobs=-1)
            search.fit(x_train, y_train)
            estimator, params = search.best_estimator_, search.best_params_
        else:
            params = {}
        results[name] = {"estimator": estimator, "params": params, "cv": cv_scores(estimator, x_train, y_train)}
        print(f"{name:22s} MAE validation croisée = {results[name]['cv']['mae']:.3f}")
        if not args.no_mlflow:
            with mlflow.start_run(run_name=f"cv-{name}"):
                mlflow.log_params({k.split("__")[-1]: v for k, v in params.items()} | {"modele": name})
                mlflow.log_metrics({f"cv_{k}": v for k, v in results[name]["cv"].items()})

    best_name = min(results, key=lambda n: results[n]["cv"]["mae"])
    best = results[best_name]
    model = best["estimator"].fit(x_train, y_train)
    oof = cross_val_predict(best["estimator"], x_train, y_train, cv=CV, n_jobs=-1)
    interval = float(np.quantile(np.abs(oof - y_train.to_numpy()), 0.90))

    model_pred = model.predict(x_test)
    rfm_pred, deu_pred = rfm(test).to_numpy(), deurenberg(test).to_numpy()
    test_metrics = {"modele": metrics(y_test, model_pred), "rfm": metrics(y_test, rfm_pred),
                    "deurenberg": metrics(y_test, deu_pred)}
    coverage = float((np.abs(model_pred - y_test.to_numpy()) <= interval).mean())
    diff = model_pred - y_test.to_numpy()
    bland_altman = {"biais": float(diff.mean()), "limite_basse": float(diff.mean() - 1.96 * diff.std()),
                    "limite_haute": float(diff.mean() + 1.96 * diff.std())}
    fairness = subgroup_errors(test, {"modele": model_pred, "rfm": rfm_pred})
    perm = permutation_importance(model, x_test, y_test, scoring="neg_mean_absolute_error",
                                  n_repeats=10, random_state=42)
    importance = dict(sorted(zip(INPUTS, perm.importances_mean.round(3).tolist(), strict=True), key=lambda kv: kv[1]))

    gain = 1 - test_metrics["modele"]["mae"] / test_metrics["rfm"]["mae"]
    print(f"modèle retenu : {best_name} | test MAE {test_metrics['modele']['mae']:.2f} "
          f"vs RFM {test_metrics['rfm']['mae']:.2f} ({gain:.0%} d'erreur en moins) | "
          f"couverture intervalle 90 % : {coverage:.1%}")
    if test_metrics["modele"]["mae"] >= test_metrics["rfm"]["mae"]:
        print("BARRIÈRE QUALITÉ : le modèle ne bat pas la formule RFM, il n'est pas livré.")
        return 1

    figures = save_figures(test, model_pred, rfm_pred, fairness, importance)
    trained_at = datetime.now(UTC)
    card = {
        "version": f"bodyfat-{trained_at:%Y%m%d}-{data_hash[:7]}",
        "modele": best_name, "parametres": {k.split("__")[-1]: v for k, v in best["params"].items()},
        "entrees": INPUTS, "cible": "% de masse grasse mesuré par DXA (NHANES)",
        "donnees": {"fichier": "data/processed/bodyfat.parquet", "sha256": data_hash,
                    "n_entrainement": len(train), "n_test": len(test),
                    "decoupage": f"entraînement 2011-2016, test {TEST_CYCLE}"},
        "validation_croisee": {name: r["cv"] for name, r in results.items()},
        "test": test_metrics, "gain_vs_rfm": gain, "interval_90": interval, "couverture_test": coverage,
        "bland_altman": bland_altman, "importance_permutation": importance,
        "equite": fairness.to_dict(orient="records"), "reference": reference_stats(train),
        "entraine_le": trained_at.isoformat(timespec="seconds"), "scikit_learn": sklearn.__version__,
        "limites": ["Population américaine 18-59 ans : à valider sur une population française.",
                    "Estimation, pas un diagnostic : l'intervalle à 90 % est affiché à l'utilisateur."],
    }
    MODEL_DIR.mkdir(exist_ok=True)
    joblib.dump(model, MODEL_DIR / "bodyfat.joblib")
    (MODEL_DIR / "bodyfat_card.json").write_text(json.dumps(card, ensure_ascii=False, indent=2), encoding="utf-8")

    if not args.no_mlflow:
        with mlflow.start_run(run_name=f"livraison-{best_name}"):
            mlflow.set_tags({"version": card["version"], "donnees_sha256": data_hash})
            mlflow.log_params(card["parametres"] | {"modele": best_name, "n_entrainement": len(train)})
            mlflow.log_metrics({f"test_{k}": v for k, v in test_metrics["modele"].items()}
                               | {"test_mae_rfm": test_metrics["rfm"]["mae"], "gain_vs_rfm": gain,
                                  "couverture_intervalle_90": coverage})
            for path in figures:
                mlflow.log_artifact(str(path), "figures")
            mlflow.log_artifact(str(MODEL_DIR / "bodyfat_card.json"))
            # MLflow sérialise avec skops, qui refuse les types non déclarés : on ne déclare que
            # notre fonction de variables et l'arbre de scikit-learn, produits par ce script.
            mlflow.sklearn.log_model(model, name="model", registered_model_name="nutripredict-bodyfat",
                                     input_example=x_test.head(3),
                                     code_paths=[str(ROOT / "app")],   # le modèle se recharge hors du dépôt
                                     skops_trusted_types=["app.bodyfat.make_features",
                                                          "sklearn.ensemble._hist_gradient_boosting.predictor.TreePredictor"])
    print(f"modèle livré : {card['version']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
