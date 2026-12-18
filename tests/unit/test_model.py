import numpy as np
import pandas as pd
import pytest

from app.ml.features import MODEL_INPUT_COLUMNS, load_raw_dataset
from app.ml.predictor import AttritionPredictor
from app.ml.train import save_artifact, train_model


@pytest.fixture(scope="module")
def artifact():
    return train_model()


@pytest.fixture(scope="module")
def employees():
    return load_raw_dataset()[MODEL_INPUT_COLUMNS].head(10).reset_index(drop=True)


class TestTrainModel:
    def test_uses_the_hyperparameters_chosen_in_the_notebook(self, artifact):
        logistic = artifact["pipeline"].named_steps["logisticregression"]

        assert logistic.alpha == pytest.approx(1 / 0.01)
        assert logistic.l1_ratio == 0
        assert logistic.class_weight == "balanced"
        assert logistic.solver == "saga"
        assert "standardscaler" in artifact["pipeline"].named_steps

    def test_stores_what_the_api_needs_to_predict(self, artifact):
        assert 0 < artifact["threshold"] < 1
        assert len(artifact["feature_columns"]) == 50
        assert artifact["model_version"]

    def test_reports_test_set_metrics(self, artifact):
        assert set(artifact["metrics"]) == {"precision", "recall", "f1", "average_precision"}


class TestAttritionPredictor:
    def test_returns_a_probability_and_a_class_per_employee(self, artifact, employees):
        predictor = AttritionPredictor.from_artifact(artifact)

        results = predictor.predict(employees)

        assert len(results) == len(employees)
        for result in results:
            assert 0 <= result.probability <= 1
            assert result.prediction in (0, 1)

    def test_predicts_departure_when_probability_reaches_the_threshold(self, artifact, employees):
        predictor = AttritionPredictor.from_artifact(artifact)
        probabilities = [result.probability for result in predictor.predict(employees)]
        predictor.threshold = probabilities[0]

        results = predictor.predict(employees)

        for result in results:
            assert result.prediction == int(result.probability >= probabilities[0])
        assert results[0].prediction == 1

    def test_reloads_from_disk_with_identical_predictions(self, artifact, employees, tmp_path):
        path = tmp_path / "model.joblib"
        save_artifact(artifact, path)

        reloaded = AttritionPredictor.load(path)

        original = AttritionPredictor.from_artifact(artifact).predict(employees)
        assert [r.probability for r in reloaded.predict(employees)] == [r.probability for r in original]
        assert reloaded.model_version == artifact["model_version"]

    def test_load_fails_when_the_model_file_is_missing(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            AttritionPredictor.load(tmp_path / "absent.joblib")

    def test_ignores_extra_columns_and_column_order(self, artifact, employees):
        predictor = AttritionPredictor.from_artifact(artifact)
        shuffled = employees[list(reversed(MODEL_INPUT_COLUMNS))].assign(colonne_inconnue=1)

        expected = [r.probability for r in predictor.predict(employees)]
        assert np.allclose([r.probability for r in predictor.predict(shuffled)], expected)

    def test_accepts_records_as_dictionaries(self, artifact, employees):
        predictor = AttritionPredictor.from_artifact(artifact)

        from_records = predictor.predict(pd.DataFrame(employees.to_dict(orient="records")))

        assert [r.probability for r in from_records] == [r.probability for r in predictor.predict(employees)]
