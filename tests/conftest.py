import pytest
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.config import PROJECT_ROOT
from app.db.models import Base


class TestDatabaseSettings(BaseSettings):
    __test__ = False
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", extra="ignore")

    test_database_url: SecretStr | None = None


@pytest.fixture(scope="session")
def test_database_url():
    url = TestDatabaseSettings().test_database_url
    if url is None:
        pytest.skip("TEST_DATABASE_URL non défini : tests PostgreSQL ignorés")
    return url.get_secret_value()


@pytest.fixture(scope="session")
def engine(test_database_url):
    engine = create_engine(test_database_url)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def db_session(engine):
    session = sessionmaker(bind=engine)()
    yield session
    session.close()
    table_names = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {table_names} RESTART IDENTITY CASCADE"))


@pytest.fixture(scope="session")
def trained_artifact():
    from app.ml.train import train_model

    return train_model()


@pytest.fixture(scope="session")
def predictor(trained_artifact):
    from app.ml.predictor import AttritionPredictor

    return AttritionPredictor.from_artifact(trained_artifact)


API_KEY = "cle-de-test"


@pytest.fixture(scope="session")
def model_path(trained_artifact, tmp_path_factory):
    from app.ml.train import save_artifact

    path = tmp_path_factory.mktemp("models") / "model.joblib"
    save_artifact(trained_artifact, path)
    return path


@pytest.fixture
def api_settings(model_path):
    from app.config import Settings

    return Settings(_env_file=None, api_key=API_KEY, model_path=model_path, database_url=None)
