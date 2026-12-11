-- =====================================================================
-- 10. AMENDEMENTS
-- =====================================================================

-- Correspondance des libellés (DENOUEMENTS.md § 4 et § 6).
CREATE TEMP TABLE DENOUEMENT_LIBELLES (
  CHAMBRE chambre, LIBELLE_SOURCE VARCHAR, STATUT statut_amendement
  , DENOUEMENT categorie_denouement, MOTIF_DENOUEMENT motif_denouement);
INSERT INTO DENOUEMENT_LIBELLES VALUES
  ('assemblee', 'Adopté', 'traite', 'adopte', NULL)
  , ('assemblee', 'Rejeté', 'traite', 'rejete', NULL)
  , ('assemblee', 'Non soutenu', 'traite', 'non_soutenu', NULL)
  , ('assemblee', 'Tombé', 'traite', 'tombe', NULL)
  , ('assemblee', 'Retiré', 'traite', 'retire', NULL)
  , ('assemblee', 'Retiré après publication', 'traite', 'retire', 'retire_apres_publication')
  , ('assemblee', 'Retiré avant publication', 'traite', 'retire', 'retire_avant_publication')
  , ('assemblee', 'Charge', 'traite', 'irrecevable', 'irrecevable_40_charge')
  , ('assemblee', 'Autre irrecevabilité 40', 'traite', 'irrecevable', 'irrecevable_40_autre')
  , ('assemblee', 'Gage', 'traite', 'irrecevable', 'irrecevable_gage')
  , ('assemblee', 'Crédits', 'traite', 'irrecevable', 'irrecevable_credits')
  , ('assemblee', 'LOLF', 'traite', 'irrecevable', 'irrecevable_lolf')
  , ('assemblee', 'Autres irr LOLF', 'traite', 'irrecevable', 'irrecevable_lolf_autre')
  , ('assemblee', 'LOLFSS', 'traite', 'irrecevable', 'irrecevable_lolfss')
  , ('assemblee', 'Autres irr LOLFSS', 'traite', 'irrecevable', 'irrecevable_lolfss_autre')
  , ('assemblee', 'Irr en première partie', 'traite', 'irrecevable', 'irrecevable_premiere_partie')
  , ('assemblee', 'Irr en seconde partie', 'traite', 'irrecevable', 'irrecevable_seconde_partie')
  , ('assemblee', 'Sous-amendement (98)', 'traite', 'irrecevable', 'irrecevable_98')
  , ('assemblee', 'Autre irrecevabilité', 'traite', 'irrecevable', 'irrecevable_autre')
  , ('assemblee', 'Cavalier (45)', 'traite', 'irrecevable', 'cavalier_45')
  , ('assemblee', 'Cavalier social', 'traite', 'irrecevable', 'cavalier_social')
  , ('assemblee', 'Cavalier budgétaire', 'traite', 'irrecevable', 'cavalier_budgetaire')
  , ('assemblee', 'Entonnoir (45)', 'traite', 'irrecevable', 'entonnoir_45')
  , ('assemblee', 'CMP (45)', 'traite', 'irrecevable', 'cmp_45')
  , ('assemblee', 'Satisfait ou inopérant (42)', 'traite', 'irrecevable', 'satisfait_inoperant_42')
  , ('assemblee', 'Domaine de la loi (41)', 'traite', 'irrecevable', 'domaine_loi_41')
  , ('assemblee', 'Disposition réglementaire (37)', 'traite', 'irrecevable', 'reglementaire_37')
  , ('assemblee', 'Champ de l''habilitation (38)', 'traite', 'irrecevable', 'habilitation_38')
  , ('assemblee', 'Injonction (20)', 'traite', 'irrecevable', 'injonction_20')
  , ('assemblee', 'Ordre du jour (48)', 'traite', 'irrecevable', 'ordre_du_jour_48')
  , ('assemblee', 'Ratification traité (53)', 'traite', 'irrecevable', 'ratification_53')
  , ('assemblee', 'Domaine loi organique (127)', 'traite', 'irrecevable', 'loi_organique_127')
  , ('assemblee', 'Hors champ', 'traite', 'irrecevable', 'hors_champ')
  , ('assemblee', 'Hors-délais', 'traite', 'irrecevable', 'hors_delais')
  , ('assemblee', 'Doublon', 'traite', 'autre', 'doublon')
  , ('assemblee', 'effacé', 'traite', 'autre', 'efface')
  , ('assemblee', 'A discuter', 'a_discuter', NULL, NULL)
  , ('assemblee', 'En traitement', 'en_traitement', NULL, NULL)
  , ('assemblee', 'En recevabilité', 'en_recevabilite', NULL, NULL)
  , ('assemblee', 'R', 'a_discuter', NULL, NULL)                       -- CHOIX : sens à vérifier
  , ('senat', 'adopte', 'traite', 'adopte', NULL)
  , ('senat', 'adopte_modifie', 'traite', 'adopte', 'adopte_modifie')
  , ('senat', 'rejete', 'traite', 'rejete', NULL)
  , ('senat', 'non_soutenu', 'traite', 'non_soutenu', NULL)
  , ('senat', 'cet_amendement_n''a_pas_été_soutenu', 'traite', 'non_soutenu', NULL)
  , ('senat', 'tombe', 'traite', 'tombe', NULL)
  , ('senat', 'retire', 'traite', 'retire', NULL)
  , ('senat', 'cet_amendement_est_retiré_avant_séance', 'traite', 'retire', 'retire_avant_seance')
  , ('senat', 'irrecevable', 'traite', 'irrecevable', NULL)
  , ('senat', 'satisfait', 'traite', 'autre', 'satisfait')
  , ('senat', 'recevable_art._40_c_/_lolf', 'a_discuter', NULL, NULL)
  , ('senat', 'en_attente_de_recevabilité_financière', 'en_recevabilite', NULL, NULL)
  , ('senat', NULL, 'a_discuter', NULL, NULL);                          -- CHOIX : sens inconnu

