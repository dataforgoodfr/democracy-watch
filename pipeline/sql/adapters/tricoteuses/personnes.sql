-- =============================================================================
-- Tables : `personnes`, `personne_identifiants` (SQL DuckDB)
-- =============================================================================
-- Périmètre : toutes les personnes de l'archive, toutes législatures. Un
--   amendement de la 17e peut avoir un ancien député en cosignataire.
-- Grain :
--   - `personnes`             : 1 ligne par acteur (uid `PA...`)
--   - `personne_identifiants` : 1 ligne par (source, valeur) : AN et HATVP
-- Sources :
--   - `assemblee.acteurs` : JSON de l'AN (colonne `data`) et colonne `slug` de canutes
-- Choix (version simple, à reprendre lors du passage au modèle interne) :
--   - tout est identifié par les uid de l'AN (`PA...`), pas par des id entiers ;
--   - pas de `photo_url` : canutes ne donne qu'un chemin interne
--     ('/data/photos_deputes_17/...'), pas une URL.
-- =============================================================================


-- -----------------------------------------------------------------------------
-- 1. SOURCES
-- -----------------------------------------------------------------------------

-- Grain : 1 ligne par acteur (uid)
CREATE OR REPLACE TEMP TABLE source_acteurs AS
SELECT
    uid,
    slug,
    json_extract_string(data, '$.etatCivil.ident.civ') AS civ,
    trim(json_extract_string(data, '$.etatCivil.ident.nom')) AS nom,
    trim(json_extract_string(data, '$.etatCivil.ident.prenom')) AS prenom,
    TRY_CAST(LEFT(json_extract_string(data, '$.etatCivil.infoNaissance.dateNais'), 10) AS DATE) AS date_naissance,
    nullif(trim(json_extract_string(data, '$.etatCivil.infoNaissance.villeNais')), '') AS ville_naissance,
    nullif(trim(json_extract_string(data, '$.etatCivil.infoNaissance.depNais')), '') AS departement_naissance,
    TRY_CAST(LEFT(json_extract_string(data, '$.etatCivil.dateDeces'), 10) AS DATE) AS date_deces,
    nullif(trim(json_extract_string(data, '$.profession.libelleCourant')), '') AS profession,
    json_extract_string(data, '$.uriHatvp') AS uri_hatvp
FROM assemblee.acteurs;


-- -----------------------------------------------------------------------------
-- 2. TABLES
-- -----------------------------------------------------------------------------

CREATE OR REPLACE TABLE personnes AS
SELECT
    uid,
    -- canutes a 3 slugs en double (homonymes, ex. deux 'jean-besson') : pour
    -- eux seuls, on ajoute le numéro de l'uid ('jean-besson-494').
    CASE
        WHEN COUNT(*) OVER (PARTITION BY slug) > 1 THEN slug || '-' || replace(uid, 'PA', '')
        ELSE slug
    END AS slug,
    nom,
    prenom,
    CASE civ WHEN 'M.' THEN 'm' WHEN 'Mme' THEN 'mme' END AS civilite,
    date_naissance,
    CASE
        WHEN departement_naissance IS NULL THEN ville_naissance
        ELSE ville_naissance || ' (' || departement_naissance || ')'
    END AS lieu_naissance,
    date_deces,
    profession,
    'canutes' AS source
FROM source_acteurs
ORDER BY uid;

-- L'uid AN est repris ici pour que chaque personne soit retrouvable par
-- n'importe lequel de ses identifiants, comme dans le modèle interne.
CREATE OR REPLACE TABLE personne_identifiants AS
SELECT
    uid AS personne_uid,
    'assemblee' AS source,
    uid AS valeur
FROM source_acteurs
UNION ALL
SELECT
    uid AS personne_uid,
    'hatvp' AS source,
    regexp_extract(uri_hatvp, 'pages_nominatives/([^/?#]+)', 1) AS valeur
FROM source_acteurs
WHERE regexp_extract(uri_hatvp, 'pages_nominatives/([^/?#]+)', 1) != ''
ORDER BY personne_uid, source;


-- -----------------------------------------------------------------------------
-- 3. MÉTADONNÉES DUCKDB (`COMMENT ON TABLE` / `COMMENT ON COLUMN`)
-- -----------------------------------------------------------------------------
-- Seules les colonnes transformées sont commentées ; les autres sont des
-- extractions JSON directes (chemin visible dans `source_acteurs`).

COMMENT ON TABLE personnes IS
    'Périmètre : tous les acteurs de assemblee.acteurs, toutes législatures. Grain : 1 ligne par personne (uid). Identifiants AN (PA...), pas d''id interne.';

COMMENT ON COLUMN personnes.slug IS
    'Source : assemblee.acteurs.slug (colonne canutes). Signification : identifiant lisible et unique, ex. ''marine-le-pen''. Transformation : suffixe -<numéro de l''uid> pour les slugs en double (homonymes).';

COMMENT ON COLUMN personnes.civilite IS
    'Source : $.etatCivil.ident.civ. Signification : m | mme, telle que publiée par l''AN. Transformation : ''M.'' -> m, ''Mme'' -> mme.';

COMMENT ON COLUMN personnes.date_naissance IS
    'Source : $.etatCivil.infoNaissance.dateNais. Transformation : LEFT(..., 10) casté en DATE (évite les décalages de fuseau horaire).';

COMMENT ON COLUMN personnes.lieu_naissance IS
    'Source : $.etatCivil.infoNaissance.villeNais et depNais. Signification : ''Ville (Département)'', ou la ville seule. Transformation : trim, concaténation.';

COMMENT ON COLUMN personnes.date_deces IS
    'Source : $.etatCivil.dateDeces. Transformation : LEFT(..., 10) casté en DATE ; NULL si vivant.';

COMMENT ON TABLE personne_identifiants IS
    'Grain : 1 ligne par (source, valeur). source = assemblee (valeur = uid PA...) ou hatvp (valeur = fin de $.uriHatvp après pages_nominatives/).';
