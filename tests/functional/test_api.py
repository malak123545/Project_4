import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.db.models import PredictionInput, PredictionOutput
from app.db.session import get_session
from app.main import create_app
from app.schemas import EXAMPLE_EMPLOYEE
from tests.conftest import API_KEY

pytestmark = pytest.mark.database

HEADERS = {"X-API-Key": API_KEY}


@pytest.fixture
def client(api_settings, engine, db_session):
    app = create_app(api_settings)
    session_factory = sessionmaker(bind=engine)

    def override_session():
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    with TestClient(app) as client:
        yield client


def test_predict_returns_the_model_result_and_its_identifier(client, predictor):
    response = client.post("/predict", json=EXAMPLE_EMPLOYEE, headers=HEADERS)

    assert response.status_code == 201
    body = response.json()
    expected = predictor.predict(pd.DataFrame([EXAMPLE_EMPLOYEE]))[0]
    assert body["probability"] == pytest.approx(expected.probability)
    assert body["prediction"] == expected.prediction
    assert body["threshold"] == pytest.approx(predictor.threshold)
    assert body["model_version"] == predictor.model_version
    assert isinstance(body["prediction_id"], int)


def test_predict_traces_the_input_and_the_output(client, db_session):
    body = client.post("/predict", json=EXAMPLE_EMPLOYEE, headers=HEADERS).json()

    stored_input = db_session.get(PredictionInput, body["prediction_id"])
    assert stored_input.poste == EXAMPLE_EMPLOYEE["poste"]
    assert stored_input.output.probability == pytest.approx(body["probability"])


def test_rejected_input_is_not_stored(client, db_session):
    client.post("/predict", json=dict(EXAMPLE_EMPLOYEE, age=12), headers=HEADERS)
    client.post("/predict", json=EXAMPLE_EMPLOYEE, headers={"X-API-Key": "mauvaise-cle"})

    assert db_session.query(PredictionInput).count() == 0
    assert db_session.query(PredictionOutput).count() == 0


def test_get_prediction_returns_the_stored_exchange(client):
    created = client.post("/predict", json=EXAMPLE_EMPLOYEE, headers=HEADERS).json()

    response = client.get(f"/predictions/{created['prediction_id']}", headers=HEADERS)

    assert response.status_code == 200
    body = response.json()
    assert body["prediction_id"] == created["prediction_id"]
    assert body["input"] == EXAMPLE_EMPLOYEE
    assert body["probability"] == pytest.approx(created["probability"])
    assert body["created_at"]


def test_get_unknown_prediction_returns_404(client):
    response = client.get("/predictions/999999", headers=HEADERS)

    assert response.status_code == 404
