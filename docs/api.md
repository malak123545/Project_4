# Documentation de l'API

La documentation interactive est générée par FastAPI à partir du code :

- Swagger UI : <http://localhost:8000/docs> (bouton *Authorize* pour saisir la clé) ;
- ReDoc : <http://localhost:8000/redoc> ;
- schéma OpenAPI : <http://localhost:8000/openapi.json>.

## Endpoints

| Méthode | Chemin | Clé requise | Rôle | Réponses |
|---|---|---|---|---|
| `GET` | `/health` | non | État de l'API et version du modèle chargé | 200 |
| `POST` | `/predict` | oui | Enregistre le profil, prédit, enregistre le résultat | 201, 401, 422, 503 |
| `GET` | `/predictions/{prediction_id}` | oui | Relit une prédiction passée (entrée + résultat) | 200, 401, 404, 422, 503 |

## Authentification

Chaque appel protégé porte l'en-tête `X-API-Key`. La valeur attendue est lue dans la variable d'environnement
`API_KEY` (jamais dans le code). La comparaison se fait en temps constant (`secrets.compare_digest`).

| Situation | Code |
|---|---|
| En-tête absent ou clé fausse | `401` |
| `API_KEY` non configurée sur le serveur | `503` : tous les appels protégés sont refusés |

## Données d'entrée (`EmployeeFeatures`)

27 champs, tous obligatoires. Les modalités et échelles acceptées sont celles du jeu d'entraînement.

| Champ | Type | Contrainte |
|---|---|---|
| `age` | entier | 18 à 70 |
| `genre` | texte | `F`, `M` |
| `revenu_mensuel` | entier | > 0 |
| `statut_marital` | texte | `Célibataire`, `Divorcé(e)`, `Marié(e)` |
| `departement` | texte | `Commercial`, `Consulting`, `Ressources Humaines` |
| `poste` | texte | `Assistant de Direction`, `Cadre Commercial`, `Consultant`, `Directeur Technique`, `Manager`, `Représentant Commercial`, `Ressources Humaines`, `Senior Manager`, `Tech Lead` |
| `nombre_experiences_precedentes` | entier | ≥ 0 |
| `annee_experience_totale` | entier | ≥ 0 |
| `annees_dans_l_entreprise` | entier | ≥ 0, ≤ `annee_experience_totale` |
| `annees_dans_le_poste_actuel` | entier | ≥ 0, ≤ `annees_dans_l_entreprise` |
| `annees_depuis_la_derniere_promotion` | entier | ≥ 0, ≤ `annees_dans_l_entreprise` |
| `annes_sous_responsable_actuel` | entier | ≥ 0, ≤ `annees_dans_l_entreprise` |
| `satisfaction_employee_environnement`, `_nature_travail`, `_equipe`, `_equilibre_pro_perso` | entier | 1 à 4 |
| `note_evaluation_precedente`, `note_evaluation_actuelle` | entier | 1 à 4 |
| `niveau_hierarchique_poste` | entier | 1 à 5 |
| `niveau_education` | entier | 1 à 5 |
| `heure_supplementaires` | entier | 0 ou 1 |
| `augementation_salaire_precedente` | entier | 0 à 100 (en %) |
| `nombre_participation_pee` | entier | 0 à 3 |
| `nb_formations_suivies` | entier | ≥ 0 |
| `distance_domicile_travail` | entier | ≥ 0 (km) |
| `domaine_etude` | texte | `Autre`, `Entrepreunariat`, `Infra & Cloud`, `Marketing`, `Ressources Humaines`, `Transformation Digitale` |
| `frequence_deplacement` | texte | `Aucun`, `Occasionnel`, `Frequent` |

Une entrée invalide reçoit un `422` qui désigne le champ fautif ; elle n'est pas enregistrée en base.

## Exemples d'appels

```bash
export API_KEY=<votre clé>

curl http://localhost:8000/health
# {"status":"ok","model_version":"1.0.0"}

curl -X POST http://localhost:8000/predict \
  -H "X-API-Key: $API_KEY" -H "Content-Type: application/json" \
  -d '{"age": 41, "genre": "F", "revenu_mensuel": 5993, "statut_marital": "Célibataire",
       "departement": "Commercial", "poste": "Cadre Commercial", "nombre_experiences_precedentes": 8,
       "annee_experience_totale": 8, "annees_dans_l_entreprise": 6, "annees_dans_le_poste_actuel": 4,
       "satisfaction_employee_environnement": 2, "note_evaluation_precedente": 3,
       "niveau_hierarchique_poste": 2, "satisfaction_employee_nature_travail": 4,
       "satisfaction_employee_equipe": 1, "satisfaction_employee_equilibre_pro_perso": 1,
       "note_evaluation_actuelle": 3, "heure_supplementaires": 1, "augementation_salaire_precedente": 11,
       "nombre_participation_pee": 0, "nb_formations_suivies": 0, "distance_domicile_travail": 1,
       "niveau_education": 2, "domaine_etude": "Infra & Cloud", "frequence_deplacement": "Occasionnel",
       "annees_depuis_la_derniere_promotion": 0, "annes_sous_responsable_actuel": 5}'
# 201 {"prediction_id": 1, "probability": 0.821, "prediction": 1, "threshold": 0.656, "model_version": "1.0.0", "created_at": "…"}

curl -H "X-API-Key: $API_KEY" http://localhost:8000/predictions/1
# 200 {"prediction_id": 1, …, "input": {…27 champs…}}
```

Depuis Python :

```python
import httpx2 as httpx  # ou requests

response = httpx.post(
    "http://localhost:8000/predict",
    json=profil,  # dictionnaire des 27 champs
    headers={"X-API-Key": api_key},
)
response.raise_for_status()
print(response.json()["probability"])
```
