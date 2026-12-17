-- STUB : remplit la table dossiers du modèle depuis dossiers.parquet (uid, titre).
-- TODO : à remplacer par le véritable adaptateur. {source} est remplacé par run.py.

CREATE TABLE SRC_DOSSIERS AS
SELECT
UID AS CODE_DOSSIER  -- colonne source en mot-clé -- noqa: RF04
, TITRE
FROM read_parquet(rtrim(getvariable('dw_source_path'), '/') || '/dossiers.parquet');

-- Identifiants déjà publiés ; au premier chargement, la table du lac n'existe pas encore.
SET VARIABLE KNOWN_IDS = (
  SELECT if(count(1) > 0
            , 'SELECT code_dossier, id FROM lake.dw_{source}.dossiers'
            , 'SELECT NULL::VARCHAR AS code_dossier, NULL::INTEGER AS id LIMIT 0') AS REQUETE_SQL
  FROM duckdb_tables()
  WHERE DATABASE_NAME = 'lake' AND SCHEMA_NAME = 'dw_{source}' AND lower(TABLE_NAME) = 'dossiers');
CREATE TABLE KNOWN_IDS AS SELECT
CODE_DOSSIER
, ID
FROM query(getvariable('known_ids'));

-- Un uid connu garde son id ; les nouveaux prennent les suivants.
-- TODO : l'id d'une ligne supprimée peut être réattribué si c'était le plus grand.
INSERT INTO DOSSIERS (ID, CODE_DOSSIER, TITRE, STATUT, SOURCE_HASH)
SELECT
  coalesce(KNOWN.ID
           , (SELECT coalesce(max(KNOWN_IDS.ID), 0) AS ID_MAX FROM KNOWN_IDS)
           + row_number() OVER (
PARTITION BY KNOWN.ID IS NULL ORDER BY DOSS_SRC.CODE_DOSSIER)) AS ID
  , DOSS_SRC.CODE_DOSSIER
  , DOSS_SRC.TITRE
  , 'en_cours' AS STATUT
  , md5({'titre': DOSS_SRC.TITRE}::VARCHAR) AS SOURCE_HASH
FROM SRC_DOSSIERS AS DOSS_SRC
LEFT JOIN KNOWN_IDS AS KNOWN
ON DOSS_SRC.CODE_DOSSIER = KNOWN.CODE_DOSSIER;
