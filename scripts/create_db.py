"""Crée la base PostgreSQL, ses tables et le rôle applicatif, puis charge le jeu de données complet.

Usage : python -m scripts.create_db

Variables d'environnement (ou fichier .env) :
- ADMIN_DATABASE_URL : rôle autorisé à créer bases et rôles (utilisé uniquement par ce script) ;
- DATABASE_URL : connexion de l'API ; la base et le rôle qu'elle désigne sont créés par ce script.
"""

import psycopg
from psycopg import sql
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine, make_url, text

from app.config import PROJECT_ROOT
from app.db.models import Base, Employee
from app.ml.features import load_raw_dataset

TRACEABILITY_TABLES = ["prediction_inputs", "prediction_outputs"]


class AdminSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", extra="ignore")

    admin_database_url: SecretStr
    database_url: SecretStr


def create_database(server_url, name):
    """Crée la base « name » sur le serveur désigné par server_url si elle n'existe pas encore."""
    conninfo = server_url.set(drivername="postgresql").render_as_string(hide_password=False)
    with psycopg.connect(conninfo, autocommit=True) as connection:
        exists = connection.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone()
        if not exists:
            connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))


def create_tables(engine):
    Base.metadata.create_all(engine)


def create_app_role(engine, role, password):
    """Crée (ou met à jour) le rôle de l'API : lecture du jeu de données, lecture et ajout dans les tables de traçabilité."""
    connection = engine.raw_connection()
    try:
        cursor = connection.cursor()
        exists = cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,)).fetchone()
        verb = "ALTER" if exists else "CREATE"
        cursor.execute(sql.SQL(verb + " ROLE {} LOGIN PASSWORD {}").format(sql.Identifier(role), sql.Literal(password)))

        database = cursor.execute("SELECT current_database()").fetchone()[0]
        cursor.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(sql.Identifier(database), sql.Identifier(role)))
        cursor.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(sql.Identifier(role)))
        cursor.execute(sql.SQL("GRANT SELECT ON {} TO {}").format(sql.Identifier(Employee.__tablename__), sql.Identifier(role)))
        for table in TRACEABILITY_TABLES:
            cursor.execute(sql.SQL("GRANT SELECT, INSERT ON {} TO {}").format(sql.Identifier(table), sql.Identifier(role)))
            cursor.execute(sql.SQL("GRANT USAGE ON SEQUENCE {} TO {}").format(sql.Identifier(f"{table}_id_seq"), sql.Identifier(role)))
        connection.commit()
    finally:
        connection.close()


def load_employees(engine, raw_dataset):
    """Remplace le contenu de la table employees par le jeu de données fourni."""
    with engine.begin() as connection:
        connection.execute(text(f"DELETE FROM {Employee.__tablename__}"))
        raw_dataset.to_sql(Employee.__tablename__, connection, if_exists="append", index=True, index_label="id_employee")


def main():
    settings = AdminSettings()
    admin_url = make_url(settings.admin_database_url.get_secret_value())
    app_url = make_url(settings.database_url.get_secret_value())

    create_database(admin_url, app_url.database)
    engine = create_engine(admin_url.set(database=app_url.database))
    try:
        create_tables(engine)
        create_app_role(engine, app_url.username, app_url.password)
        raw_dataset = load_raw_dataset()
        load_employees(engine, raw_dataset)
    finally:
        engine.dispose()
    print(f"Base « {app_url.database} » prête : {len(raw_dataset)} employés chargés, rôle « {app_url.username} » configuré.")


if __name__ == "__main__":
    main()
