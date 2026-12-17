-- =====================================================================
-- 6. MANDATS
-- =====================================================================

-- CHOIX : qualité de clair -> code qualite_mandat, par préfixe du libellé
-- (ordre des règles : du plus précis au plus général). Rang : « Premier »,
-- « Deuxième »... Le libellé source est gardé dans qualite_precision quand
-- il ne se réduit pas au libellé du code (casse, tirets et accord mis à part).
CREATE TEMP MACRO forme_simple(s) AS regexp_replace(lower(strip_accents(S)), '[^a-z]', '', 'g');
CREATE TEMP TABLE QUALITE_LIBELLES AS
WITH LIBELLES_BRUTS AS (
  SELECT DISTINCT vide_null(QUALITE) AS LIBELLE FROM SRC_MANDATS
WHERE vide_null(QUALITE) IS NOT NULL
)

, N AS (
  SELECT
LIBELLE
, lower(trim(regexp_replace(LIBELLE, '\s+', ' ', 'g'))) AS L
         , lower(trim(regexp_replace(regexp_replace(LIBELLE, '\s+', ' ', 'g')
                                   , '^(premier|première|deuxième|troisième|quatrième) ', '', 'i'))) AS SANS_RANG
  FROM LIBELLES_BRUTS
)

, Q AS (
  SELECT
LIBELLE
, L
         , CASE WHEN L LIKE 'premier %' OR L LIKE 'première %' THEN 1 WHEN L LIKE 'deuxième %' THEN 2
              WHEN L LIKE 'troisième %' THEN 3 WHEN L LIKE 'quatrième %' THEN 4 END AS RANG
         , CASE
           WHEN SANS_RANG IN ('membre', 'senateur') THEN 'membre'
           WHEN SANS_RANG LIKE 'membre titulaire%' THEN 'membre_titulaire'
           WHEN SANS_RANG LIKE 'membre suppléant%' THEN 'membre_suppleant'
           WHEN SANS_RANG LIKE 'membre de droit%' THEN 'membre_de_droit'
           WHEN SANS_RANG LIKE 'membre du bureau%' THEN 'membre_bureau'
           WHEN SANS_RANG LIKE 'membre%' THEN 'membre'
           -- Conférence des présidents : membre au titre d'une autre présidence.
           WHEN SANS_RANG LIKE 'présidents des %' OR SANS_RANG LIKE 'président de groupe%' THEN 'membre'
           WHEN SANS_RANG LIKE 'président de la république%' THEN 'president_republique'
           WHEN SANS_RANG LIKE 'président de droit%' THEN 'president_de_droit'
           WHEN SANS_RANG LIKE 'président délégué%' THEN 'president_delegue'
           WHEN SANS_RANG LIKE 'président exécutif%' THEN 'president_executif'
           WHEN SANS_RANG LIKE 'président%' THEN 'president'
           WHEN SANS_RANG LIKE 'co-président%' OR SANS_RANG LIKE 'coprésident%' THEN 'co_president'
           WHEN SANS_RANG LIKE 'vice-président délégué%' THEN 'vice_president_delegue'
           WHEN SANS_RANG LIKE 'vice-président d''honneur%' THEN 'vice_president_honneur'
           WHEN SANS_RANG LIKE 'vice-président%' THEN 'vice_president'
           WHEN SANS_RANG LIKE 'secrétaire d''état%' THEN 'secretaire_etat'
           WHEN SANS_RANG LIKE 'secrétaire général%adjoint%' THEN 'secretaire_general_adjoint'
           WHEN SANS_RANG LIKE 'secrétaire général%' THEN 'secretaire_general'
           WHEN SANS_RANG LIKE 'secrétaire adjoint%' THEN 'secretaire_adjoint'
           WHEN SANS_RANG LIKE 'secrétaire%' THEN 'secretaire'
           WHEN SANS_RANG LIKE 'questeur%' THEN 'questeur'
           WHEN SANS_RANG LIKE 'trésorier adjoint%' THEN 'tresorier_adjoint'
           WHEN SANS_RANG LIKE 'trésorier%' THEN 'tresorier'
           WHEN SANS_RANG LIKE 'rapporteur général%' THEN 'rapporteur_general'
           WHEN SANS_RANG LIKE 'rapporteur spécial%' THEN 'rapporteur_special'
           WHEN SANS_RANG LIKE 'rapporteur pour avis%' THEN 'rapporteur_pour_avis'
           WHEN SANS_RANG LIKE 'rapporteur thématique%' THEN 'rapporteur_thematique'
           WHEN SANS_RANG LIKE 'rapporteur adjoint%' THEN 'rapporteur_adjoint'
           WHEN SANS_RANG LIKE 'co-rapporteur%' OR SANS_RANG LIKE 'corapporteur%' THEN 'co_rapporteur'
           WHEN SANS_RANG LIKE 'rapporteur%' THEN 'rapporteur'
           WHEN SANS_RANG LIKE 'porte-parole%' THEN 'porte_parole'
           WHEN SANS_RANG LIKE 'représentant suppléant%' THEN 'representant_suppleant'
           WHEN SANS_RANG LIKE 'représentant%' THEN 'representant'
           WHEN SANS_RANG LIKE 'délégué%' THEN 'delegue'
           WHEN SANS_RANG = 'chef' THEN 'chef'
           WHEN SANS_RANG LIKE 'ministre délégué%' THEN 'ministre_delegue'
           WHEN SANS_RANG LIKE 'ministre%' THEN 'ministre'
           WHEN SANS_RANG = 'en mission' THEN 'en_mission'
           WHEN SANS_RANG LIKE 'collaborat%' OR SANS_RANG LIKE 'employé%' THEN 'collaborateur'
           ELSE 'autre' END AS QUALITE
  FROM N
)

