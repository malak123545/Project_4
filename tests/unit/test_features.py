import pandas as pd
import pytest

from app.ml.features import (
    MODEL_INPUT_COLUMNS,
    NEW_FEATURES,
    TARGET,
    add_features,
    build_features,
    convert_percentage,
    convert_yes_no,
    extract_evaluation_number,
    load_raw_dataset,
    prepare_training_data,
)


@pytest.fixture(scope="module")
def raw_dataset():
    return load_raw_dataset()


def make_employee(**overrides):
    employee = {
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
    employee.update(overrides)
    return employee


class TestCleaningFunctions:
    def test_extract_evaluation_number_removes_prefix(self):
        assert extract_evaluation_number("E_12") == 12

    def test_convert_percentage_removes_sign_and_space(self):
        assert convert_percentage("11 %") == 11

    @pytest.mark.parametrize("value, expected", [("Oui", 1), ("Non", 0)])
    def test_convert_yes_no(self, value, expected):
        assert convert_yes_no(value) == expected


class TestLoadRawDataset:
    def test_joins_the_three_files_on_employee_id(self, raw_dataset):
        assert raw_dataset.index.name == "id_employee"
        assert raw_dataset.index.is_unique
        assert len(raw_dataset) == 1470

    def test_keeps_every_model_input_and_the_target(self, raw_dataset):
        assert set(MODEL_INPUT_COLUMNS + [TARGET]) <= set(raw_dataset.columns)

    def test_cleans_text_columns_into_numbers(self, raw_dataset):
        assert set(raw_dataset[TARGET].unique()) == {0, 1}
        assert set(raw_dataset["heure_supplementaires"].unique()) == {0, 1}
        assert pd.api.types.is_integer_dtype(raw_dataset["augementation_salaire_precedente"])
        assert "eval_number" not in raw_dataset.columns
        assert "code_sondage" not in raw_dataset.columns


class TestAddFeatures:
    def test_computes_the_six_new_features(self):
        frame = pd.DataFrame([make_employee()])

        enriched = add_features(frame)

        row = enriched.iloc[0]
        assert row["satisfaction_moyenne"] == pytest.approx((2 + 4 + 1 + 1) / 4)
        assert row["evolution_note_evaluation"] == 0
        assert row["part_anciennete_sans_promotion"] == pytest.approx(0 / 7)
        assert row["part_anciennete_dans_le_poste"] == pytest.approx(4 / 7)
        assert row["duree_moyenne_par_employeur"] == pytest.approx(8 / 9)
        assert row["revenu_par_annee_experience"] == pytest.approx(5993 / 9)

    def test_ratios_do_not_divide_by_zero_for_a_first_job(self):
        frame = pd.DataFrame([make_employee(
            nombre_experiences_precedentes=0,
            annee_experience_totale=0,
            annees_dans_l_entreprise=0,
            annees_dans_le_poste_actuel=0,
        )])

        enriched = add_features(frame)

        assert enriched[NEW_FEATURES].notna().all(axis=None)

    def test_does_not_modify_the_received_table(self):
        frame = pd.DataFrame([make_employee()])

        add_features(frame)

        assert "satisfaction_moyenne" not in frame.columns


class TestPrepareTrainingData:
    def test_matches_the_notebook_shape(self, raw_dataset):
        X, y = prepare_training_data(raw_dataset)

        assert X.shape == (1470, 50)
        assert len(y) == 1470
        assert X.dtypes.map(pd.api.types.is_numeric_dtype).all()

    def test_drops_constant_columns_and_target(self, raw_dataset):
        X, _ = prepare_training_data(raw_dataset)

        for column in ["nombre_heures_travailless", "nombre_employee_sous_responsabilite", "ayant_enfants", TARGET]:
            assert column not in X.columns


class TestBuildFeatures:
    def test_aligns_a_single_employee_on_the_training_columns(self, raw_dataset):
        X, _ = prepare_training_data(raw_dataset)

        features = build_features(pd.DataFrame([make_employee()]), list(X.columns))

        assert list(features.columns) == list(X.columns)
        assert features.loc[0, "poste_Cadre Commercial"] == 1
        assert features.loc[0, "poste_Consultant"] == 0
        assert features.loc[0, "genre"] == 0
        assert features.loc[0, "frequence_deplacement"] == 1

    def test_gives_the_same_values_as_the_training_table(self, raw_dataset):
        X, _ = prepare_training_data(raw_dataset)
        sample = raw_dataset[MODEL_INPUT_COLUMNS].head(20).reset_index(drop=True)

        features = build_features(sample, list(X.columns))

        expected = X.head(20).reset_index(drop=True)
        pd.testing.assert_frame_equal(features, expected, check_dtype=False)
