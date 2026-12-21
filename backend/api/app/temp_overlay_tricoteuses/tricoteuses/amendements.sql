-- Adaptateur temporaire : lake.{source}.amendements (format canutes) -> modèle `amendements`.
-- `article_vise` (« ART. 42 ») est rapproché de `articles.numero` du même texte ;
-- les placements (« APRÈS ART. … », « ART. ADDITIONNEL … ») restent sans article.
SELECT
    i.id,
    a.uid AS code_amendement,
    tx.id AS texte_id,
    dd.id AS dossier_id,
    ar.id AS article_id,
    pa.id AS parent_id,
    ex.id AS organe_examen_id,
    NULL AS deliberation,
    CASE WHEN a.type_auteur = 'Député' THEN au.id END AS auteur_id,
    ao.id AS auteur_organe_id,
    gr.id AS groupe_id,
    a.numero,
    a.numero_ordre,
    a.article_vise,
    a.alinea_numero,
    a.statut,
    a.denouement,
    a.motif_denouement,
    a.date_depot,
    a.date_denouement,
    a.parent_uid IS NULL AS est_racine,
    NULL AS parent_doit_etre_racine,
    coalesce(a.dispositif, a.dispositif_html) AS dispositif,
    coalesce(a.expose_sommaire, a.expose_sommaire_html) AS expose_sommaire,
    a.discussion_commune_id,
    a.discussion_identique_id,
    a.position_commune,
    a.position_identique,
    NULL AS created_at,
    NULL AS updated_at,
    NULL AS import_id,
    NULL AS source_hash
FROM lake.{source}.amendements a
JOIN memory.{schema}._id_amendements i ON i.uid = a.uid
LEFT JOIN memory.{schema}._id_textes tx ON tx.uid = a.texte_uid
LEFT JOIN memory.{schema}._id_dossiers dd ON dd.uid = a.dossier_uid
LEFT JOIN memory.{schema}._id_articles ar
    ON ar.document_uid = a.texte_uid
    AND ar.numero_norm = upper(regexp_extract(a.article_vise, 'ART\.\s*(.+)$', 1))
LEFT JOIN memory.{schema}._id_amendements pa ON pa.uid = a.parent_uid
LEFT JOIN memory.{schema}._id_organes ex ON ex.uid = a.organe_examen_uid
LEFT JOIN memory.{schema}._id_personnes au ON au.uid = a.auteur_uid
LEFT JOIN memory.{schema}._id_organes ao ON ao.uid = a.auteur_organe_uid
LEFT JOIN memory.{schema}._id_organes gr ON gr.uid = a.groupe_uid
