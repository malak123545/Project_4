import pytest
from pydantic import ValidationError

from app.ml.features import MODEL_INPUT_COLUMNS
from app.schemas import EXAMPLE_EMPLOYEE, EmployeeFeatures


def make_payload(**overrides):
    payload = dict(EXAMPLE_EMPLOYEE)
    payload.update(overrides)
    return payload


def test_example_is_valid_and_complete():
    employee = EmployeeFeatures(**EXAMPLE_EMPLOYEE)

    assert set(employee.model_dump()) == set(MODEL_INPUT_COLUMNS)


@pytest.mark.parametrize("field", ["age", "poste", "heure_supplementaires"])
def test_rejects_a_missing_field(field):
    payload = make_payload()
    del payload[field]

    with pytest.raises(ValidationError):
        EmployeeFeatures(**payload)


@pytest.mark.parametrize("field, value", [
    ("genre", "X"),
    ("statut_marital", "Pacsé(e)"),
    ("departement", "Finance"),
    ("poste", "Stagiaire"),
    ("domaine_etude", "Droit"),
    ("frequence_deplacement", "Quotidien"),
])
def test_rejects_a_category_unknown_to_the_model(field, value):
    with pytest.raises(ValidationError):
        EmployeeFeatures(**make_payload(**{field: value}))


@pytest.mark.parametrize("field, value", [
    ("age", 17),
    ("age", 71),
    ("revenu_mensuel", 0),
    ("nombre_experiences_precedentes", -1),
    ("satisfaction_employee_environnement", 0),
    ("satisfaction_employee_equipe", 5),
    ("note_evaluation_actuelle", 5),
    ("niveau_hierarchique_poste", 6),
    ("niveau_education", 0),
    ("nombre_participation_pee", 4),
    ("heure_supplementaires", 2),
    ("augementation_salaire_precedente", 101),
    ("distance_domicile_travail", -1),
])
def test_rejects_a_value_outside_its_scale(field, value):
    with pytest.raises(ValidationError):
        EmployeeFeatures(**make_payload(**{field: value}))


@pytest.mark.parametrize("value", ["quarante", 41.5, None])
def test_rejects_a_value_of_the_wrong_type(value):
    with pytest.raises(ValidationError):
        EmployeeFeatures(**make_payload(age=value))


@pytest.mark.parametrize("overrides", [
    {"annees_dans_le_poste_actuel": 7, "annees_dans_l_entreprise": 6},
    {"annees_dans_l_entreprise": 9, "annee_experience_totale": 8, "annees_dans_le_poste_actuel": 4},
    {"annees_depuis_la_derniere_promotion": 7, "annees_dans_l_entreprise": 6},
    {"annes_sous_responsable_actuel": 7, "annees_dans_l_entreprise": 6},
])
def test_rejects_inconsistent_durations(overrides):
    with pytest.raises(ValidationError):
        EmployeeFeatures(**make_payload(**overrides))


def test_accepts_the_boundaries_of_each_scale():
    EmployeeFeatures(**make_payload(
        age=18,
        satisfaction_employee_environnement=1,
        satisfaction_employee_equipe=4,
        niveau_hierarchique_poste=5,
        nombre_participation_pee=0,
        heure_supplementaires=0,
        augementation_salaire_precedente=0,
        annees_dans_l_entreprise=8,
        annee_experience_totale=8,
    ))


@pytest.mark.parametrize("field, value", [
    ("nb_formations_suivies", 40_000),
    ("nombre_experiences_precedentes", 40_000),
    ("annee_experience_totale", 40_000),
    ("distance_domicile_travail", 40_000),
    ("revenu_mensuel", 3_000_000_000),
])
def test_rejects_a_value_too_large_to_be_stored(field, value):
    overrides = {field: value}
    if field == "annee_experience_totale":
        overrides["annees_dans_l_entreprise"] = 6
    with pytest.raises(ValidationError):
        EmployeeFeatures(**make_payload(**overrides))
