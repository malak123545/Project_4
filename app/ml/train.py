"""Entraînement du modèle final d'attrition et sauvegarde de l'artefact utilisé par l'API.

Usage : python -m app.ml.train [chemin_de_sortie]
"""

import sys
from pathlib import Path

import joblib
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, f1_score, precision_recall_curve, precision_score, recall_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from app.config import get_settings
from app.ml.features import load_raw_dataset, prepare_training_data

MODEL_VERSION = "1.0.0"
RANDOM_STATE = 42


def build_pipeline():
    """Régression logistique pondérée, avec les hyperparamètres retenus par la GridSearch du notebook (C = 0,01, soit alpha = 1 / C)."""
    return make_pipeline(
        StandardScaler(),
        LogisticRegression(
            alpha=1 / 0.01,
            l1_ratio=0,
            class_weight="balanced",
            solver="saga",
            max_iter=5000,
            random_state=RANDOM_STATE,
        ),
    )


def choose_threshold(pipeline, X_train, y_train):
    """Renvoie le seuil qui maximise le F1-score sur des probabilités obtenues en validation croisée."""
    cross_validation = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    probabilities = cross_val_predict(pipeline, X_train, y_train, cv=cross_validation, method="predict_proba")[:, 1]

    precisions, recalls, thresholds = precision_recall_curve(y_train, probabilities)
    curves = pd.DataFrame({"seuil": thresholds, "precision": precisions[:-1], "rappel": recalls[:-1]})
    curves["f1"] = 2 * curves["precision"] * curves["rappel"] / (curves["precision"] + curves["rappel"] + 1e-12)
    return float(curves.loc[curves["f1"].idxmax(), "seuil"])


def evaluate(pipeline, threshold, X_test, y_test):
    probabilities = pipeline.predict_proba(X_test)[:, 1]
    predictions = (probabilities >= threshold).astype(int)
    return {
        "precision": float(precision_score(y_test, predictions)),
        "recall": float(recall_score(y_test, predictions)),
        "f1": float(f1_score(y_test, predictions)),
        "average_precision": float(average_precision_score(y_test, probabilities)),
    }


def train_model(raw_dir=None):
    """Entraîne le modèle sur 80 % des données (découpage stratifié) et l'évalue sur les 20 % restants."""
    raw_dataset = load_raw_dataset() if raw_dir is None else load_raw_dataset(raw_dir)
    X, y = prepare_training_data(raw_dataset)
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, stratify=y, random_state=RANDOM_STATE)

    pipeline = build_pipeline()
    threshold = choose_threshold(pipeline, X_train, y_train)
    pipeline.fit(X_train, y_train)

    return {
        "pipeline": pipeline,
        "threshold": threshold,
        "feature_columns": list(X.columns),
        "model_version": MODEL_VERSION,
        "metrics": evaluate(pipeline, threshold, X_test, y_test),
        "test_positive_rate": float(y_test.mean()),
    }


def save_artifact(artifact, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, path)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    path = Path(argv[0]) if argv else get_settings().model_path
    artifact = train_model()
    save_artifact(artifact, path)
    print(f"Modèle {artifact['model_version']} enregistré dans {path}")
    print(f"Seuil de décision : {artifact['threshold']:.3f}")
    for name, value in artifact["metrics"].items():
        print(f"{name} (test) : {value:.3f}")


if __name__ == "__main__":
    main()
