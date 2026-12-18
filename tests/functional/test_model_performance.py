import pytest

from app.ml.train import train_model


@pytest.fixture(scope="module")
def artifact():
    return train_model()


def test_reproduces_the_notebook_results(artifact):
    assert artifact["threshold"] == pytest.approx(0.66, abs=0.01)
    assert artifact["metrics"]["f1"] == pytest.approx(0.53, abs=0.01)
    assert artifact["metrics"]["average_precision"] == pytest.approx(0.55, abs=0.01)


def test_beats_a_model_that_ignores_the_features(artifact):
    assert artifact["metrics"]["average_precision"] > artifact["test_positive_rate"]


def test_training_is_reproducible(artifact):
    second = train_model()

    assert second["threshold"] == artifact["threshold"]
    assert second["metrics"] == artifact["metrics"]
