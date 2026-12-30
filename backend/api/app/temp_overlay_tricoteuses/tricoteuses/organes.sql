-- Adaptateur temporaire : lake.{source}.organes (format canutes) -> modèle `organes`.
-- En attente de la publication du schéma conforme dans le lac.
SELECT
    i.id,
    o.uid AS code_organe,
    o.type AS organe_type,
    o.chambre,
    NULL AS parent_id,
    o.nom,
    o.nom_court,
    NULL AS nom_precedent,
    NULL AS nom_court_precedent,
    o.date_debut,
    o.date_fin,
    NULL AS created_at,
    NULL AS updated_at,
    NULL AS import_id,
    NULL AS source_hash
FROM lake.{source}.organes o
JOIN memory.{schema}._id_organes i ON i.uid = o.uid
