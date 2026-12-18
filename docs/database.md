# Base de données PostgreSQL

## Rôle de la base

La base a deux usages :

- **conserver le jeu de données complet** du projet 4 (table `employees`, 1 470 employés) ;
- **tracer chaque échange avec le modèle** : toute entrée reçue est d'abord enregistrée dans `prediction_inputs`,
  le modèle est appliqué aux valeurs relues en base, puis le résultat est enregistré dans `prediction_outputs`.
  L'entrée et le résultat sont validés dans la même transaction : si le modèle échoue, rien n'est enregistré.

## Schéma (UML)

```mermaid
erDiagram
    employees {
        int id_employee PK
        smallint age
        varchar genre
        int revenu_mensuel
        varchar statut_marital
        varchar departement
        varchar poste
        smallint "... 20 autres variables du modèle"
        smallint nombre_heures_travailless "constante"
        smallint nombre_employee_sous_responsabilite "constante"
        varchar ayant_enfants "constante"
        smallint a_quitte_l_entreprise "cible : 0 ou 1"
    }
    prediction_inputs {
        bigint id PK
        timestamptz created_at
        smallint age
        varchar genre
        int revenu_mensuel
        varchar "... 24 autres variables du modèle"
    }
    prediction_outputs {
        bigint id PK
        bigint input_id FK "unique"
        float probability
        smallint prediction "0 = reste, 1 = part"
        float threshold
        varchar model_version
        timestamptz created_at
    }
    prediction_inputs ||--o| prediction_outputs : "produit"
```

Les 27 variables attendues par le modèle sont définies une seule fois (`EmployeeFeaturesMixin` dans
`app/db/models.py`) et partagées par `employees` et `prediction_inputs` : une ligne du jeu de données peut être
rejouée telle quelle dans le modèle.

| Table | Contenu | Volume |
|---|---|---|
| `employees` | Jointure SIRH + évaluations + sondage, valeurs nettoyées (`"11 %"` → `11`, `"Oui"` → `1`) | 1 470 lignes |
| `prediction_inputs` | Une ligne par appel au modèle : les 27 variables reçues, horodatées | croît avec l'usage |
| `prediction_outputs` | Probabilité, classe, seuil et version du modèle, liés à l'entrée (relation 1-1) | idem |

Le seuil et la version du modèle sont stockés avec chaque résultat : une prédiction reste interprétable après
un réentraînement.

## Gestion des accès

`scripts/create_db.py` utilise deux rôles :

| Rôle | Variable | Droits |
|---|---|---|
| Administrateur | `ADMIN_DATABASE_URL` | création de la base, des tables et du rôle applicatif ; utilisé uniquement par le script |
| Applicatif (ex. `attrition_app`) | `DATABASE_URL` | `SELECT` sur `employees` ; `SELECT` et `INSERT` sur `prediction_inputs` et `prediction_outputs` |

Le rôle applicatif ne peut ni modifier le jeu de données, ni modifier ou supprimer l'historique des prédictions :
la traçabilité ne peut pas être altérée par l'API. Ces droits sont vérifiés par `tests/functional/test_database.py`
(`TestAccessControl`).

## Création

```bash
docker compose up -d --wait     # PostgreSQL 17 dans Docker, sur localhost:5433
python -m scripts.create_db
```

Le script est rejouable : la base et les tables ne sont créées que si elles manquent, le rôle applicatif est mis à
jour, et la table `employees` est rechargée à l'identique.

## Interroger les données

| Script | Usage |
|---|---|
| `python -m scripts.predict_employees 1 2 4` | Prédit pour des employés de la table `employees`, trace l'échange, affiche la prédiction et la réalité |
| `python -m scripts.query_predictions --limit 20` | Affiche les dernières prédictions (entrée + résultat) |
| `python -m scripts.query_predictions --csv data/examples/predictions.csv` | Exporte l'historique en CSV |
| `psql "postgresql://attrition_app:…@localhost:5433/attrition" -f sql/queries.sql` | Requêtes SQL d'exemple (historique, part de départs prédits, taux réel par département, contrôle de cohérence) |

`data/examples/predictions.csv` contient des exemples d'entrées et de sorties réelles du modèle.