SELECT
Q.LIBELLE
, Q.QUALITE
, Q.RANG
       , CASE WHEN forme_simple(regexp_replace(Q.L, '^(premier|première|deuxième|troisième|quatrième) ', ''))
                 IN (forme_simple(libelle_qualite(Q.QUALITE, 'm')), forme_simple(libelle_qualite(Q.QUALITE, 'mme')), 'senateur')
            THEN NULL ELSE Q.LIBELLE END AS QUALITE_PRECISION
FROM Q;

INSERT INTO REJETS
SELECT
'mandats' AS TABLE_CIBLE
, 'qualité sans code (autre, libellé dans qualite_precision)' AS MOTIF
, count(1) AS NB
FROM SRC_MANDATS AS MDT_SRC INNER JOIN QUALITE_LIBELLES AS QUAL
ON QUAL.LIBELLE = vide_null(MDT_SRC.QUALITE)
WHERE QUAL.QUALITE = 'autre';

-- Mandats GP de l'AN : données AN gardées par clair (source_data), avec
-- dates réelles et changements de groupe en cours de législature.
CREATE TEMP TABLE SRC_GP_AN AS
WITH J AS (
  SELECT
PARL.ID AS CLAIR_ID
         , unnest(CASE WHEN json_type(PARL.MANDATS_AN) = 'ARRAY' THEN json_extract(PARL.MANDATS_AN, '$[*]')
                     ELSE [PARL.MANDATS_AN] END) AS M
  FROM SRC_PARLEMENTAIRES AS PARL
WHERE PARL.MANDATS_AN IS NOT NULL
)

SELECT
CLAIR_ID
, M->>'$.uid' AS CODE_MANDAT
, M->>'$.organes.organeRef' AS ORGANE_REF
       , TRY_CAST(M->>'$.dateDebut' AS DATE) AS DATE_DEBUT
, TRY_CAST(M->>'$.dateFin' AS DATE) AS DATE_FIN
       , md5(CAST(M AS VARCHAR)) AS SOURCE_HASH
FROM J
WHERE M->>'$.typeOrgane' = 'GP';

INSERT INTO REJETS
SELECT
'mandats' AS TABLE_CIBLE
, 'groupe AN inconnu de clair (mandat GP écarté)' AS MOTIF
, count(1) AS NB
FROM SRC_GP_AN
WHERE ORGANE_REF NOT IN (SELECT ID_ORGANES.CODE_ORGANE FROM ID_ORGANES
WHERE ID_ORGANES.ORGANE_TYPE = 'GP') OR DATE_DEBUT IS NULL;

