"""API FastAPI exposant le modèle de prédiction de l'attrition.

Lancement : uvicorn app.main:app
"""

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.repository import get_prediction, record_prediction
from app.db.session import get_session
from app.ml.features import MODEL_INPUT_COLUMNS
from app.ml.predictor import AttritionPredictor
from app.schemas import EmployeeFeatures, HealthResponse, PredictionDetail, PredictionResponse
from app.security import require_api_key

DESCRIPTION = """
Prédit le risque de départ d'un employé (attrition) à partir de son profil RH.

Chaque appel à `POST /predict` est tracé en base : l'entrée est enregistrée, le modèle est appliqué
à la ligne enregistrée, puis le résultat est enregistré et renvoyé avec son identifiant.

**Authentification** : en-tête `X-API-Key` (bouton *Authorize*).
"""

AUTH_ERRORS = {
    401: {"description": "Clé d'API absente ou invalide"},
    503: {"description": "Authentification non configurée sur le serveur"},
}


def get_predictor(request: Request) -> AttritionPredictor:
    return request.app.state.predictor


def to_response(prediction_input, response_class):
    output = prediction_input.output
    fields = {
        "prediction_id": prediction_input.id,
        "probability": output.probability,
        "prediction": output.prediction,
        "threshold": output.threshold,
        "model_version": output.model_version,
        "created_at": output.created_at,
    }
    if response_class is PredictionDetail:
        fields["input"] = {column: getattr(prediction_input, column) for column in MODEL_INPUT_COLUMNS}
    return response_class(**fields)


def create_app(settings=None):
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app):
        app.state.predictor = AttritionPredictor.load(settings.model_path)
        yield

    app = FastAPI(title="API Attrition TechNova", version="1.0.0", description=DESCRIPTION, lifespan=lifespan)
    app.state.settings = settings

    @app.get("/health", response_model=HealthResponse, tags=["Supervision"])
    def health(predictor: AttritionPredictor = Depends(get_predictor)):
        """Indique que l'API répond et quelle version du modèle est chargée. Ne nécessite pas de clé."""
        return HealthResponse(status="ok", model_version=predictor.model_version)

    @app.post(
        "/predict",
        response_model=PredictionResponse,
        status_code=status.HTTP_201_CREATED,
        dependencies=[Depends(require_api_key)],
        responses=AUTH_ERRORS | {422: {"description": "Entrée invalide : le champ fautif est indiqué dans `detail`"}},
        tags=["Prédiction"],
    )
    def predict(
        employee: EmployeeFeatures,
        session: Session = Depends(get_session),
        predictor: AttritionPredictor = Depends(get_predictor),
    ):
        """Enregistre le profil reçu, calcule la probabilité de départ et enregistre le résultat."""
        prediction_input = record_prediction(session, predictor, employee.model_dump())
        return to_response(prediction_input, PredictionResponse)

    @app.get(
        "/predictions/{prediction_id}",
        response_model=PredictionDetail,
        dependencies=[Depends(require_api_key)],
        responses=AUTH_ERRORS | {404: {"description": "Aucune prédiction avec cet identifiant"}},
        tags=["Prédiction"],
    )
    def read_prediction(prediction_id: int, session: Session = Depends(get_session)):
        """Relit en base une prédiction passée : l'entrée transmise au modèle et son résultat."""
        prediction_input = get_prediction(session, prediction_id)
        if prediction_input is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Prédiction introuvable")
        return to_response(prediction_input, PredictionDetail)

    return app


app = create_app()
