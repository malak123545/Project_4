"""Schémas Pydantic : validation des entrées du modèle et format des réponses de l'API.

Les modalités et les échelles acceptées sont celles du jeu de données d'entraînement.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

EXAMPLE_EMPLOYEE = {
    "age": 41,
    "genre": "F",
    "revenu_mensuel": 5993,
    "statut_marital": "Célibataire",
    "departement": "Commercial",
    "poste": "Cadre Commercial",
    "nombre_experiences_precedentes": 8,
    "annee_experience_totale": 8,
    "annees_dans_l_entreprise": 6,
    "annees_dans_le_poste_actuel": 4,
    "satisfaction_employee_environnement": 2,
    "note_evaluation_precedente": 3,
    "niveau_hierarchique_poste": 2,
    "satisfaction_employee_nature_travail": 4,
    "satisfaction_employee_equipe": 1,
    "satisfaction_employee_equilibre_pro_perso": 1,
    "note_evaluation_actuelle": 3,
    "heure_supplementaires": 1,
    "augementation_salaire_precedente": 11,
    "nombre_participation_pee": 0,
    "nb_formations_suivies": 0,
    "distance_domicile_travail": 1,
    "niveau_education": 2,
    "domaine_etude": "Infra & Cloud",
    "frequence_deplacement": "Occasionnel",
    "annees_depuis_la_derniere_promotion": 0,
    "annes_sous_responsable_actuel": 5,
}

SMALLINT_MAX = 32_767
INTEGER_MAX = 2_147_483_647

Satisfaction = Field(ge=1, le=4, description="Note de satisfaction de 1 (faible) à 4 (élevée)")
YearCount = Field(ge=0, le=SMALLINT_MAX, description="Nombre d'années")


class EmployeeFeatures(BaseModel):
    """Profil d'un employé : les 27 variables brutes attendues par le modèle."""

    model_config = ConfigDict(json_schema_extra={"examples": [EXAMPLE_EMPLOYEE]})

    age: int = Field(ge=18, le=70, description="Âge en années")
    genre: Literal["F", "M"]
    revenu_mensuel: int = Field(gt=0, le=INTEGER_MAX, description="Revenu mensuel brut")
    statut_marital: Literal["Célibataire", "Divorcé(e)", "Marié(e)"]
    departement: Literal["Commercial", "Consulting", "Ressources Humaines"]
    poste: Literal[
        "Assistant de Direction",
        "Cadre Commercial",
        "Consultant",
        "Directeur Technique",
        "Manager",
        "Représentant Commercial",
        "Ressources Humaines",
        "Senior Manager",
        "Tech Lead",
    ]
    nombre_experiences_precedentes: int = Field(ge=0, le=SMALLINT_MAX, description="Nombre d'employeurs précédents")
    annee_experience_totale: int = YearCount
    annees_dans_l_entreprise: int = YearCount
    annees_dans_le_poste_actuel: int = YearCount
    satisfaction_employee_environnement: int = Satisfaction
    note_evaluation_precedente: int = Field(ge=1, le=4, description="Note d'évaluation de 1 à 4")
    niveau_hierarchique_poste: int = Field(ge=1, le=5, description="Niveau hiérarchique de 1 à 5")
    satisfaction_employee_nature_travail: int = Satisfaction
    satisfaction_employee_equipe: int = Satisfaction
    satisfaction_employee_equilibre_pro_perso: int = Satisfaction
    note_evaluation_actuelle: int = Field(ge=1, le=4, description="Note d'évaluation de 1 à 4")
    heure_supplementaires: int = Field(ge=0, le=1, description="1 si l'employé fait des heures supplémentaires")
    augementation_salaire_precedente: int = Field(ge=0, le=100, description="Dernière augmentation, en %")
    nombre_participation_pee: int = Field(ge=0, le=3, description="Niveau de participation au PEE, de 0 à 3")
    nb_formations_suivies: int = Field(ge=0, le=SMALLINT_MAX)
    distance_domicile_travail: int = Field(ge=0, le=SMALLINT_MAX, description="Distance domicile-travail en km")
    niveau_education: int = Field(ge=1, le=5, description="Niveau d'éducation de 1 à 5")
    domaine_etude: Literal[
        "Autre",
        "Entrepreunariat",
        "Infra & Cloud",
        "Marketing",
        "Ressources Humaines",
        "Transformation Digitale",
    ]
    frequence_deplacement: Literal["Aucun", "Occasionnel", "Frequent"]
    annees_depuis_la_derniere_promotion: int = YearCount
    annes_sous_responsable_actuel: int = YearCount

    @model_validator(mode="after")
    def check_durations(self):
        """Vérifie que chaque durée tient dans celle qui la contient, comme dans tout le jeu d'entraînement."""
        if self.annees_dans_le_poste_actuel > self.annees_dans_l_entreprise:
            raise ValueError("annees_dans_le_poste_actuel dépasse annees_dans_l_entreprise")
        if self.annees_dans_l_entreprise > self.annee_experience_totale:
            raise ValueError("annees_dans_l_entreprise dépasse annee_experience_totale")
        if self.annees_depuis_la_derniere_promotion > self.annees_dans_l_entreprise:
            raise ValueError("annees_depuis_la_derniere_promotion dépasse annees_dans_l_entreprise")
        if self.annes_sous_responsable_actuel > self.annees_dans_l_entreprise:
            raise ValueError("annes_sous_responsable_actuel dépasse annees_dans_l_entreprise")
        return self


class PredictionResponse(BaseModel):
    prediction_id: int = Field(description="Identifiant de l'échange, à utiliser avec GET /predictions/{id}")
    probability: float = Field(description="Probabilité de départ estimée par le modèle")
    prediction: Literal[0, 1] = Field(description="1 = départ probable (probabilité >= seuil), 0 sinon")
    threshold: float = Field(description="Seuil de décision du modèle")
    model_version: str
    created_at: datetime


class PredictionDetail(PredictionResponse):
    input: EmployeeFeatures = Field(description="Entrée enregistrée en base et transmise au modèle")


class HealthResponse(BaseModel):
    status: Literal["ok"]
    model_version: str
