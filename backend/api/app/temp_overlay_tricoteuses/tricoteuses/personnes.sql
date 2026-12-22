-- Adaptateur temporaire : lake.{source}.personnes (format canutes) -> modèle `personnes`.
SELECT
    i.id,
    p.slug,
    p.nom,
    NULL AS nom_naissance,
    p.prenom,
    p.civilite,
    NULL AS genre,
    p.date_naissance,
    p.lieu_naissance,
    NULL AS code_insee_naissance,
    p.date_deces,
    p.profession,
    NULL AS photo_url,
    NULL AS created_at,
    NULL AS updated_at,
    NULL AS import_id,
    NULL AS source_hash
FROM lake.{source}.personnes p
JOIN memory.{schema}._id_personnes i ON i.uid = p.uid
