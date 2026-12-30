-- Adaptateur temporaire : lake.{source}.groupes_politiques (format canutes) -> modèle.
SELECT
    o.id AS organe_id,
    lo.type AS organe_type,
    g.couleur,
    NULL AS logo_url,
    NULL AS position_politique,
    NULL AS created_at,
    NULL AS updated_at,
    NULL AS import_id
FROM lake.{source}.groupes_politiques g
JOIN memory.{schema}._id_organes o ON o.uid = g.organe_uid
JOIN lake.{source}.organes lo ON lo.uid = g.organe_uid