INSERT INTO REJETS
SELECT
'amendements' AS TABLE_CIBLE
, 'libellé de sort sans correspondance' AS MOTIF
, count(1) AS NB
FROM SRC_AMENDEMENTS AS AMD_SRC LEFT JOIN DENOUEMENT_LIBELLES AS LIBELLES
  ON CAST(LIBELLES.CHAMBRE AS VARCHAR) = AMD_SRC.CHAMBRE AND LIBELLES.LIBELLE_SOURCE IS NOT DISTINCT FROM AMD_SRC.SORT
WHERE LIBELLES.CHAMBRE IS NULL
UNION ALL
SELECT
'amendements' AS TABLE_CIBLE
, 'texte écarté ou inconnu' AS MOTIF
, count(1) AS NB
FROM SRC_AMENDEMENTS
WHERE TEXTE_REF NOT IN (SELECT ID_TEXTES.CODE_TEXTE FROM ID_TEXTES);

CREATE TEMP TABLE AMD AS
SELECT
coalesce(PUB.ID, nextval('amendements_id_seq')) AS ID
, AMD_SRC.ID AS CLAIR_ID
, AMD_SRC.CODE_AMENDEMENT
, TXT_ID.ID AS TEXTE_ID
, TXT_ID.DOSSIER_ID
       , CIB.ARTICLE_ID
, AMD_SRC.AMENDEMENT_PARENT_ID
       , ORG_EXAM.ID AS ORGANE_EXAMEN_ID
       , CASE WHEN AMD_SRC.CHAMBRE = 'assemblee' THEN CAST(regexp_extract(AMD_SRC.CODE_AMENDEMENT, 'D([0-9]+)N', 1) AS SMALLINT) END AS DELIBERATION
       , PERS.ID AS AUTEUR_ID
, GRP_ORG.ID AS GROUPE_ID
       , trim(AMD_SRC.NUMERO) AS NUMERO
, AMD_SRC.NUMERO_ORDRE
, vide_null(AMD_SRC.ARTICLE_VISE) AS ARTICLE_VISE
, AMD_SRC.ALINEA_NUMERO
       -- CHOIX : AN, législature close, statut ouvert => non examiné.
       , CASE WHEN LIBELLES.STATUT != 'traite' AND AMD_SRC.CHAMBRE = 'assemblee' AND PERIODE.DATE_FIN IS NOT NULL
            THEN 'traite' ELSE CAST(LIBELLES.STATUT AS VARCHAR) END AS STATUT
       , CASE WHEN LIBELLES.STATUT != 'traite' AND AMD_SRC.CHAMBRE = 'assemblee' AND PERIODE.DATE_FIN IS NOT NULL
            THEN 'autre' ELSE CAST(LIBELLES.DENOUEMENT AS VARCHAR) END AS DENOUEMENT
       , CASE WHEN LIBELLES.STATUT != 'traite' AND AMD_SRC.CHAMBRE = 'assemblee' AND PERIODE.DATE_FIN IS NOT NULL
            THEN 'non_examine' ELSE CAST(LIBELLES.MOTIF_DENOUEMENT AS VARCHAR) END AS MOTIF_DENOUEMENT
       , CAST(AMD_SRC.DATE_DEPOT AS DATE) AS DATE_DEPOT
