-- =====================================================================
-- 2. TRAÇABILITÉ : un lot par source, clos en fin de script
-- =====================================================================

INSERT INTO IMPORTS (ID, SOURCE_NAME, JEU_DE_DONNEES, STATUT, VERSION_CHARGEUR)
SELECT
coalesce(PUB.ID, nextval('imports_id_seq')) AS ID
, S.SOURCE_NAME
, 'migration_clair' AS JEU_DE_DONNEES
, 'en_cours' AS STATUT
       , 'ADAPTATEUR_CLAIR_LOT1.sql' AS VERSION_CHARGEUR
FROM (VALUES ('assemblee'), ('senat'), ('hatvp')) AS S(SOURCE_NAME)
LEFT JOIN PUBLIE_IMPORTS AS PUB
ON S.SOURCE_NAME = PUB.SOURCE_NAME AND PUB.JEU_DE_DONNEES = 'migration_clair';
-- Colonne « chambre » : clé de jointure des lignes de clair (chambre ou 'hatvp').
CREATE TEMP TABLE ID_IMPORTS AS SELECT
SOURCE_NAME AS CHAMBRE
, ID
FROM IMPORTS;
