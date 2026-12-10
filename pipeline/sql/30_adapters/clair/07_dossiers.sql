-- =====================================================================
-- 7. DOSSIERS
-- =====================================================================

-- Code de procédure source -> procedure_parlementaire. AN : codes
-- numériques (procedureParlementaire.code, base canutes) ; Sénat : codes de
-- dosleg_typloi en majuscules (base canutes, schéma senat). Les libellés que
-- clair donne aux codes Sénat ne sont pas repris : plusieurs sont faux
-- (PJLR = finances rectificative, PJLG = règlement, PPRE = règlement du
-- Sénat, MREF = motion référendaire).
CREATE TEMP TABLE PROCEDURE_CODES (CODE VARCHAR PRIMARY KEY, PROCEDURE_DOSSIER procedure_parlementaire NOT NULL);
INSERT INTO PROCEDURE_CODES VALUES
  -- AN
  ('1', 'loi_ordinaire'), ('2', 'loi_ordinaire'), ('3', 'loi_finances'), ('4', 'loi_financement_secu')
  , ('5', 'loi_organique'), ('6', 'ratification_traite'), ('7', 'loi_constitutionnelle'), ('8', 'resolution')
  , ('9', 'commission_enquete'), ('10', 'mission_information'), ('11', 'declaration_gouvernement')
  , ('12', 'message_president_republique'), ('13', 'engagement_responsabilite')
  , ('14', 'responsabilite_penale_president'), ('15', 'immunite'), ('16', 'petition'), ('17', 'motion_referendaire')
  , ('19', 'rapport_information'), ('20', 'allocution_president_assemblee'), ('21', 'loi_finances_rectificative')
  , ('22', 'resolution_34_1'), ('23', 'loi_referendum_art11'), ('33', 'loi_approbation_comptes')
  -- Sénat (cadr = loi-cadre, orie = loi d'orientation : lois ordinaires)
  , ('CADR', 'loi_ordinaire'), ('CVN', 'ratification_traite'), ('DAPE', 'prerogatives_commission_enquete')
  , ('ENQ', 'commission_enquete'), ('MREF', 'motion_referendaire'), ('ORIE', 'loi_ordinaire')
  , ('PAC', 'resolution_europeenne'), ('PFSR', 'loi_financement_secu_rectificative'), ('PJFS', 'loi_financement_secu')
  , ('PJL', 'loi_ordinaire'), ('PJLC', 'loi_constitutionnelle'), ('PJLF', 'loi_finances')
  , ('PJLG', 'loi_approbation_comptes'), ('PJLO', 'loi_organique'), ('PJLR', 'loi_finances_rectificative')
  , ('PPL', 'loi_ordinaire'), ('PPLC', 'loi_constitutionnelle'), ('PPLO', 'loi_organique'), ('PPRA', 'resolution')
  , ('PPRE', 'resolution_reglement'), ('PPRO', 'loi_programmation'), ('PPRP', 'resolution_34_1')
  , ('PROG', 'loi_programmation'), ('REFE', 'loi_referendum_art11');

INSERT INTO REJETS
SELECT
'dossiers' AS TABLE_CIBLE
, 'code de procédure sans correspondance (procédure vidée) : ' || trim(PROCEDURE_CODE) AS MOTIF
, count(1) AS NB
FROM SRC_DOSSIERS
WHERE vide_null(PROCEDURE_CODE) IS NOT NULL AND upper(trim(PROCEDURE_CODE)) NOT IN (SELECT PROCEDURE_CODES.CODE FROM PROCEDURE_CODES)
GROUP BY trim(PROCEDURE_CODE);

INSERT INTO DOSSIERS (ID, CODE_DOSSIER, PROCEDURE_DOSSIER, TITRE, TITRE_COURT, STATUT, DENOUEMENT, DATE_DEPOT
                      , DATE_DENOUEMENT, LOI_NUMERO, LOI_TITRE, LOI_DATE_JO, URL_LEGIFRANCE
                      , CREATED_AT, UPDATED_AT, IMPORT_ID, SOURCE_HASH)
SELECT
coalesce(PUB.ID, nextval('dossiers_id_seq')) AS ID
, DOSS_SRC.CODE_DOSSIER
, CODE_PROC.PROCEDURE_DOSSIER
, trim(DOSS_SRC.TITRE) AS TITRE
, vide_null(DOSS_SRC.TITRE_COURT) AS TITRE_COURT
       , CASE WHEN DOSS_SRC.ETAT = 'en_cours' THEN 'en_cours' ELSE 'clos' END AS STATUT
       , CASE WHEN DOSS_SRC.ETAT != 'en_cours' THEN DOSS_SRC.ETAT END AS DENOUEMENT
       , CAST(DOSS_SRC.DATE_DEPOT AS DATE) AS DATE_DEPOT
, CAST(DOSS_SRC.DATE_ADOPTION AS DATE) AS DATE_DENOUEMENT
       , vide_null(DOSS_SRC.LOI_NUMERO) AS LOI_NUMERO
, vide_null(DOSS_SRC.LOI_TITRE) AS LOI_TITRE
, CAST(DOSS_SRC.LOI_DATE_JO AS DATE) AS LOI_DATE_JO
, vide_null(DOSS_SRC.URL_LEGIFRANCE) AS URL_LEGIFRANCE
       , utc(DOSS_SRC.CREATED_AT) AS CREATED_AT
, utc(greatest(DOSS_SRC.CREATED_AT, DOSS_SRC.UPDATED_AT)) AS UPDATED_AT
       , IMP.ID AS IMPORT_ID
, md5(CAST(DOSS_SRC AS VARCHAR)) AS SOURCE_HASH  -- hash de la ligne entière -- noqa: RF02
FROM SRC_DOSSIERS AS DOSS_SRC
LEFT JOIN PUBLIE_DOSSIERS AS PUB
ON DOSS_SRC.CODE_DOSSIER = PUB.CODE_DOSSIER
LEFT JOIN PROCEDURE_CODES AS CODE_PROC
ON CODE_PROC.CODE = upper(trim(DOSS_SRC.PROCEDURE_CODE))
LEFT JOIN ID_IMPORTS AS IMP
ON IMP.CHAMBRE = CASE WHEN DOSS_SRC.CODE_DOSSIER LIKE 'SENAT-%' THEN 'senat' ELSE 'assemblee' END;
CREATE TEMP TABLE ID_DOSSIERS AS SELECT
DOSS_SRC.ID AS CLAIR_ID
, DOSS.ID
FROM SRC_DOSSIERS AS DOSS_SRC INNER JOIN DOSSIERS AS DOSS
ON DOSS_SRC.CODE_DOSSIER = DOSS.CODE_DOSSIER;
