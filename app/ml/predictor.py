"""Chargement du modèle entraîné et calcul des prédictions d'attrition."""

from dataclasses import dataclass
from pathlib import Path

import joblib

from app.ml.features import build_features


@dataclass(frozen=True)
class Prediction:
    probability: float
    prediction: int


class AttritionPredictor:
    def __init__(self, pipeline, threshold, feature_columns, model_version):
        self.pipeline = pipeline
        self.threshold = threshold
        self.feature_columns = feature_columns
        self.model_version = model_version

    @classmethod
    def from_artifact(cls, artifact):
        return cls(
            pipeline=artifact["pipeline"],
            threshold=artifact["threshold"],
            feature_columns=artifact["feature_columns"],
            model_version=artifact["model_version"],
        )

    @classmethod
    def load(cls, path):
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Modèle introuvable : {path}. Lancer « python -m app.ml.train ».")
        return cls.from_artifact(joblib.load(path))

    def predict(self, inputs):
        """Renvoie, pour chaque ligne du DataFrame d'entrées brutes, la probabilité de départ et la classe prédite.

        La classe vaut 1 (départ) quand la probabilité atteint le seuil de décision.
        """
        features = build_features(inputs, self.feature_columns)
        probabilities = self.pipeline.predict_proba(features)[:, 1]
        return [
            Prediction(probability=float(probability), prediction=int(probability >= self.threshold))
            for probability in probabilities
        ]
