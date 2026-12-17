-- =====================================================================
-- 3. PÉRIODES
-- =====================================================================

-- AN : législatures, dates des organes « Assemblée nationale de la Ne législature ».
-- Sénat : sessions couvertes par les scrutins et les amendements, du
-- 1er octobre au 30 septembre ; la dernière est en cours.
INSERT INTO PERIODES_LEGISLATIVES (ID, CHAMBRE, PERIOD_TYPE, NUMERO, LIBELLE, DATE_DEBUT, DATE_FIN)
WITH SESSIONS AS (
  SELECT CAST(SESSION_SCRUTIN AS INTEGER) AS S FROM SRC_SCRUTINS
WHERE CHAMBRE = 'senat'
  UNION ALL
  SELECT session_senat(DATE_DEPOT) AS S FROM SRC_AMENDEMENTS
WHERE CHAMBRE = 'senat'
)

, BORNES AS (
  SELECT
CAST(min(S) AS INTEGER) AS PREMIERE
, CAST(max(S) AS INTEGER) AS DERNIERE
  FROM SESSIONS
)

, P AS (
  SELECT
'assemblee' AS CHAMBRE
, CAST(regexp_extract(NOM, '([0-9]+)ème législature', 1) AS SMALLINT) AS NUMERO
         , CAST(DATE_DEBUT AS DATE) AS DATE_DEBUT
, CAST(DATE_FIN AS DATE) AS DATE_FIN
  FROM SRC_COMMISSIONS
WHERE COMMISSION_TYPE = 'hemicycle' AND CHAMBRE = 'assemblee'
  UNION ALL
  SELECT
'senat' AS CHAMBRE
, PLAGE.ANNEE
, make_date(PLAGE.ANNEE, 10, 1) AS DATE_DEBUT
, CASE WHEN PLAGE.ANNEE < max(PLAGE.ANNEE) OVER () THEN make_date(PLAGE.ANNEE + 1, 9, 30) END AS DATE_FIN
  FROM BORNES, range(BORNES.PREMIERE, BORNES.DERNIERE + 1) AS PLAGE(ANNEE)
)

SELECT
coalesce(PUB.ID, nextval('periodes_legislatives_id_seq')) AS ID
, P.CHAMBRE
       , CASE P.CHAMBRE WHEN 'assemblee' THEN 'legislature' ELSE 'session_senat' END AS PERIOD_TYPE
, P.NUMERO
       , CASE P.CHAMBRE WHEN 'assemblee' THEN P.NUMERO || 'e législature'
                      ELSE 'Session ' || P.NUMERO || '-' || (P.NUMERO + 1) END AS LIBELLE
       , P.DATE_DEBUT
, P.DATE_FIN
FROM P LEFT JOIN PUBLIE_PERIODES_LEGISLATIVES AS PUB
ON P.CHAMBRE = PUB.CHAMBRE AND P.NUMERO = PUB.NUMERO;
CREATE TEMP TABLE ID_PERIODES AS SELECT
CAST(CHAMBRE AS VARCHAR) AS CHAMBRE
, NUMERO
, ID
, DATE_FIN
FROM PERIODES_LEGISLATIVES;