-- a. mandats de clair (hors mandats parlementaires, repris en b.) ;
-- b. mandats parlementaires : organe « assemblée » de la législature ou Sénat ;
-- c. mandats de groupe : AN réels (source_data) ; CHOIX : sinon (Sénat, ou
--    législature AN absente de source_data, qui ne garde que les législatures
--    de l'extraction AN), groupe du mandat parlementaire, à ses dates.
CREATE TEMP TABLE MDT_BRUT AS
WITH A AS (
  SELECT
MDT_SRC.SOURCE_UID AS CODE_MANDAT
, PERS.ID AS PERSONNE_ID
, ORGANE.ID AS ORGANE_ID
, CAST(ORGANE.ORGANE_TYPE AS VARCHAR) AS ORGANE_TYPE
         , coalesce(QUAL.QUALITE, 'membre') AS QUALITE
, QUAL.RANG
, QUAL.QUALITE_PRECISION
, CAST(NULL AS INTEGER) AS CIRCONSCRIPTION_ID
         , CAST(MDT_SRC.DATE_DEBUT AS DATE) AS DATE_DEBUT
, CAST(MDT_SRC.DATE_FIN AS DATE) AS DATE_FIN
         , PARL.CHAMBRE
, MDT_SRC.CREATED_AT
, MDT_SRC.UPDATED_AT
, md5(CAST(MDT_SRC AS VARCHAR)) AS SOURCE_HASH  -- hash de la ligne entière -- noqa: RF02
  FROM SRC_MANDATS AS MDT_SRC
  INNER JOIN ID_PERSONNES AS PERS
ON MDT_SRC.PARLEMENTAIRE_ID = PERS.CLAIR_ID
  INNER JOIN SRC_PARLEMENTAIRES AS PARL
ON MDT_SRC.PARLEMENTAIRE_ID = PARL.ID
  INNER JOIN ID_ORGANES AS ORGANE
ON ORGANE.CODE_ORGANE = uid_organe(MDT_SRC.ORGANE_REF)
  LEFT JOIN QUALITE_LIBELLES AS QUAL
ON QUAL.LIBELLE = vide_null(MDT_SRC.QUALITE)
  WHERE MDT_SRC.TYPE_ORGANE NOT IN ('ASSEMBLEE', 'SENAT')
)

, B AS (
  SELECT
NULL AS CODE_MANDAT
, PERS.ID AS PERSONNE_ID
, HEMI.ID AS ORGANE_ID
         , CASE MDT_PARL.CHAMBRE WHEN 'assemblee' THEN 'ASSEMBLEE' ELSE 'SENAT' END AS ORGANE_TYPE
         , 'membre' AS QUALITE
, CAST(NULL AS SMALLINT) AS RANG
, NULL AS QUALITE_PRECISION
, CIRCO.ID AS CIRCONSCRIPTION_ID
         , CAST(MDT_PARL.DATE_DEBUT AS DATE) AS DATE_DEBUT
, CAST(MDT_PARL.DATE_FIN AS DATE) AS DATE_FIN
         , MDT_PARL.CHAMBRE
, MDT_PARL.CREATED_AT
, MDT_PARL.UPDATED_AT
, md5(CAST(MDT_PARL AS VARCHAR)) AS SOURCE_HASH  -- hash de la ligne entière -- noqa: RF02
, MDT_PARL.GROUPE_ID
  FROM SRC_MANDATS_PARLEMENTAIRES AS MDT_PARL
  INNER JOIN ID_PERSONNES AS PERS
ON MDT_PARL.PERSONNE_ID = PERS.CLAIR_ID
  INNER JOIN ID_HEMICYCLES AS HEMI
ON MDT_PARL.CHAMBRE = HEMI.CHAMBRE AND HEMI.LEGISLATURE IS NOT DISTINCT FROM MDT_PARL.LEGISLATURE
  LEFT JOIN ID_CIRCONSCRIPTIONS AS CIRCO
ON MDT_PARL.CIRCONSCRIPTION_ID = CIRCO.CLAIR_ID
)

, GP AS (
  SELECT
GP_AN.CODE_MANDAT
, PERS.ID AS PERSONNE_ID
, ORGANE.ID AS ORGANE_ID
, GP_AN.DATE_DEBUT
, GP_AN.DATE_FIN
, GP_AN.SOURCE_HASH
  FROM SRC_GP_AN AS GP_AN
  INNER JOIN ID_PERSONNES AS PERS
ON GP_AN.CLAIR_ID = PERS.CLAIR_ID
  INNER JOIN ID_ORGANES AS ORGANE
ON GP_AN.ORGANE_REF = ORGANE.CODE_ORGANE AND ORGANE.ORGANE_TYPE = 'GP'
  WHERE GP_AN.DATE_DEBUT IS NOT NULL
)

SELECT
CODE_MANDAT
, PERSONNE_ID
, ORGANE_ID
, ORGANE_TYPE
, QUALITE
, RANG
, QUALITE_PRECISION
, CIRCONSCRIPTION_ID
, DATE_DEBUT
, DATE_FIN
, CHAMBRE
, CREATED_AT
, UPDATED_AT
, SOURCE_HASH
FROM A
UNION ALL BY NAME
SELECT
CODE_MANDAT
, PERSONNE_ID
, ORGANE_ID
, ORGANE_TYPE
, QUALITE
, RANG
, QUALITE_PRECISION
, CIRCONSCRIPTION_ID
, DATE_DEBUT
, DATE_FIN
, CHAMBRE
, CREATED_AT
, UPDATED_AT
, SOURCE_HASH
FROM B
UNION ALL BY NAME
SELECT
GP.CODE_MANDAT
, GP.PERSONNE_ID
, GP.ORGANE_ID
, 'GP' AS ORGANE_TYPE
, 'membre' AS QUALITE
       , CAST(NULL AS SMALLINT) AS RANG
, NULL AS QUALITE_PRECISION
, NULL AS CIRCONSCRIPTION_ID
, GP.DATE_DEBUT
, GP.DATE_FIN
       , 'assemblee' AS CHAMBRE
, NULL AS CREATED_AT
, NULL AS UPDATED_AT
, GP.SOURCE_HASH
FROM GP
UNION ALL BY NAME
SELECT
NULL AS CODE_MANDAT
, B.PERSONNE_ID
, GRP.ID AS ORGANE_ID
, CAST(GRP.ORGANE_TYPE AS VARCHAR) AS ORGANE_TYPE
, 'membre' AS QUALITE
       , CAST(NULL AS SMALLINT) AS RANG
, NULL AS QUALITE_PRECISION
       , NULL AS CIRCONSCRIPTION_ID
, B.DATE_DEBUT
, B.DATE_FIN
, B.CHAMBRE
, B.CREATED_AT
, B.UPDATED_AT
, NULL AS SOURCE_HASH
FROM B INNER JOIN ID_GROUPES AS GRP
ON B.GROUPE_ID = GRP.CLAIR_ID
WHERE B.CHAMBRE = 'senat'
   OR NOT EXISTS (SELECT 1 AS TROUVE FROM GP
WHERE GP.PERSONNE_ID = B.PERSONNE_ID
                  AND se_chevauchent(GP.DATE_DEBUT, GP.DATE_FIN, B.DATE_DEBUT, B.DATE_FIN));

INSERT INTO REJETS
SELECT
'mandats' AS TABLE_CIBLE
, 'date de fin avant la date de début' AS MOTIF
, count(1) AS NB
FROM MDT_BRUT
WHERE DATE_FIN < DATE_DEBUT
UNION ALL
SELECT
'mandats' AS TABLE_CIBLE
, 'organe inconnu ou absent (clair)' AS MOTIF
, count(1) AS NB
FROM SRC_MANDATS AS MDT_SRC
WHERE MDT_SRC.TYPE_ORGANE NOT IN ('ASSEMBLEE', 'SENAT')
  AND (MDT_SRC.ORGANE_REF IS NULL OR uid_organe(MDT_SRC.ORGANE_REF) NOT IN (SELECT ID_ORGANES.CODE_ORGANE FROM ID_ORGANES));

-- d. Mandats exclusifs (mandat parlementaire d'une même chambre ; groupe
-- politique) : un mandat qui recouvre le suivant finit la veille du suivant.
-- Cas de clair : législatures AN successives qui se recouvrent de 2 jours
-- (médiane), mandat resté ouvert après un changement de groupe.
CREATE TEMP TABLE MDT_BORNE AS
WITH E AS (
  SELECT
*
, CASE WHEN ORGANE_TYPE IN ('ASSEMBLEE', 'SENAT') THEN ORGANE_TYPE
                 WHEN ORGANE_TYPE IN ('GP', 'GROUPESENAT') THEN 'groupe' END AS EXCLUSIF
  FROM MDT_BRUT
WHERE DATE_FIN IS NULL OR DATE_FIN >= DATE_DEBUT
)

, S AS (
  SELECT
*
, CASE WHEN EXCLUSIF IS NOT NULL
                 THEN lead(DATE_DEBUT) OVER (
PARTITION BY PERSONNE_ID, EXCLUSIF ORDER BY DATE_DEBUT, DATE_FIN NULLS LAST)
            END AS DEBUT_SUIVANT
  FROM E
)

SELECT
CODE_MANDAT
, PERSONNE_ID
, ORGANE_ID
, ORGANE_TYPE
, QUALITE
, RANG
, QUALITE_PRECISION
, CIRCONSCRIPTION_ID
, DATE_DEBUT
, CHAMBRE
, CREATED_AT
, UPDATED_AT
, SOURCE_HASH
       , CASE WHEN DEBUT_SUIVANT > DATE_DEBUT AND (DATE_FIN IS NULL OR DATE_FIN >= DEBUT_SUIVANT)
            THEN DEBUT_SUIVANT - 1 ELSE DATE_FIN END AS DATE_FIN
       , DEBUT_SUIVANT > DATE_DEBUT AND (DATE_FIN IS NULL OR DATE_FIN >= DEBUT_SUIVANT) AS EST_BORNE
FROM S;

-- e. Même personne, organe et qualité, périodes qui se chevauchent : une
-- ligne, de la date de début la plus ancienne à la fin la plus tardive
-- (NULL = en cours). Uid, rang, précision : ceux du premier mandat.
CREATE TEMP TABLE MDT_FUS AS
WITH S AS (SELECT
*
, coalesce(DATE_FIN, DATE '9999-12-31') AS FIN
FROM MDT_BORNE
)

, O AS (
  SELECT
*
, max(FIN) OVER (
PARTITION BY PERSONNE_ID, ORGANE_ID, QUALITE ORDER BY DATE_DEBUT, FIN
                           ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS FIN_PRECEDENTE
  FROM S
)

, G AS (
  SELECT
*
, sum(CASE WHEN FIN_PRECEDENTE IS NULL OR DATE_DEBUT > FIN_PRECEDENTE THEN 1 ELSE 0 END)
              OVER (
PARTITION BY PERSONNE_ID, ORGANE_ID, QUALITE ORDER BY DATE_DEBUT, FIN ROWS UNBOUNDED PRECEDING) AS ILOT
  FROM O
)

SELECT
PERSONNE_ID
, ORGANE_ID
, QUALITE
, any_value(ORGANE_TYPE) AS ORGANE_TYPE
       , arg_min(CODE_MANDAT, DATE_DEBUT) AS CODE_MANDAT
, arg_min(RANG, DATE_DEBUT) AS RANG
       , arg_min(QUALITE_PRECISION, DATE_DEBUT) AS QUALITE_PRECISION
       , arg_min(CIRCONSCRIPTION_ID, DATE_DEBUT) AS CIRCONSCRIPTION_ID
       , min(DATE_DEBUT) AS DATE_DEBUT
, nullif(max(FIN), DATE '9999-12-31') AS DATE_FIN
       , arg_min(CHAMBRE, DATE_DEBUT) AS CHAMBRE
, min(CREATED_AT) AS CREATED_AT
, max(UPDATED_AT) AS UPDATED_AT
       , arg_min(SOURCE_HASH, DATE_DEBUT) AS SOURCE_HASH
, count(1) AS NB_LIGNES
, bool_or(EST_BORNE) AS EST_BORNE
FROM G
GROUP BY PERSONNE_ID, ORGANE_ID, QUALITE, ILOT;

-- f. « membre » et autre qualité dans le même organe en même temps (l'AN
-- publie un mandat par qualité) : la période de « membre » est découpée
-- autour des périodes de l'autre qualité ; supprimée si elle est couverte.
-- Bornes exclusives (fin_x = lendemain de la fin) pour le calcul.
CREATE TEMP TABLE MDT_F AS
SELECT
row_number() OVER (ORDER BY PERSONNE_ID, ORGANE_ID, QUALITE, DATE_DEBUT) AS RID
, PERSONNE_ID
, ORGANE_ID
, QUALITE
, ORGANE_TYPE
, CODE_MANDAT
, RANG
, QUALITE_PRECISION
, CIRCONSCRIPTION_ID
, DATE_DEBUT
, DATE_FIN
, CHAMBRE
, CREATED_AT
, UPDATED_AT
, SOURCE_HASH
, NB_LIGNES
, EST_BORNE
       , coalesce(DATE_FIN + 1, DATE '9999-12-31') AS FIN_X
FROM MDT_FUS;

CREATE TEMP TABLE MDT_RECOUVRE AS
SELECT
MDT_BASE.RID
, greatest(MDT_Q.DATE_DEBUT, MDT_BASE.DATE_DEBUT) AS D
, least(MDT_Q.FIN_X, MDT_BASE.FIN_X) AS F
FROM MDT_F AS MDT_BASE INNER JOIN MDT_F AS MDT_Q
  ON MDT_BASE.PERSONNE_ID = MDT_Q.PERSONNE_ID AND MDT_BASE.ORGANE_ID = MDT_Q.ORGANE_ID AND MDT_Q.QUALITE != 'membre'
 AND MDT_BASE.FIN_X > MDT_Q.DATE_DEBUT AND MDT_BASE.DATE_DEBUT < MDT_Q.FIN_X
WHERE MDT_BASE.QUALITE = 'membre';

CREATE TEMP TABLE MDT_MORCEAUX AS
WITH PTS AS (
  SELECT
RID
, DATE_DEBUT AS P
FROM MDT_F
WHERE RID IN (SELECT MDT_RECOUVRE.RID FROM MDT_RECOUVRE)
  UNION
  SELECT
RID
, FIN_X
FROM MDT_F
WHERE RID IN (SELECT MDT_RECOUVRE.RID FROM MDT_RECOUVRE)
  UNION
  SELECT
RID
, D
FROM MDT_RECOUVRE
  UNION
  SELECT
RID
, F
FROM MDT_RECOUVRE
)

, SEG AS (SELECT
RID
, P AS D
, lead(P) OVER (
PARTITION BY RID ORDER BY P) AS F
FROM PTS
)

, LIBRE AS (
  SELECT
SEGMENT.*
, lag(SEGMENT.F) OVER (
PARTITION BY SEGMENT.RID ORDER BY SEGMENT.D) AS F_PRECEDENT
  FROM SEG AS SEGMENT
  WHERE SEGMENT.F IS NOT NULL
    AND NOT EXISTS (SELECT 1 AS TROUVE FROM MDT_RECOUVRE AS RECOUVR
WHERE RECOUVR.RID = SEGMENT.RID AND RECOUVR.D < SEGMENT.F AND RECOUVR.F > SEGMENT.D)
)

, ILOTS AS (
  SELECT
*
, sum(CASE WHEN D = F_PRECEDENT THEN 0 ELSE 1 END) OVER (
PARTITION BY RID ORDER BY D ROWS UNBOUNDED PRECEDING) AS ILOT
  FROM LIBRE
)

SELECT
RID
, min(D) AS D
, max(F) AS F
, row_number() OVER (
PARTITION BY RID ORDER BY min(D)) AS N
FROM ILOTS
GROUP BY RID, ILOT;

INSERT INTO REJETS
SELECT
'mandats' AS TABLE_CIBLE
, 'fin ramenée à la veille du mandat suivant (parlementaire, groupe)' AS MOTIF
, count(1) AS NB
FROM MDT_FUS
WHERE EST_BORNE
UNION ALL
SELECT
'mandats' AS TABLE_CIBLE
, 'doublons fusionnés (même organe et qualité, périodes qui se chevauchent)' AS MOTIF
, sum(NB_LIGNES - 1) AS NB
FROM MDT_FUS
UNION ALL
SELECT
'mandats' AS TABLE_CIBLE
, 'membre retiré (période couverte par une autre qualité)' AS MOTIF
, count(DISTINCT RID) AS NB
FROM MDT_RECOUVRE
WHERE RID NOT IN (SELECT MDT_MORCEAUX.RID FROM MDT_MORCEAUX)
UNION ALL
SELECT
'mandats' AS TABLE_CIBLE
, 'membre découpé autour d''une autre qualité' AS MOTIF
, count(DISTINCT RID) AS NB
FROM MDT_MORCEAUX;

-- Uid du mandat découpé : gardé sur le premier morceau (uid unique).
CREATE TEMP TABLE MDT AS
SELECT
PERSONNE_ID
, ORGANE_ID
, QUALITE
, ORGANE_TYPE
, CODE_MANDAT
, RANG
, QUALITE_PRECISION
, CIRCONSCRIPTION_ID
, DATE_DEBUT
, DATE_FIN
, CHAMBRE
, CREATED_AT
, UPDATED_AT
, SOURCE_HASH
FROM MDT_F
WHERE RID NOT IN (SELECT MDT_RECOUVRE.RID FROM MDT_RECOUVRE)
UNION ALL BY NAME
SELECT
MANDAT.PERSONNE_ID
, MANDAT.ORGANE_ID
, MANDAT.QUALITE
, MANDAT.ORGANE_TYPE
, MANDAT.RANG
, MANDAT.QUALITE_PRECISION
, MANDAT.CIRCONSCRIPTION_ID
, MANDAT.CHAMBRE
, MANDAT.CREATED_AT
, MANDAT.UPDATED_AT
, MANDAT.SOURCE_HASH
       , CASE WHEN MORCEAU.N = 1 THEN MANDAT.CODE_MANDAT END AS CODE_MANDAT
, MORCEAU.D AS DATE_DEBUT
       , CASE WHEN MORCEAU.F = DATE '9999-12-31' THEN NULL ELSE MORCEAU.F - 1 END AS DATE_FIN
FROM MDT_MORCEAUX AS MORCEAU INNER JOIN MDT_F AS MANDAT
ON MORCEAU.RID = MANDAT.RID;

INSERT INTO MANDATS (ID, CODE_MANDAT, PERSONNE_ID, ORGANE_ID, ORGANE_TYPE, QUALITE, RANG, QUALITE_PRECISION, CIRCONSCRIPTION_ID
                     , DATE_DEBUT, DATE_FIN, CREATED_AT, UPDATED_AT, IMPORT_ID, SOURCE_HASH)
SELECT
coalesce(PUB.ID, nextval('mandats_id_seq')) AS ID
       , MANDAT.CODE_MANDAT
, MANDAT.PERSONNE_ID
, MANDAT.ORGANE_ID
, MANDAT.ORGANE_TYPE
, MANDAT.QUALITE
, MANDAT.RANG
, MANDAT.QUALITE_PRECISION
, MANDAT.CIRCONSCRIPTION_ID
       , MANDAT.DATE_DEBUT
, MANDAT.DATE_FIN
       -- Mandats GP de l'AN : pas d'horodatage dans clair.
       , coalesce(utc(MANDAT.CREATED_AT), current_timestamp) AS CREATED_AT
       , coalesce(utc(greatest(MANDAT.CREATED_AT, MANDAT.UPDATED_AT)), current_timestamp) AS UPDATED_AT
, IMP.ID AS IMPORT_ID
, MANDAT.SOURCE_HASH
FROM MDT AS MANDAT LEFT JOIN ID_IMPORTS AS IMP
ON MANDAT.CHAMBRE = IMP.CHAMBRE
LEFT JOIN PUBLIE_MANDATS AS PUB
  ON MANDAT.PERSONNE_ID = PUB.PERSONNE_ID AND MANDAT.ORGANE_ID = PUB.ORGANE_ID AND MANDAT.QUALITE = PUB.QUALITE AND MANDAT.DATE_DEBUT = PUB.DATE_DEBUT;
