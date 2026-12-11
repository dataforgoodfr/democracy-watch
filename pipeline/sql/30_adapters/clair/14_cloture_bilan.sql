-- =====================================================================
-- 14. CLÔTURE ET BILAN
-- =====================================================================

UPDATE IMPORTS SET STATUT = 'termine', FIN = current_timestamp, UPDATED_AT = current_timestamp
  , NB_LIGNES_ECRITES = (SELECT sum(ESTIMATED_SIZE) AS NB_LIGNES FROM duckdb_tables()
WHERE DATABASE_NAME = current_database()
                       AND SCHEMA_NAME = 'main' AND lower(TABLE_NAME) != 'imports');

SELECT '--- Lignes chargées' AS TITRE;
SELECT
TABLE_NAME
, ESTIMATED_SIZE AS NB_LIGNES
FROM duckdb_tables()
WHERE DATABASE_NAME = current_database() AND SCHEMA_NAME = 'main'
ORDER BY TABLE_NAME;

SELECT '--- Lignes écartées ou corrigées' AS TITRE;
SELECT
TABLE_CIBLE
, MOTIF
, NB
FROM REJETS
WHERE NB > 0
ORDER BY TABLE_CIBLE ASC, NB DESC;

SELECT '--- Contrôles (bloquant = arrêterait le pipeline)' AS TITRE;
FROM controles()
ORDER BY BLOQUANT DESC, CONTROLE ASC;
