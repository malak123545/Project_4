import secrets
import uuid

import pandas as pd
import psycopg
import pytest
from sqlalchemy import create_engine, inspect, make_url, select, text
from sqlalchemy.exc import ProgrammingError

from app.db.models import Employee, PredictionInput, PredictionOutput
from app.db.repository import get_prediction, record_prediction
from app.ml.features import MODEL_INPUT_COLUMNS, load_raw_dataset
from scripts.create_db import create_app_role, create_database, create_tables, load_employees

pytestmark = pytest.mark.database


@pytest.fixture(scope="module")
def raw_dataset():
    return load_raw_dataset()


@pytest.fixture
def employee_features(raw_dataset):
    return raw_dataset[MODEL_INPUT_COLUMNS].head(1).to_dict(orient="records")[0]


class TestCreateTables:
    def test_creates_the_dataset_and_traceability_tables(self, engine):
        create_tables(engine)

        assert {"employees", "prediction_inputs", "prediction_outputs"} <= set(inspect(engine).get_table_names())

    def test_links_each_output_to_its_input(self, engine):
        foreign_keys = inspect(engine).get_foreign_keys("prediction_outputs")

        assert foreign_keys[0]["referred_table"] == "prediction_inputs"
        assert foreign_keys[0]["constrained_columns"] == ["input_id"]


class TestLoadEmployees:
    def test_inserts_the_whole_dataset(self, engine, db_session, raw_dataset):
        load_employees(engine, raw_dataset)

        assert db_session.query(Employee).count() == 1470

    def test_stores_the_cleaned_values(self, engine, db_session, raw_dataset):
        load_employees(engine, raw_dataset)

        first_id = int(raw_dataset.index[0])
        stored = db_session.get(Employee, first_id)
        expected = raw_dataset.loc[first_id]
        for column in MODEL_INPUT_COLUMNS + ["a_quitte_l_entreprise"]:
            assert getattr(stored, column) == expected[column]

    def test_can_be_run_twice_without_duplicates(self, engine, db_session, raw_dataset):
        load_employees(engine, raw_dataset)
        load_employees(engine, raw_dataset)

        assert db_session.query(Employee).count() == 1470


class TestRecordPrediction:
    def test_stores_the_input_then_the_linked_output(self, db_session, predictor, employee_features):
        prediction_input = record_prediction(db_session, predictor, employee_features)

        stored_input = db_session.get(PredictionInput, prediction_input.id)
        for column in MODEL_INPUT_COLUMNS:
            assert getattr(stored_input, column) == employee_features[column]
        output = db_session.scalars(select(PredictionOutput).where(PredictionOutput.input_id == prediction_input.id)).one()
        assert output.model_version == predictor.model_version
        assert output.threshold == predictor.threshold
        assert stored_input.created_at is not None and output.created_at is not None

    def test_output_is_the_model_result_on_the_stored_input(self, db_session, predictor, employee_features):
        prediction_input = record_prediction(db_session, predictor, employee_features)

        expected = predictor.predict(pd.DataFrame([employee_features]))[0]
        assert prediction_input.output.probability == pytest.approx(expected.probability)
        assert prediction_input.output.prediction == expected.prediction

    def test_each_call_creates_a_new_traced_exchange(self, db_session, predictor, employee_features):
        first = record_prediction(db_session, predictor, employee_features)
        second = record_prediction(db_session, predictor, employee_features)

        assert first.id != second.id
        assert db_session.query(PredictionOutput).count() == 2

    def test_nothing_is_stored_when_the_model_fails(self, db_session, employee_features):
        class FailingPredictor:
            model_version = "x"
            threshold = 0.5

            def predict(self, inputs):
                raise RuntimeError("panne du modèle")

        with pytest.raises(RuntimeError):
            record_prediction(db_session, FailingPredictor(), employee_features)

        assert db_session.query(PredictionInput).count() == 0


class TestGetPrediction:
    def test_returns_the_input_with_its_output(self, db_session, predictor, employee_features):
        created = record_prediction(db_session, predictor, employee_features)

        found = get_prediction(db_session, created.id)

        assert found.id == created.id
        assert found.output.probability == created.output.probability

    def test_returns_none_for_an_unknown_id(self, db_session):
        assert get_prediction(db_session, 999_999) is None


class TestAccessControl:
    @pytest.fixture
    def app_engine(self, engine, test_database_url):
        role = f"attrition_app_{uuid.uuid4().hex[:8]}"
        password = secrets.token_urlsafe(16)
        create_app_role(engine, role, password)
        url = make_url(test_database_url).set(username=role, password=password)
        app_engine = create_engine(url)
        yield app_engine
        app_engine.dispose()
        with engine.begin() as connection:
            connection.execute(text(f'DROP OWNED BY "{role}"'))
            connection.execute(text(f'DROP ROLE "{role}"'))

    def test_application_role_can_read_the_dataset(self, app_engine):
        with app_engine.connect() as connection:
            connection.execute(text("SELECT count(*) FROM employees"))

    def test_application_role_can_trace_predictions(self, engine, db_session, app_engine, raw_dataset):
        load_employees(engine, raw_dataset)

        with app_engine.begin() as connection:
            input_id = connection.execute(text(
                "INSERT INTO prediction_inputs (" + ", ".join(MODEL_INPUT_COLUMNS) + ") "
                "SELECT " + ", ".join(MODEL_INPUT_COLUMNS) + " FROM employees LIMIT 1 RETURNING id"
            )).scalar_one()
            connection.execute(text(
                "INSERT INTO prediction_outputs (input_id, probability, prediction, threshold, model_version) "
                "VALUES (:id, 0.5, 0, 0.6, 'test')"
            ), {"id": input_id})

    @pytest.mark.parametrize("statement", [
        "DELETE FROM employees",
        "UPDATE prediction_outputs SET prediction = 1",
        "DELETE FROM prediction_inputs",
        "DROP TABLE prediction_outputs",
    ])
    def test_application_role_cannot_alter_the_dataset_nor_the_history(self, app_engine, statement):
        with pytest.raises(ProgrammingError):
            with app_engine.begin() as connection:
                connection.execute(text(statement))


class TestCreateDatabase:
    def test_creates_the_database_once(self, test_database_url):
        name = f"attrition_tmp_{uuid.uuid4().hex[:8]}"
        server_url = make_url(test_database_url)

        create_database(server_url, name)
        create_database(server_url, name)

        conninfo = server_url.set(drivername="postgresql").render_as_string(hide_password=False)
        with psycopg.connect(conninfo, autocommit=True) as connection:
            assert connection.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone()
            connection.execute(f'DROP DATABASE "{name}"')
