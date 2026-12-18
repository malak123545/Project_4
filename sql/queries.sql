-- Requêtes d'exemple sur la base attrition.
-- Usage : psql "postgresql://attrition_app:<mot_de_passe>@localhost:5433/attrition" -f sql/queries.sql

-- 1. Les 10 dernières prédictions, entrée et résultat
SELECT i.id, i.created_at, i.poste, i.age, i.heure_supplementaires,
       o.probability, o.prediction, o.threshold, o.model_version
FROM prediction_inputs AS i
JOIN prediction_outputs AS o ON o.input_id = i.id
ORDER BY i.id DESC
LIMIT 10;

-- 2. Nombre de prédictions et part de départs prédits, par version du modèle
SELECT o.model_version,
       count(*) AS nb_predictions,
       round(avg(o.prediction) * 100, 1) AS part_departs_predits_pct
FROM prediction_outputs AS o
GROUP BY o.model_version
ORDER BY o.model_version;

-- 3. Probabilité moyenne de départ prédite par poste
SELECT i.poste,
       count(*) AS nb_predictions,
       round(avg(o.probability)::numeric, 2) AS probabilite_moyenne
FROM prediction_inputs AS i
JOIN prediction_outputs AS o ON o.input_id = i.id
GROUP BY i.poste
ORDER BY probabilite_moyenne DESC;

-- 4. Taux de départ réel dans le jeu de données, par département
SELECT departement,
       count(*) AS effectif,
       round(avg(a_quitte_l_entreprise) * 100, 1) AS taux_attrition_pct
FROM employees
GROUP BY departement
ORDER BY taux_attrition_pct DESC;

-- 5. Entrées enregistrées sans résultat (doit toujours renvoyer 0 ligne)
SELECT i.id
FROM prediction_inputs AS i
LEFT JOIN prediction_outputs AS o ON o.input_id = i.id
WHERE o.id IS NULL;
