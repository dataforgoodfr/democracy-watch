-- Adaptateur temporaire : lake.{source}.dossiers (format canutes) -> modèle `dossiers`.
-- statut « close » -> « clos » ; denouement désaccentué ; procedure_libelle -> enum.
SELECT
    i.id,
    d.uid AS code_dossier,
    CASE
        WHEN d.procedure_libelle ILIKE '%constitutionnelle%' THEN 'loi_constitutionnelle'
        WHEN d.procedure_libelle ILIKE '%organique%' THEN 'loi_organique'
        WHEN d.procedure_libelle ILIKE '%ratification%' THEN 'ratification_traite'
        WHEN d.procedure_libelle ILIKE '%finances rectificative%' THEN 'loi_finances_rectificative'
        WHEN d.procedure_libelle ILIKE '%finances de l''année%' THEN 'loi_finances'
        WHEN d.procedure_libelle ILIKE '%financement de la sécurité sociale%' THEN 'loi_financement_secu'
        WHEN d.procedure_libelle ILIKE '%approbation des comptes%' THEN 'loi_approbation_comptes'
        WHEN d.procedure_libelle ILIKE '%article 11%' THEN 'loi_referendum_art11'
        ELSE 'loi_ordinaire'
    END AS procedure_dossier,
    d.titre,
    NULL AS titre_court,
    CASE WHEN d.statut = 'close' THEN 'clos' ELSE d.statut END AS statut,
    translate(d.denouement, 'é', 'e') AS denouement,
    d.date_depot,
    d.date_promulgation AS date_denouement,
    NULL AS loi_numero,
    NULL AS loi_titre,
    NULL AS loi_date_jo,
    NULL AS url_legifrance,
    d.etape_code,
    d.etape_libelle,
    d.derniere_decision,
    d.date_dernier_acte,
    d.date_prochain_acte,
    cf.id AS commission_fond_id,
    NULL AS created_at,
    NULL AS updated_at,
    NULL AS import_id,
    NULL AS source_hash
FROM lake.{source}.dossiers d
JOIN memory.{schema}._id_dossiers i ON i.uid = d.uid
LEFT JOIN memory.{schema}._id_organes cf ON cf.uid = d.commission_saisie_au_fond_uid