, utc(AMD_SRC.DATE_SORT) AS DATE_DENOUEMENT
       , AMD_SRC.DISPOSITIF
, AMD_SRC.EXPOSE_SOMMAIRE
       -- Groupe de discussion : identifiant et position vont ensemble, sinon aucun des deux.
       , CASE WHEN AMD_SRC.POSITION_DISCUSSION_COMMUNE IS NOT NULL THEN TRY_CAST(AMD_SRC.ID_DISCUSSION_COMMUNE AS INTEGER) END AS DC_ID
       , CASE WHEN TRY_CAST(AMD_SRC.ID_DISCUSSION_COMMUNE AS INTEGER) IS NOT NULL THEN lower(AMD_SRC.POSITION_DISCUSSION_COMMUNE) END AS DC_POS
       , CASE WHEN AMD_SRC.POSITION_DISCUSSION_IDENTIQUE IS NOT NULL THEN TRY_CAST(AMD_SRC.ID_DISCUSSION_IDENTIQUE AS INTEGER) END AS DI_ID
       , CASE WHEN TRY_CAST(AMD_SRC.ID_DISCUSSION_IDENTIQUE AS INTEGER) IS NOT NULL THEN lower(AMD_SRC.POSITION_DISCUSSION_IDENTIQUE) END AS DI_POS
       , AMD_SRC.SEANCE_DISCUSSION_REF
, vide_null(AMD_SRC.TRI_AMENDEMENT) AS TRI_AMENDEMENT
       , AMD_SRC.CHAMBRE
, AMD_SRC.CREATED_AT
, AMD_SRC.UPDATED_AT
, md5(CAST(AMD_SRC AS VARCHAR)) AS SOURCE_HASH  -- hash de la ligne entière -- noqa: RF02
FROM SRC_AMENDEMENTS AS AMD_SRC
LEFT JOIN PUBLIE_AMENDEMENTS AS PUB
ON AMD_SRC.CODE_AMENDEMENT = PUB.CODE_AMENDEMENT
INNER JOIN ID_TEXTES AS TXT_ID
ON AMD_SRC.TEXTE_REF = TXT_ID.CODE_TEXTE
INNER JOIN TXT_OK AS TXT_CIBLE
ON TXT_ID.ID = TXT_CIBLE.ID
INNER JOIN ID_PERIODES AS PERIODE
ON TXT_CIBLE.PERIODE_ID = PERIODE.ID
INNER JOIN DENOUEMENT_LIBELLES AS LIBELLES
ON CAST(LIBELLES.CHAMBRE AS VARCHAR) = AMD_SRC.CHAMBRE AND LIBELLES.LIBELLE_SOURCE IS NOT DISTINCT FROM AMD_SRC.SORT
LEFT JOIN ID_CIBLES AS CIB
ON AMD_SRC.ID = CIB.CLAIR_ID
LEFT JOIN ID_ORGANES AS ORG_EXAM
ON ORG_EXAM.CODE_ORGANE = regexp_extract(AMD_SRC.CODE_AMENDEMENT, 'PO[0-9]+') AND AMD_SRC.CHAMBRE = 'assemblee'
LEFT JOIN ID_PERSONNES AS PERS
ON AMD_SRC.PARLEMENTAIRE_ID = PERS.CLAIR_ID
LEFT JOIN ID_ORGANES AS GRP_ORG
ON AMD_SRC.GROUPE_REF = GRP_ORG.CODE_ORGANE AND GRP_ORG.ORGANE_TYPE IN ('GP', 'GROUPESENAT');

