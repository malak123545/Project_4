# API de prédiction de l'attrition — TechNova Partners

Proof of Concept réalisé pour Futurisys : mise en production du modèle de classification du projet 4, qui estime
la probabilité qu'un employé quitte l'entreprise. Le modèle est exposé par une API FastAPI documentée,
chaque échange avec le modèle est tracé dans PostgreSQL, et un pipeline GitHub Actions teste et livre le code.

## Sommaire

- [Architecture](#architecture)
- [Arborescence](#arborescence)
- [Installation](#installation)
- [Configuration](#configuration)
- [Base de données](#base-de-données)
- [Entraîner le modèle](#entraîner-le-modèle)
- [Lancer l'API (déploiement local)](#lancer-lapi-déploiement-local)
- [Utilisation](#utilisation)
- [Authentification et sécurisation](#authentification-et-sécurisation)
- [Tests et couverture](#tests-et-couverture)
- [CI/CD](#cicd)
- [Gestion de version](#gestion-de-version)
- [Choix techniques](#choix-techniques)
- [Documentation détaillée](#documentation-détaillée)

## Architecture

```mermaid
flowchart LR
    client["Client HTTP<br/>(Swagger, curl, script)"] -- "X-API-Key + profil JSON" --> api["API FastAPI<br/>validation Pydantic"]
    api -- "1. INSERT entrée" --> db[("PostgreSQL<br/>prediction_inputs")]
    db -- "2. relecture" --> api
    api -- "3. prédiction" --> model["Modèle<br/>models/model.joblib"]
    api -- "4. INSERT résultat" --> out[("PostgreSQL<br/>prediction_outputs")]
    api -- "id + probabilité + classe" --> client
    csv["data/raw/*.csv"] -- "create_db.py" --> emp[("PostgreSQL<br/>employees")]
    csv -- "train.py" --> model
```

1. Le client envoie le profil d'un employé (27 variables) avec sa clé d'API.
2. Pydantic valide types, modalités et échelles ; une entrée invalide est refusée (422) sans rien écrire.
3. L'entrée est enregistrée, le modèle est appliqué aux valeurs relues en base, le résultat est enregistré :
   l'ensemble forme une seule transaction.
4. L'API renvoie l'identifiant de l'échange, la probabilité de départ et la classe prédite.

## Arborescence

```
.
├── app/                     # code de production
│   ├── config.py            # configuration (variables d'environnement)
│   ├── main.py              # application FastAPI et endpoints
│   ├── schemas.py           # schémas Pydantic (validation, réponses)
│   ├── security.py          # authentification par clé d'API
│   ├── db/                  # modèles SQLAlchemy, session, enregistrement des échanges
│   └── ml/                  # préparation des données, entraînement, prédiction
├── scripts/                 # création de la base, interrogation, prédictions en lot
├── sql/queries.sql          # requêtes SQL d'exemple
├── data/raw/                # extraits RH du projet 4
├── data/examples/           # exemples d'entrées et de sorties du modèle (CSV)
├── models/                  # modèle entraîné (généré, non versionné)
├── notebooks/               # analyse exploratoire et modélisation du projet 4
├── tests/unit/              # tests unitaires
├── tests/functional/        # tests fonctionnels (PostgreSQL, modèle complet, API)
├── docs/                    # documentation technique
└── .github/workflows/       # pipeline CI/CD
```

## Installation

Prérequis : Python 3.14, Docker (avec Docker Compose) pour PostgreSQL 17, Git.

```bash
git clone https://github.com/malak123545/Project_4.git
cd Project_4
python3.14 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt      # requirements.txt seul suffit pour l'exécution
```

## Configuration

Toute la configuration passe par des variables d'environnement, lues aussi dans un fichier `.env` à la racine
(ignoré par Git). Partir du modèle :

```bash
cp .env.example .env
# puis remplacer chaque valeur <...>
```

| Variable | Rôle |
|---|---|
| `APP_ENV` | `dev`, `test` ou `prod` |
| `POSTGRES_PASSWORD` | mot de passe de l'administrateur `postgres` du conteneur Docker |
| `ADMIN_DATABASE_URL` | rôle PostgreSQL autorisé à créer bases et rôles ; utilisé uniquement par `create_db.py` |
| `DATABASE_URL` | connexion de l'API, avec le rôle applicatif aux droits restreints |
| `TEST_DATABASE_URL` | base dédiée aux tests, vidée à chaque lancement |
| `API_KEY` | clé attendue dans l'en-tête `X-API-Key` |
| `MODEL_PATH` | chemin du modèle (défaut : `models/model.joblib`) |

Générer une clé d'API : `python -c "import secrets; print(secrets.token_urlsafe(32))"`.

## Base de données

PostgreSQL 17 tourne dans un conteneur Docker (`docker-compose.yml`), exposé sur `localhost:5433` ; ses
données sont conservées dans un volume Docker.

```bash
docker compose up -d --wait                                        # démarre PostgreSQL
docker compose exec postgres createdb -U postgres attrition_test   # base des tests (une seule fois)
python -m scripts.create_db                                        # base attrition, tables, rôle, données
```

Le script crée la base et les tables, crée le rôle applicatif (lecture du jeu de données, lecture et ajout dans les
tables de traçabilité, rien d'autre) puis charge les 1 470 employés. Il est rejouable.

Schéma, gestion des accès et requêtes : [docs/database.md](docs/database.md).

## Entraîner le modèle

```bash
python -m app.ml.train
```

Reproduit le modèle final du notebook (régression logistique pondérée, seuil maximisant le F1) et l'enregistre
dans `models/model.joblib`, avec son seuil, la liste de ses variables et sa version. Les métriques du jeu de test
sont affichées. Détails : [docs/model.md](docs/model.md).

## Lancer l'API (déploiement local)

Hugging Face Spaces étant devenu payant, l'API est déployée localement :

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

- Swagger UI : <http://127.0.0.1:8000/docs>
- ReDoc : <http://127.0.0.1:8000/redoc>

L'API refuse de démarrer si le modèle n'a pas été entraîné. En production, lancer derrière un reverse proxy HTTPS
et avec plusieurs workers (`--workers 4`).

## Utilisation

| Méthode | Chemin | Clé | Rôle |
|---|---|---|---|
| `GET` | `/health` | non | État de l'API, version du modèle |
| `POST` | `/predict` | oui | Prédit le risque de départ d'un profil et trace l'échange |
| `GET` | `/predictions/{prediction_id}` | oui | Relit une prédiction passée |

```bash
curl -X POST http://127.0.0.1:8000/predict \
  -H "X-API-Key: $API_KEY" -H "Content-Type: application/json" \
  -d @profil.json
# {"prediction_id": 1, "probability": 0.821, "prediction": 1, "threshold": 0.656, "model_version": "1.0.0", ...}
```

Exemple complet de profil, contraintes de chaque champ et codes d'erreur : [docs/api.md](docs/api.md).

Scripts d'interaction avec les données et le modèle :

```bash
python -m scripts.predict_employees 1 2 4              # prédit pour des employés de la base, trace l'échange
python -m scripts.query_predictions --limit 20         # historique des prédictions
python -m scripts.query_predictions --csv export.csv   # export CSV
```

## Authentification et sécurisation

- **Clé d'API** : les endpoints de prédiction exigent l'en-tête `X-API-Key`, comparé en temps constant à `API_KEY`.
  Clé absente ou fausse : `401`. Aucune clé configurée côté serveur : `503`, tous les appels protégés sont refusés.
- **Secrets** : aucun secret dans le code ni dans le dépôt. Localement, `.env` (ignoré par Git) ; en CI, secrets
  d'environnement GitHub.
- **Moindre privilège en base** : l'API se connecte avec un rôle qui ne peut que lire le jeu de données et ajouter
  des lignes de traçabilité ; il ne peut ni modifier ni supprimer l'historique. Ces droits sont testés.
- **Validation stricte** : seules les modalités et échelles connues du modèle sont acceptées.
- **Requêtes SQL paramétrées** : SQLAlchemy et `psycopg.sql` (identifiants et littéraux échappés).
- **Données personnelles** : le jeu de données est fictif (projet pédagogique) ; avec des données réelles, la base
  contiendrait des données RH personnelles, à traiter selon le RGPD (durée de conservation, accès, information).

## Tests et couverture

```bash
pytest                                   # tous les tests
pytest tests/unit                        # tests unitaires seuls, sans PostgreSQL
pytest --cov --cov-report=term-missing --cov-report=html   # rapport de couverture (htmlcov/index.html)
```

- `tests/unit` : nettoyage et préparation des données, modèle et prédicteur, schémas Pydantic (cas limites et
  erreurs), authentification, codes d'erreur et documentation OpenAPI.
- `tests/functional` : reproduction des résultats du notebook, reproductibilité, création de la base et droits du
  rôle applicatif, traçabilité des échanges, scripts, parcours complet de l'API sur PostgreSQL.

Sans `TEST_DATABASE_URL`, les tests PostgreSQL sont ignorés avec un message explicite.

Dernier rapport de couverture (100 tests, 88 %) : [reports/coverage.txt](reports/coverage.txt). La CI publie à
chaque exécution le rapport XML et HTML en artefact.

## CI/CD

Fichier : [.github/workflows/ci-cd.yml](.github/workflows/ci-cd.yml).

| Déclencheur | Jobs | Environnement GitHub |
|---|---|---|
| push sur `feature/**`, pull request vers `develop` ou `main`, tag `v*` | Tests et couverture | `test` |
| push sur `develop` | Tests, puis livraison | `test`, puis `dev` |
| push sur `main` | Tests, puis livraison | `test`, puis `prod` |

- **Tests et couverture** : PostgreSQL de service, `pytest` avec couverture, rapport publié en artefact.
- **Livraison** : entraînement du modèle, démarrage de l'API et vérification (`/health` répond, `/predict` sans clé
  renvoie 401), puis publication du paquet de déploiement (code, modèle, scripts) en artefact, à installer sur le
  serveur local.

À configurer une fois dans GitHub (*Settings*) :

1. *Environments* : créer `test`, `dev` et `prod`, avec les secrets `TEST_DB_PASSWORD` (dans `test`) et
   `API_KEY` (dans `dev` et `prod`). Sur `prod`, ajouter une validation manuelle (*Required reviewers*).
2. *Branches* : protéger `main` et `develop` (pull request obligatoire, statut « Tests et couverture » requis) :
   aucune fusion sans tests au vert.

## Gestion de version

- `main` : production, versions taguées `vX.Y.Z` ;
- `develop` : intégration ;
- `feature/<sujet>` : une branche par fonctionnalité (`feature/model`, `feature/database`, `feature/api`,
  `feature/ci`, `feature/docs`).

Commits au format `type(scope): sujet`. Conventions complètes : [docs/standards.md](docs/standards.md).

## Choix techniques

| Besoin | Choix | Raison |
|---|---|---|
| API | FastAPI | Validation Pydantic native, documentation OpenAPI générée, tests simples avec `TestClient` |
| Validation | Pydantic | Types, modalités (`Literal`) et échelles déclarés à un seul endroit, reflétés dans Swagger |
| Base | PostgreSQL + SQLAlchemy 2 | ORM typé, relation entrée → résultat, gestion fine des droits par rôle |
| Modèle | Régression logistique pondérée | Meilleur compromis du projet 4 : généralise mieux que la forêt, coefficients lisibles |
| Configuration | pydantic-settings | Variables d'environnement typées, secrets masqués (`SecretStr`) |
| Tests | pytest, pytest-cov | Fixtures partagées (modèle entraîné, base de test), rapport de couverture |
| CI/CD | GitHub Actions | Environnements et secrets intégrés, PostgreSQL en service |

## Documentation détaillée

- [docs/model.md](docs/model.md) : données, préparation, modèle, performances, limites, protocole de mise à jour
- [docs/api.md](docs/api.md) : endpoints, contraintes des champs, exemples d'appels
- [docs/database.md](docs/database.md) : schéma UML, gestion des accès, requêtes
- [docs/standards.md](docs/standards.md) : standards de code, d'expérimentation ML et de versionnage
