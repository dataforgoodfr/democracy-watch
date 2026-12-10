-- =============================================================================
-- Tables : `organes`, `groupes_politiques` (SQL DuckDB)
-- =============================================================================
-- Périmètre : tous les organes de l'archive, toutes législatures, hors
--   circonscriptions. Un amendement de la 17e peut citer un ancien organe :
--   se limiter à la 17e laisserait des références sans cible.
-- Grain :
--   - `organes`            : 1 ligne par organe (uid `PO...`)
--   - `groupes_politiques` : 1 ligne par groupe politique (types GP et GROUPESENAT)
-- Sources :
--   - `assemblee.organes` : JSON de l'AN (colonne `data`)
-- Choix (version simple, à reprendre lors du passage au modèle interne) :
--   - tout est identifié par les uid de l'AN (`PO...`), pas par des id entiers ;
--   - la chambre n'est pas dans le JSON : on la déduit du type (cf. `chambre`) ;
--   - pas d'organe parent ni de `position_politique` : canutes donne
--     Majoritaire / Opposition (place face au Gouvernement), pas une position
--     gauche-droite.
-- =============================================================================


-- -----------------------------------------------------------------------------
-- 1. SOURCES
-- -----------------------------------------------------------------------------

-- canutes range les circonscriptions avec les organes (6 555 lignes dans
-- l'extrait du 2026-11-20) : elles relèvent d'une autre table, hors périmètre.
-- Grain : 1 ligne par organe (uid)
CREATE OR REPLACE TEMP TABLE source_organes AS
SELECT
    uid,
    json_extract_string(data, '$.codeType') AS type,
    json_extract_string(data, '$.libelle') AS nom,
    -- Deux champs proches : libelleAbrege est lisible ('RN', 'Affaires
    -- sociales'), libelleAbrev est un code interne ('CION-SOC', '284').
    json_extract_string(data, '$.libelleAbrege') AS nom_court,
    TRY_CAST(LEFT(json_extract_string(data, '$.viMoDe.dateDebut'), 10) AS DATE) AS date_debut,
    TRY_CAST(LEFT(json_extract_string(data, '$.viMoDe.dateFin'), 10) AS DATE) AS date_fin,
    json_extract_string(data, '$.couleurAssociee') AS couleur
FROM assemblee.organes
WHERE json_extract_string(data, '$.codeType') IS DISTINCT FROM 'CIRCONSCRIPTION';


-- -----------------------------------------------------------------------------
-- 2. TABLES
-- -----------------------------------------------------------------------------

CREATE OR REPLACE TABLE organes AS
SELECT
    uid,
    type,
    -- Les données de l'AN contiennent aussi des organes du Sénat et hors Parlement.
    CASE
        WHEN type IN ('GOUVERNEMENT', 'MINISTERE', 'PRESREP', 'CONSTITU', 'HCJ', 'CJR', 'API', 'ORGEXTPARL')
            THEN NULL
        WHEN type IN ('SENAT', 'COMSENAT', 'COMSPSENAT', 'DELEGSENAT', 'GROUPESENAT')
            THEN 'senat'
        ELSE 'assemblee'
    END AS chambre,
    nom,
    nom_court,
    date_debut,
    date_fin,
    'canutes' AS source
FROM source_organes
ORDER BY uid;

CREATE OR REPLACE TABLE groupes_politiques AS
SELECT
    uid AS organe_uid,
    type,
    couleur
FROM source_organes
WHERE type IN ('GP', 'GROUPESENAT')
ORDER BY uid;


-- -----------------------------------------------------------------------------
-- 3. MÉTADONNÉES DUCKDB (`COMMENT ON TABLE` / `COMMENT ON COLUMN`)
-- -----------------------------------------------------------------------------
-- Seules les colonnes transformées sont commentées ; les autres sont des
-- extractions JSON directes (chemin visible dans `source_organes`).

COMMENT ON TABLE organes IS
    'Périmètre : tous les organes de assemblee.organes, toutes législatures, hors CIRCONSCRIPTION. Grain : 1 ligne par organe (uid). Identifiants AN (PO...), pas d''id interne.';

COMMENT ON COLUMN organes.type IS
    'Source : $.codeType. Signification : type d''organe (GP, COMPER, CMP, MINISTERE...). Transformation : aucune.';

COMMENT ON COLUMN organes.chambre IS
    'Source : dérivé de type. Signification : assemblee | senat ; NULL pour le Gouvernement, les juridictions et les organes extérieurs. Transformation : CASE sur type ; les types propres au Sénat donnent senat, les autres types parlementaires (y compris PARPOL, CMP, GA) assemblee.';

COMMENT ON COLUMN organes.nom_court IS
    'Source : $.libelleAbrege (et non $.libelleAbrev, code interne). Signification : nom court lisible, ex. ''RN'', ''Affaires sociales''. Transformation : aucune ; peut être identique à nom.';

COMMENT ON COLUMN organes.date_debut IS
    'Source : $.viMoDe.dateDebut. Signification : date de création de l''organe. Transformation : LEFT(..., 10) casté en DATE (évite les décalages de fuseau horaire).';

COMMENT ON COLUMN organes.date_fin IS
    'Source : $.viMoDe.dateFin. Signification : date de fin de l''organe, NULL s''il est actif. Transformation : LEFT(..., 10) casté en DATE.';

COMMENT ON TABLE groupes_politiques IS
    'Grain : 1 ligne par organe de type GP ou GROUPESENAT (organe_uid, référence organes.uid). couleur = $.couleurAssociee (#RRGGBB), NULL si absente.';
