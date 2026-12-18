import pytest
from fastapi.testclient import TestClient

from app.db.session import get_session
from app.main import create_app
from app.schemas import EXAMPLE_EMPLOYEE
from tests.conftest import API_KEY


class UnusedSession:
    def __getattr__(self, name):
        raise AssertionError("la base ne doit pas être sollicitée")


@pytest.fixture
def client(api_settings):
    app = create_app(api_settings)
    app.dependency_overrides[get_session] = lambda: UnusedSession()
    with TestClient(app) as client:
        yield client


def test_health_is_public_and_gives_the_model_version(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["model_version"]


@pytest.mark.parametrize("headers", [{}, {"X-API-Key": "mauvaise-cle"}])
def test_predict_requires_a_valid_api_key(client, headers):
    response = client.post("/predict", json=EXAMPLE_EMPLOYEE, headers=headers)

    assert response.status_code == 401


@pytest.mark.parametrize("headers", [{}, {"X-API-Key": "mauvaise-cle"}])
def test_reading_a_prediction_requires_a_valid_api_key(client, headers):
    response = client.get("/predictions/1", headers=headers)

    assert response.status_code == 401


def test_refuses_every_call_when_no_api_key_is_configured(api_settings):
    app = create_app(api_settings.model_copy(update={"api_key": None}))
    app.dependency_overrides[get_session] = lambda: UnusedSession()

    with TestClient(app) as client:
        response = client.post("/predict", json=EXAMPLE_EMPLOYEE, headers={"X-API-Key": ""})

    assert response.status_code == 503


def test_invalid_input_is_rejected_with_the_faulty_field(client):
    payload = dict(EXAMPLE_EMPLOYEE, poste="Stagiaire")

    response = client.post("/predict", json=payload, headers={"X-API-Key": API_KEY})

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "poste"]


def test_missing_body_is_rejected(client):
    response = client.post("/predict", headers={"X-API-Key": API_KEY})

    assert response.status_code == 422


def test_prediction_id_must_be_an_integer(client):
    response = client.get("/predictions/abc", headers={"X-API-Key": API_KEY})

    assert response.status_code == 422


def test_startup_fails_when_the_model_file_is_missing(api_settings, tmp_path):
    app = create_app(api_settings.model_copy(update={"model_path": tmp_path / "absent.joblib"}))

    with pytest.raises(FileNotFoundError):
        with TestClient(app):
            pass


def test_openapi_documents_endpoints_security_and_examples(client):
    schema = client.get("/openapi.json").json()

    assert {"/health", "/predict", "/predictions/{prediction_id}"} <= set(schema["paths"])
    assert "APIKeyHeader" in schema["components"]["securitySchemes"]
    assert schema["components"]["schemas"]["EmployeeFeatures"]["examples"] == [EXAMPLE_EMPLOYEE]
