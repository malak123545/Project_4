# Modèle de prédiction de l'attrition

## Objectif

Estimer, pour un employé de TechNova Partners, la probabilité qu'il quitte l'entreprise, afin que les RH
puissent cibler leurs actions de rétention. Le modèle et son analyse viennent du projet 4
(`notebooks/analyse_attrition.ipynb`) ; ce dépôt le rend utilisable en production.

## Données

| Source | Fichier | Contenu |
|---|---|---|
| SIRH | `data/raw/extrait_sirh.csv` | âge, genre, revenu, poste, département, ancienneté… |
| Évaluations | `data/raw/extrait_eval.csv` | notes de satisfaction, notes d'évaluation, heures supplémentaires, augmentation |
| Sondage | `data/raw/extrait_sondage.csv` | formation, distance, éducation, déplacements, promotion, **cible** `a_quitte_l_entreprise` |

1 470 employés, 16,1 % de départs : les classes sont déséquilibrées.

## Chaîne de préparation (`app/ml/features.py`)

1. Nettoyage : `"E_12"` → `12`, `"11 %"` → `11`, `"Oui"/"Non"` → `1/0`.
2. Jointure des trois fichiers sur l'identifiant employé.
3. Suppression des trois colonnes constantes (`nombre_heures_travailless`, `nombre_employee_sous_responsabilite`,
   `ayant_enfants`).
4. Six variables calculées : `satisfaction_moyenne`, `evolution_note_evaluation`, `part_anciennete_sans_promotion`,
   `part_anciennete_dans_le_poste`, `duree_moyenne_par_employeur`, `revenu_par_annee_experience`.
5. Encodage : genre en 0/1, fréquence de déplacement en rang (0, 1, 2), One-Hot pour `statut_marital`,
   `departement`, `poste`, `domaine_etude`.

Résultat : 50 variables explicatives. À l'inférence, les colonnes sont réalignées sur celles de l'entraînement
(une modalité absente donne 0). Le test `test_gives_the_same_values_as_the_training_table` vérifie que la
préparation d'un employé isolé donne exactement la même ligne que la préparation du jeu complet.

## Modèle retenu (`app/ml/train.py`)

`StandardScaler` puis `LogisticRegression(class_weight="balanced", solver="saga", C=0.01, pénalité L2)`.

- Hyperparamètres : meilleure combinaison de la GridSearch du notebook (24 combinaisons, score
  *average precision*, validation croisée stratifiée à 5 plis). scikit-learn 1.10 remplace `C` par `alpha = 1 / C`.
- Seuil de décision : celui qui maximise le F1-score sur des probabilités obtenues en validation croisée sur le jeu
  d'apprentissage. Un employé est prédit « départ » quand sa probabilité atteint ce seuil.
- Pourquoi la régression logistique plutôt que la forêt aléatoire : à performance proche, elle généralise mieux
  (pas de sur-apprentissage : rappel d'apprentissage 0,62 contre 1,00 pour la forêt) et ses coefficients sont
  lisibles par les RH.

## Performances

Jeu de test : 20 % des données (294 employés dont 47 départs), découpage stratifié, `random_state=42`.

| Métrique (classe « départ ») | Valeur |
|---|---|
| Seuil de décision | 0,656 |
| Précision | 0,575 |
| Rappel | 0,489 |
| F1-score | 0,529 |
| Average precision | 0,547 (contre 0,160 pour un modèle qui ignore les variables) |

Ces chiffres reproduisent ceux du notebook (seuil 0,66, F1 0,53, average precision 0,55) : c'est vérifié par
`tests/functional/test_model_performance.py`, qui contrôle aussi que l'entraînement est reproductible.

**Lecture** : sur 10 alertes, environ 6 concernent un employé qui part réellement ; le modèle repère environ un
départ sur deux. C'est un outil d'aide au ciblage, pas une décision automatique.

## Limites

- Petit jeu de données (1 470 lignes) : les performances varient d'un découpage à l'autre.
- Le modèle n'a vu que les modalités présentes dans les données (9 postes, 3 départements…) : l'API refuse les autres.
- Les variables personnelles (genre, statut marital, âge) sont utilisées par le modèle : leur usage dans une décision
  RH doit être validé au regard du droit de la non-discrimination.

## Maintenance

### Versionner le modèle

`MODEL_VERSION` (`app/ml/train.py`) est enregistrée dans l'artefact et avec chaque prédiction en base
(`prediction_outputs.model_version`, avec le seuil utilisé). Toute prédiction reste ainsi rattachée au modèle qui l'a
produite.

### Protocole de mise à jour

À déclencher à chaque nouvel extrait RH, et au moins une fois par an :

1. Remplacer les fichiers de `data/raw/` par les nouveaux extraits (mêmes colonnes).
2. Sur une branche `feature/<sujet>`, lancer `python -m app.ml.train` et comparer les métriques affichées à
   celles du tableau ci-dessus.
3. Si les données ou le modèle changent, incrémenter `MODEL_VERSION` (mineure : réentraînement ; majeure :
   nouvelles variables ou nouvel algorithme) et mettre à jour les modalités de `app/schemas.py` si de nouvelles
   catégories apparaissent.
4. Adapter `tests/functional/test_model_performance.py` aux nouvelles valeurs de référence.
5. Ouvrir une pull request vers `develop` : la CI rejoue tous les tests. Après fusion dans `main`, poser un tag
   `vX.Y.Z`.
6. Recharger la table `employees` avec `python -m scripts.create_db`.

### Surveiller en production

La requête n° 2 de `sql/queries.sql` donne, par version du modèle, la part de départs prédits : une dérive nette
par rapport au taux observé à l'entraînement (≈ 16 %) signale un changement de population à analyser.
