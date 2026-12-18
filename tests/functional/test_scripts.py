import csv

import pytest

from app.db.models import PredictionInput
from app.ml.features import MODEL_INPUT_COLUMNS, load_raw_dataset
from scripts.create_db import load_employees
from scripts.predict_employees import predict_employees
from scripts.query_predictions import export_history, fetch_history

pytestmark = pytest.mark.database


@pytest.fixture
def loaded(engine, db_session):
    raw_dataset = load_raw_dataset()
    load_employees(engine, raw_dataset)
    return raw_dataset


class TestPredictEmployees:
    def test_predicts_stored_employees_and_traces_each_exchange(self, db_session, predictor, loaded):
        ids = [int(i) for i in loaded.index[:3]]

        results, missing = predict_employees(db_session, predictor, ids)

        assert [r["id_employee"] for r in results] == ids
        assert missing == []
        assert db_session.query(PredictionInput).count() == 3
        for result in results:
            assert result["a_quitte_l_entreprise"] == loaded.loc[result["id_employee"], "a_quitte_l_entreprise"]
            assert 0 <= result["probability"] <= 1

    def test_reports_unknown_identifiers(self, db_session, predictor, loaded):
        results, missing = predict_employees(db_session, predictor, [999_999])

        assert results == []
        assert missing == [999_999]


class TestQueryPredictions:
    def test_returns_inputs_and_outputs_newest_first(self, db_session, predictor, loaded):
        ids = [int(i) for i in loaded.index[:3]]
        predict_employees(db_session, predictor, ids)

        history = fetch_history(db_session, limit=2)

        assert len(history) == 2
        assert history[0]["prediction_id"] > history[1]["prediction_id"]
        assert set(MODEL_INPUT_COLUMNS) <= set(history[0])
        assert {"probability", "prediction", "threshold", "model_version", "created_at"} <= set(history[0])

    def test_exports_the_history_as_csv(self, db_session, predictor, loaded, tmp_path):
        predict_employees(db_session, predictor, [int(loaded.index[0])])
        path = tmp_path / "exemples.csv"

        export_history(fetch_history(db_session, limit=10), path)

        with path.open(encoding="utf-8") as file:
            rows = list(csv.DictReader(file))
        assert len(rows) == 1
        assert rows[0]["poste"] == loaded.iloc[0]["poste"]
