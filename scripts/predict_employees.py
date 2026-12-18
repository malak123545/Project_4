"""Prédit le risque de départ d'employés présents dans la table employees ; chaque échange est tracé en base.

Usage : python -m scripts.predict_employees 1 2 4
"""

import argparse

from app.config import get_settings
from app.db.models import Employee
from app.db.repository import record_prediction
from app.db.session import get_session_factory
from app.ml.features import MODEL_INPUT_COLUMNS
from app.ml.predictor import AttritionPredictor


def predict_employees(session, predictor, ids):
    """Renvoie les résultats des employés trouvés et la liste des identifiants absents de la table."""
    results = []
    missing = []
    for id_employee in ids:
        employee = session.get(Employee, id_employee)
        if employee is None:
            missing.append(id_employee)
            continue
        features = {column: getattr(employee, column) for column in MODEL_INPUT_COLUMNS}
        prediction_input = record_prediction(session, predictor, features)
        results.append({
            "id_employee": id_employee,
            "prediction_id": prediction_input.id,
            "probability": prediction_input.output.probability,
            "prediction": prediction_input.output.prediction,
            "a_quitte_l_entreprise": employee.a_quitte_l_entreprise,
        })
    return results, missing


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("ids", nargs="+", type=int, help="identifiants d'employés (colonne id_employee)")
    args = parser.parse_args(argv)

    predictor = AttritionPredictor.load(get_settings().model_path)
    with get_session_factory()() as session:
        results, missing = predict_employees(session, predictor, args.ids)

    for result in results:
        print(
            f"Employé {result['id_employee']} : probabilité de départ {result['probability']:.2f}, "
            f"prédiction {result['prediction']}, réalité {result['a_quitte_l_entreprise']} "
            f"(prédiction n° {result['prediction_id']})"
        )
    for id_employee in missing:
        print(f"Employé {id_employee} : introuvable dans la table employees")


if __name__ == "__main__":
    main()
