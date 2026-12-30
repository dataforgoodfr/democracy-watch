-- Adaptateur temporaire : lake.{source}.articles (format canutes) -> modèle `articles`.
-- `document_uid` du brut correspond au `uid` des textes.
SELECT
    i.id,
    t.id AS texte_id,
    a.rang::SMALLINT AS ordre,
    NULL AS ordre_ref,
    -- Rang dans le texte, unique : sans lui `code_article` et `ordre_articles` sont NULL (500).
    row_number() OVER (PARTITION BY a.document_uid ORDER BY a.rang, a.item_id)::SMALLINT
        AS ordre_place,
    false AS est_emplacement,
    coalesce(a.supprime, false) AS est_supprime,
    a.numero,
    a.libelle,
    a.contenu,
    a.alineas,
    NULL AS created_at,
    NULL AS updated_at,
    NULL AS import_id
FROM lake.{source}.articles a
JOIN memory.{schema}._id_articles i
    ON i.document_uid = a.document_uid AND i.item_id = a.item_id
LEFT JOIN memory.{schema}._id_textes t ON t.uid = a.document_uid
