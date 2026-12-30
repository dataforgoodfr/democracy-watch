-- Adaptateur temporaire : lake.{source}.textes (format canutes) -> modèle `textes`.
SELECT
    i.id,
    t.uid AS code_texte,
    d.id AS dossier_id,
    NULL AS periode_legislative_id,
    'assemblee' AS chambre,
    t.nature,
    try_cast(t.numero AS SMALLINT) AS numero,
    t.rang_dans_dossier::SMALLINT AS ordre_dossier,
    NULL AS titre,
    NULL AS texte_source_id,
    t.date_depot,
    NULL AS created_at,
    NULL AS updated_at,
    NULL AS import_id,
    NULL AS source_hash
FROM lake.{source}.textes t
JOIN memory.{schema}._id_textes i ON i.uid = t.uid
LEFT JOIN memory.{schema}._id_dossiers d ON d.uid = t.dossier_uid
