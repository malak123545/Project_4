"""Affiche ou exporte l'historique des prédictions (entrées et résultats du modèle).

Usage : python -m scripts.query_predictions [--limit 20] [--csv chemin.csv]
"""

import argparse
import csv
from pathlib import Path

from sqlalchemy import select

from app.db.models import PredictionInput, PredictionOutput
from app.db.session import get_session_factory
from app.ml.features import MODEL_INPUT_COLUMNS

OUTPUT_COLUMNS = ["probability", "prediction", "threshold", "model_version"]


def fetch_history(session, limit):
    """Renvoie les dernières prédictions, de la plus récente à la plus ancienne, une ligne par échange."""
    statement = (
        select(PredictionInput, PredictionOutput)
        .join(PredictionOutput, PredictionOutput.input_id == PredictionInput.id)
        .order_by(PredictionInput.id.desc())
        .limit(limit)
    )
    history = []
    for prediction_input, output in session.execute(statement):
        row = {"prediction_id": prediction_input.id, "created_at": prediction_input.created_at}
        row.update({column: getattr(prediction_input, column) for column in MODEL_INPUT_COLUMNS})
        row.update({column: getattr(output, column) for column in OUTPUT_COLUMNS})
        history.append(row)
    return history


def export_history(history, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ["prediction_id", "created_at"] + MODEL_INPUT_COLUMNS + OUTPUT_COLUMNS
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(history)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--csv", type=Path, help="exporte l'historique dans ce fichier CSV")
    args = parser.parse_args(argv)

    with get_session_factory()() as session:
        history = fetch_history(session, args.limit)

    if args.csv:
        export_history(history, args.csv)
        print(f"{len(history)} prédictions exportées dans {args.csv}")
        return
    for row in history:
        print(
            f"n° {row['prediction_id']} ({row['created_at']:%Y-%m-%d %H:%M}) : {row['poste']}, "
            f"{row['age']} ans, probabilité {row['probability']:.2f}, prédiction {row['prediction']}, "
            f"modèle {row['model_version']}"
        )


if __name__ == "__main__":
    main()
