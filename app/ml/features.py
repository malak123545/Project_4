"""Préparation des données d'attrition, reprise à l'identique du notebook d'analyse."""

from pathlib import Path

import pandas as pd

RAW_DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "raw"

TARGET = "a_quitte_l_entreprise"

CONSTANT_COLUMNS = ["nombre_heures_travailless", "nombre_employee_sous_responsabilite", "ayant_enfants"]

TRAVEL_FREQUENCY_ORDER = {"Aucun": 0, "Occasionnel": 1, "Frequent": 2}

ONE_HOT_COLUMNS = ["statut_marital", "departement", "poste", "domaine_etude"]

SATISFACTION_COLUMNS = [
    "satisfaction_employee_environnement",
    "satisfaction_employee_nature_travail",
    "satisfaction_employee_equipe",
    "satisfaction_employee_equilibre_pro_perso",
]

NEW_FEATURES = [
    "satisfaction_moyenne",
    "evolution_note_evaluation",
    "part_anciennete_sans_promotion",
    "part_anciennete_dans_le_poste",
    "duree_moyenne_par_employeur",
    "revenu_par_annee_experience",
]

MODEL_INPUT_COLUMNS = [
    "age",
    "genre",
    "revenu_mensuel",
    "statut_marital",
    "departement",
    "poste",
    "nombre_experiences_precedentes",
    "annee_experience_totale",
    "annees_dans_l_entreprise",
    "annees_dans_le_poste_actuel",
    "satisfaction_employee_environnement",
    "note_evaluation_precedente",
    "niveau_hierarchique_poste",
    "satisfaction_employee_nature_travail",
    "satisfaction_employee_equipe",
    "satisfaction_employee_equilibre_pro_perso",
    "note_evaluation_actuelle",
    "heure_supplementaires",
    "augementation_salaire_precedente",
    "nombre_participation_pee",
    "nb_formations_suivies",
    "distance_domicile_travail",
    "niveau_education",
    "domaine_etude",
    "frequence_deplacement",
    "annees_depuis_la_derniere_promotion",
    "annes_sous_responsable_actuel",
]


def extract_evaluation_number(value):
    """Transforme l'identifiant d'évaluation « E_12 » en numéro d'employé 12."""
    return int(value.replace("E_", ""))


def convert_percentage(value):
    """Transforme le texte « 11 % » en entier 11."""
    return int(value.replace("%", "").strip())


def convert_yes_no(value):
    """Renvoie 1 pour « Oui », 0 pour toute autre valeur."""
    if value == "Oui":
        return 1
    return 0


def load_raw_dataset(raw_dir=RAW_DATA_DIR):
    """Lit et nettoie les trois extraits RH, puis les joint en une ligne par employé.

    Toutes les colonnes d'origine sont conservées, y compris les colonnes constantes.
    """
    raw_dir = Path(raw_dir)
    sirh = pd.read_csv(raw_dir / "extrait_sirh.csv")
    evaluations = pd.read_csv(raw_dir / "extrait_eval.csv")
    survey = pd.read_csv(raw_dir / "extrait_sondage.csv")

    evaluations["id_employee"] = evaluations["eval_number"].apply(extract_evaluation_number)
    evaluations["augementation_salaire_precedente"] = evaluations["augementation_salaire_precedente"].apply(convert_percentage)
    evaluations["heure_supplementaires"] = evaluations["heure_supplementaires"].apply(convert_yes_no)
    evaluations = evaluations.drop(columns="eval_number")

    survey[TARGET] = survey[TARGET].apply(convert_yes_no)
    survey = survey.rename(columns={"code_sondage": "id_employee"})

    data = sirh.merge(evaluations, on="id_employee", how="inner", validate="one_to_one")
    data = data.merge(survey, on="id_employee", how="inner", validate="one_to_one")
    return data.set_index("id_employee")


def add_features(df):
    """Ajoute les six variables calculées du notebook ; le tableau reçu n'est pas modifié."""
    df = df.copy()
    df["satisfaction_moyenne"] = df[SATISFACTION_COLUMNS].mean(axis=1)
    df["evolution_note_evaluation"] = df["note_evaluation_actuelle"] - df["note_evaluation_precedente"]
    df["part_anciennete_sans_promotion"] = df["annees_depuis_la_derniere_promotion"] / (df["annees_dans_l_entreprise"] + 1)
    df["part_anciennete_dans_le_poste"] = df["annees_dans_le_poste_actuel"] / (df["annees_dans_l_entreprise"] + 1)
    df["duree_moyenne_par_employeur"] = df["annee_experience_totale"] / (df["nombre_experiences_precedentes"] + 1)
    df["revenu_par_annee_experience"] = df["revenu_mensuel"] / (df["annee_experience_totale"] + 1)
    return df


def encode_gender(value):
    """Renvoie 1 pour « M », 0 sinon."""
    if value == "M":
        return 1
    return 0


def encode_travel_frequency(value):
    return TRAVEL_FREQUENCY_ORDER[value]


def encode_qualitative_variables(df):
    """Encode le genre en 0/1, la fréquence de déplacement en rang, et les autres variables qualitatives en One-Hot."""
    df = df.copy()
    df["genre"] = df["genre"].apply(encode_gender)
    df["frequence_deplacement"] = df["frequence_deplacement"].apply(encode_travel_frequency)
    return pd.get_dummies(df, columns=ONE_HOT_COLUMNS, dtype=int)


def prepare_training_data(raw_dataset):
    """Construit X (variables explicatives encodées) et y (cible) à partir du jeu de données joint."""
    data = raw_dataset.drop(columns=CONSTANT_COLUMNS)
    data = add_features(data)
    y = data[TARGET]
    X = encode_qualitative_variables(data.drop(columns=TARGET))
    return X, y


def build_features(inputs, feature_columns):
    """Transforme des entrées brutes en matrice alignée sur les colonnes vues à l'entraînement.

    Une modalité absente des entrées donne une colonne One-Hot à 0.
    """
    data = add_features(inputs[MODEL_INPUT_COLUMNS])
    encoded = encode_qualitative_variables(data)
    return encoded.reindex(columns=feature_columns, fill_value=0)
