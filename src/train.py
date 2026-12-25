"""Entraînement des deux versions du modèle de scoring crédit.

v1 : régression logistique (interprétable, baseline)
v2 : forêt aléatoire (modèle plus riche)

Le script écrit dans ``--out`` :
  * model_v1.pkl, model_v2.pkl  -> pipelines scikit-learn complets
  * metrics.json                -> métriques de chaque version

Exemple :
  python train.py --data /data/german.data --out /models
"""
from __future__ import annotations

import argparse
import json
import os
import pickle
from datetime import datetime, timezone

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from features import CATEGORICAL_COLUMNS, COLUMNS, NUMERIC_COLUMNS

ALGORITHMS = {
    "v1": "LogisticRegression",
    "v2": "RandomForestClassifier",
}


def build_pipeline(version: str) -> Pipeline:
    """Prétraitement commun + classifieur propre à la version."""
    preprocessor = ColumnTransformer(
        [
            ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_COLUMNS),
            ("num", StandardScaler(), NUMERIC_COLUMNS),
        ]
    )
    if version == "v1":
        classifier = LogisticRegression(max_iter=5000, random_state=42)
    else:
        classifier = RandomForestClassifier(
            n_estimators=300,
            min_samples_leaf=3,
            random_state=42,
            n_jobs=-1,
        )
    return Pipeline([("pre", preprocessor), ("clf", classifier)])


def load_dataset(path: str) -> tuple[pd.DataFrame, pd.Series]:
    df = pd.read_csv(path, sep=r"\s+", header=None, names=COLUMNS + ["target"])
    # cible : 1 = bon payeur (accord), 2 = mauvais payeur (refus)
    y = (df["target"] == 1).astype(int)
    return df[COLUMNS], y


def evaluate_version(
    pipeline: Pipeline,
    version: str,
    x_train: pd.DataFrame,
    x_test: pd.DataFrame,
    y_train: pd.Series,
    y_test: pd.Series,
    threshold: float,
) -> dict:
    proba_test = pipeline.predict_proba(x_test)[:, 1]
    risk_test = 1.0 - proba_test
    pred_test = (risk_test < threshold).astype(int)

    proba_train = pipeline.predict_proba(x_train)[:, 1]
    risk_train = 1.0 - proba_train
    refusal_train = float((risk_train >= threshold).mean())
    refusal_test = float((risk_test >= threshold).mean())

    return {
        "version": version,
        "algorithm": ALGORITHMS[version],
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "threshold": threshold,
        "accuracy": round(float(accuracy_score(y_test, pred_test)), 4),
        "precision": round(float(precision_score(y_test, pred_test)), 4),
        "recall": round(float(recall_score(y_test, pred_test)), 4),
        "f1": round(float(f1_score(y_test, pred_test)), 4),
        "roc_auc": round(float(roc_auc_score(y_test, proba_test)), 4),
        "refusal_rate_training": round(refusal_train, 4),
        "refusal_rate_test": round(refusal_test, 4),
        "train_size": int(len(x_train)),
        "test_size": int(len(x_test)),
        "n_features": len(COLUMNS),
        "dataset": "statlog-german-credit",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", default="/data/german.data", help="fichier german.data")
    parser.add_argument("--out", default="/models", help="répertoire de sortie")
    parser.add_argument("--threshold", type=float, default=0.5, help="seuil de risque")
    args = parser.parse_args(argv)

    x, y = load_dataset(args.data)
    x_train, x_test, y_train, y_test = train_test_split(
        x, y, test_size=0.2, random_state=42, stratify=y
    )
    print(f"Données : {len(x)} dossiers, {len(x_train)} train / {len(x_test)} test")

    os.makedirs(args.out, exist_ok=True)
    metrics = {}
    for version in ("v1", "v2"):
        print(f"Entraînement de {version} ({ALGORITHMS[version]})...")
        pipeline = build_pipeline(version)
        pipeline.fit(x_train, y_train)
        model_path = os.path.join(args.out, f"model_{version}.pkl")
        with open(model_path, "wb") as handle:
            pickle.dump(pipeline, handle, protocol=pickle.HIGHEST_PROTOCOL)
        metrics[version] = evaluate_version(
            pipeline, version, x_train, x_test, y_train, y_test, args.threshold
        )
        print(f"  -> {model_path}  AUC={metrics[version]['roc_auc']}")

    metrics_path = os.path.join(args.out, "metrics.json")
    with open(metrics_path, "w", encoding="utf-8") as handle:
        json.dump(metrics, handle, indent=2, ensure_ascii=False)
    print(f"Métriques écrites dans {metrics_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