INSERT INTO REJETS
SELECT
'amendements' AS TABLE_CIBLE
, 'groupe de discussion sans position, ou l''inverse (paire vidée)' AS MOTIF
, count(1) AS NB
FROM AMD AS AMEND INNER JOIN SRC_AMENDEMENTS AS AMD_SRC
ON AMEND.CLAIR_ID = AMD_SRC.ID
WHERE (AMD_SRC.ID_DISCUSSION_COMMUNE IS NULL) != (AMD_SRC.POSITION_DISCUSSION_COMMUNE IS NULL)
   OR (AMD_SRC.ID_DISCUSSION_IDENTIQUE IS NULL) != (AMD_SRC.POSITION_DISCUSSION_IDENTIQUE IS NULL)
UNION ALL
SELECT
'amendements' AS TABLE_CIBLE
, 'groupe politique inconnu (groupe_id vidé)' AS MOTIF
, count(1) AS NB
FROM AMD AS AMEND INNER JOIN SRC_AMENDEMENTS AS AMD_SRC
ON AMEND.CLAIR_ID = AMD_SRC.ID
WHERE AMD_SRC.GROUPE_REF IS NOT NULL AND AMEND.GROUPE_ID IS NULL
UNION ALL
SELECT
'amendements' AS TABLE_CIBLE
, 'parent écarté ou d''un autre texte (parent_id vidé)' AS MOTIF
, count(1) AS NB
FROM AMD AS AMEND LEFT JOIN AMD AS AMD_P
ON AMEND.AMENDEMENT_PARENT_ID = AMD_P.CLAIR_ID
WHERE AMEND.AMENDEMENT_PARENT_ID IS NOT NULL AND (AMD_P.ID IS NULL OR AMD_P.TEXTE_ID != AMEND.TEXTE_ID OR AMD_P.AMENDEMENT_PARENT_ID IS NOT NULL);

CREATE TEMP TABLE AMD_PARENT AS
SELECT
AMEND.ID
, AMD_P.ID AS PARENT_ID
FROM AMD AS AMEND INNER JOIN AMD AS AMD_P
ON AMEND.AMENDEMENT_PARENT_ID = AMD_P.CLAIR_ID
WHERE AMD_P.TEXTE_ID = AMEND.TEXTE_ID AND AMD_P.AMENDEMENT_PARENT_ID IS NULL;

-- Racines d'abord, puis sous-amendements (auto-référence : instructions séparées).
INSERT INTO AMENDEMENTS (ID, CODE_AMENDEMENT, TEXTE_ID, DOSSIER_ID, ARTICLE_ID, PARENT_ID, ORGANE_EXAMEN_ID, DELIBERATION
                         , AUTEUR_ID, GROUPE_ID, NUMERO, NUMERO_ORDRE, ARTICLE_VISE, ALINEA_NUMERO
                         , STATUT, DENOUEMENT, MOTIF_DENOUEMENT, DATE_DEPOT, DATE_DENOUEMENT
                         , EST_RACINE, PARENT_DOIT_ETRE_RACINE, DISPOSITIF, EXPOSE_SOMMAIRE
                         , DISCUSSION_COMMUNE_ID, DISCUSSION_IDENTIQUE_ID, POSITION_COMMUNE, POSITION_IDENTIQUE
                         , CREATED_AT, UPDATED_AT, IMPORT_ID, SOURCE_HASH)
SELECT
AMEND.ID
, AMEND.CODE_AMENDEMENT
, AMEND.TEXTE_ID
, AMEND.DOSSIER_ID
, AMEND.ARTICLE_ID
, NULL AS PARENT_ID
, AMEND.ORGANE_EXAMEN_ID
, AMEND.DELIBERATION
       , AMEND.AUTEUR_ID
, AMEND.GROUPE_ID
, AMEND.NUMERO
, AMEND.NUMERO_ORDRE
, AMEND.ARTICLE_VISE
, AMEND.ALINEA_NUMERO
       , AMEND.STATUT
, AMEND.DENOUEMENT
, AMEND.MOTIF_DENOUEMENT
, AMEND.DATE_DEPOT
, AMEND.DATE_DENOUEMENT
       , TRUE AS EST_RACINE
, NULL AS PARENT_DOIT_ETRE_RACINE
, AMEND.DISPOSITIF
, AMEND.EXPOSE_SOMMAIRE
       , AMEND.DC_ID
