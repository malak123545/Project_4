# Standards de code et d'expérimentation ML

## Code

- Python 3.14, dépendances figées dans `requirements.txt` (exécution) et `requirements-dev.txt` (tests).
- Une responsabilité par module : préparation (`app/ml/features.py`), entraînement (`app/ml/train.py`),
  inférence (`app/ml/predictor.py`), persistance (`app/db/`), exposition (`app/main.py`, `app/schemas.py`,
  `app/security.py`).
- Identifiants en anglais, documentation (docstrings, docs) en français. Les noms de colonnes du jeu de données
  sont conservés tels quels, fautes comprises (`augementation_salaire_precedente`, `annes_sous_responsable_actuel`),
  pour rester alignés avec les extraits RH.
- Aucun secret dans le code ni dans le dépôt : configuration par variables d'environnement (`app/config.py`),
  fichier `.env` local ignoré par Git, secrets GitHub dans la CI.
- Tests écrits avant le code (TDD) ; tests unitaires dans `tests/unit`, tests qui sollicitent PostgreSQL ou le
  modèle complet dans `tests/functional`.

## Expérimentation ML

- **Reproductibilité** : graine unique `RANDOM_STATE = 42` pour le découpage, la validation croisée et le solveur.
  Deux entraînements successifs donnent le même seuil et les mêmes métriques (test `test_training_is_reproducible`).
- **Pas de fuite de données** : le seuil est choisi en validation croisée sur le seul jeu d'apprentissage ; le jeu de
  test (20 %, stratifié) ne sert qu'à la mesure finale.
- **Métriques** : la classe d'intérêt (départ) est minoritaire ; on suit précision, rappel, F1 et *average precision*
  sur cette classe, jamais l'*accuracy* seule. Toute nouvelle version est comparée à un modèle qui ignore les
  variables (average precision = taux de départ).
- **Exploration dans le notebook, production dans `app/`** : une piste explorée dans
  `notebooks/analyse_attrition.ipynb` n'entre en production qu'une fois reprise dans `app/ml/` avec ses tests.
- **Traçabilité** : chaque prédiction est enregistrée avec la version du modèle et le seuil utilisés.

## Git

| Branche | Rôle |
|---|---|
| `main` | Version de production ; chaque livraison est taguée `vX.Y.Z` |
| `develop` | Intégration ; livrée automatiquement sur l'environnement `dev` |
| `feature/<sujet>` | Une fonctionnalité (ex. `feature/api`), fusionnée dans `develop` par pull request |

- Messages de commit : `type(scope): sujet` (`feat`, `fix`, `test`, `refactor`, `docs`, `ci`, `chore`…), en français.
- Fusion par pull request uniquement, après passage au vert du job « Tests et couverture ».
- Versions sémantiques : majeure = contrat d'API incompatible ou nouveau modèle, mineure = fonctionnalité ou
  réentraînement, correctif = correction sans changement de contrat.
