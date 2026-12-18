"""Échanges avec le modèle, tracés en base : l'entrée est enregistrée, puis le modèle est appliqué à la ligne stockée."""

import pandas as pd
from sqlalchemy.orm import Session

from app.db.models import PredictionInput, PredictionOutput
from app.ml.features import MODEL_INPUT_COLUMNS


def record_prediction(session: Session, predictor, features: dict) -> PredictionInput:
    """Enregistre l'entrée, calcule la prédiction sur les valeurs relues en base et enregistre le résultat.

    L'entrée et le résultat sont validés dans la même transaction : si le modèle échoue, rien n'est enregistré.
    """
    try:
        prediction_input = PredictionInput(**{column: features[column] for column in MODEL_INPUT_COLUMNS})
        session.add(prediction_input)
        session.flush()
        session.refresh(prediction_input)

        stored_features = {column: getattr(prediction_input, column) for column in MODEL_INPUT_COLUMNS}
        result = predictor.predict(pd.DataFrame([stored_features]))[0]

        prediction_input.output = PredictionOutput(
            probability=result.probability,
            prediction=result.prediction,
            threshold=predictor.threshold,
            model_version=predictor.model_version,
        )
        session.commit()
    except Exception:
        session.rollback()
        raise
    session.refresh(prediction_input)
    return prediction_input


def get_prediction(session: Session, prediction_id: int) -> PredictionInput | None:
    return session.get(PredictionInput, prediction_id)