, AMEND.DI_ID
, AMEND.DC_POS
, AMEND.DI_POS
       , utc(AMEND.CREATED_AT) AS CREATED_AT
, utc(greatest(AMEND.CREATED_AT, AMEND.UPDATED_AT)) AS UPDATED_AT
, IMP.ID AS IMPORT_ID
, AMEND.SOURCE_HASH
FROM AMD AS AMEND LEFT JOIN AMD_PARENT AS PARENT
ON AMEND.ID = PARENT.ID LEFT JOIN ID_IMPORTS AS IMP
ON AMEND.CHAMBRE = IMP.CHAMBRE
WHERE PARENT.PARENT_ID IS NULL;

INSERT INTO AMENDEMENTS (ID, CODE_AMENDEMENT, TEXTE_ID, DOSSIER_ID, ARTICLE_ID, PARENT_ID, ORGANE_EXAMEN_ID, DELIBERATION
                         , AUTEUR_ID, GROUPE_ID, NUMERO, NUMERO_ORDRE, ARTICLE_VISE, ALINEA_NUMERO
                         , STATUT, DENOUEMENT, MOTIF_DENOUEMENT, DATE_DEPOT, DATE_DENOUEMENT
                         , EST_RACINE, PARENT_DOIT_ETRE_RACINE, DISPOSITIF, EXPOSE_SOMMAIRE
                         , DISCUSSION_COMMUNE_ID, DISCUSSION_IDENTIQUE_ID, POSITION_COMMUNE, POSITION_IDENTIQUE
                         , CREATED_AT, UPDATED_AT, IMPORT_ID, SOURCE_HASH)
SELECT
AMEND.ID
, AMEND.CODE_AMENDEMENT
, AMEND.TEXTE_ID
, AMEND.DOSSIER_ID
, AMEND.ARTICLE_ID
, PARENT.PARENT_ID
, AMEND.ORGANE_EXAMEN_ID
, AMEND.DELIBERATION
       , AMEND.AUTEUR_ID
, AMEND.GROUPE_ID
, AMEND.NUMERO
, AMEND.NUMERO_ORDRE
, AMEND.ARTICLE_VISE
, AMEND.ALINEA_NUMERO
       , AMEND.STATUT
, AMEND.DENOUEMENT
, AMEND.MOTIF_DENOUEMENT
, AMEND.DATE_DEPOT
, AMEND.DATE_DENOUEMENT
       , FALSE AS EST_RACINE
, TRUE AS PARENT_DOIT_ETRE_RACINE
, AMEND.DISPOSITIF
, AMEND.EXPOSE_SOMMAIRE
       , AMEND.DC_ID
, AMEND.DI_ID
, AMEND.DC_POS
, AMEND.DI_POS
       , utc(AMEND.CREATED_AT) AS CREATED_AT
, utc(greatest(AMEND.CREATED_AT, AMEND.UPDATED_AT)) AS UPDATED_AT
, IMP.ID AS IMPORT_ID
, AMEND.SOURCE_HASH
FROM AMD AS AMEND INNER JOIN AMD_PARENT AS PARENT
ON AMEND.ID = PARENT.ID LEFT JOIN ID_IMPORTS AS IMP
ON AMEND.CHAMBRE = IMP.CHAMBRE;
CREATE TEMP TABLE ID_AMENDEMENTS AS SELECT
CLAIR_ID
, ID
, DOSSIER_ID
, TEXTE_ID
, CHAMBRE
FROM AMD;

INSERT INTO AMENDEMENT_COSIGNATAIRES (AMENDEMENT_ID, PERSONNE_ID, DOSSIER_ID, IMPORT_ID)
SELECT
ID_AMD.ID
, PERS.ID AS PERSONNE_ID
, ID_AMD.DOSSIER_ID
, IMP.ID AS IMPORT_ID
FROM SRC_COSIGNATAIRES AS COSIGN
INNER JOIN ID_AMENDEMENTS AS ID_AMD
ON COSIGN.AMENDEMENT_ID = ID_AMD.CLAIR_ID
INNER JOIN ID_PERSONNES AS PERS
ON COSIGN.PARLEMENTAIRE_ID = PERS.CLAIR_ID
LEFT JOIN ID_IMPORTS AS IMP
ON ID_AMD.CHAMBRE = IMP.CHAMBRE;
