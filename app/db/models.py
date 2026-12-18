"""Tables PostgreSQL : le jeu de données RH et la traçabilité des échanges avec le modèle."""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Float, ForeignKey, Integer, SmallInteger, String, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class EmployeeFeaturesMixin:
    """Les 27 variables brutes attendues par le modèle, communes au jeu de données et aux entrées de prédiction."""

    age: Mapped[int] = mapped_column(SmallInteger)
    genre: Mapped[str] = mapped_column(String(1))
    revenu_mensuel: Mapped[int] = mapped_column(Integer)
    statut_marital: Mapped[str] = mapped_column(String(30))
    departement: Mapped[str] = mapped_column(String(50))
    poste: Mapped[str] = mapped_column(String(50))
    nombre_experiences_precedentes: Mapped[int] = mapped_column(SmallInteger)
    annee_experience_totale: Mapped[int] = mapped_column(SmallInteger)
    annees_dans_l_entreprise: Mapped[int] = mapped_column(SmallInteger)
    annees_dans_le_poste_actuel: Mapped[int] = mapped_column(SmallInteger)
    satisfaction_employee_environnement: Mapped[int] = mapped_column(SmallInteger)
    note_evaluation_precedente: Mapped[int] = mapped_column(SmallInteger)
    niveau_hierarchique_poste: Mapped[int] = mapped_column(SmallInteger)
    satisfaction_employee_nature_travail: Mapped[int] = mapped_column(SmallInteger)
    satisfaction_employee_equipe: Mapped[int] = mapped_column(SmallInteger)
    satisfaction_employee_equilibre_pro_perso: Mapped[int] = mapped_column(SmallInteger)
    note_evaluation_actuelle: Mapped[int] = mapped_column(SmallInteger)
    heure_supplementaires: Mapped[int] = mapped_column(SmallInteger)
    augementation_salaire_precedente: Mapped[int] = mapped_column(SmallInteger)
    nombre_participation_pee: Mapped[int] = mapped_column(SmallInteger)
    nb_formations_suivies: Mapped[int] = mapped_column(SmallInteger)
    distance_domicile_travail: Mapped[int] = mapped_column(SmallInteger)
    niveau_education: Mapped[int] = mapped_column(SmallInteger)
    domaine_etude: Mapped[str] = mapped_column(String(50))
    frequence_deplacement: Mapped[str] = mapped_column(String(20))
    annees_depuis_la_derniere_promotion: Mapped[int] = mapped_column(SmallInteger)
    annes_sous_responsable_actuel: Mapped[int] = mapped_column(SmallInteger)


class Employee(EmployeeFeaturesMixin, Base):
    """Une ligne du jeu de données d'origine (jointure SIRH, évaluations, sondage), avec la cible connue."""

    __tablename__ = "employees"

    id_employee: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    nombre_heures_travailless: Mapped[int] = mapped_column(SmallInteger)
    nombre_employee_sous_responsabilite: Mapped[int] = mapped_column(SmallInteger)
    ayant_enfants: Mapped[str] = mapped_column(String(1))
    a_quitte_l_entreprise: Mapped[int] = mapped_column(SmallInteger)


class PredictionInput(EmployeeFeaturesMixin, Base):
    """Une entrée reçue par l'API, enregistrée avant d'être transmise au modèle."""

    __tablename__ = "prediction_inputs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    output: Mapped["PredictionOutput"] = relationship(back_populates="input", uselist=False)


class PredictionOutput(Base):
    """Le résultat produit par le modèle pour une entrée."""

    __tablename__ = "prediction_outputs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    input_id: Mapped[int] = mapped_column(ForeignKey("prediction_inputs.id"), unique=True)
    probability: Mapped[float] = mapped_column(Float)
    prediction: Mapped[int] = mapped_column(SmallInteger)
    threshold: Mapped[float] = mapped_column(Float)
    model_version: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    input: Mapped[PredictionInput] = relationship(back_populates="output")
