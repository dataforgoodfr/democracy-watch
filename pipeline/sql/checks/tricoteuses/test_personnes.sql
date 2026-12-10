-- =============================================================================
-- Tests SQL CI (DuckDB) pour les tables `personnes` et `personne_identifiants`
-- =============================================================================
-- Périmètre  : invariants génériques, compatibles avec une base mise à jour
--              quotidiennement. Les spot-checks figés sur l'extrait de référence
--              sont dans `pipeline/sql/checks/tricoteuses/test_personnes_snapshot.sql`.
-- Prérequis  : exécuter les adaptateurs `pipeline/sql/adapters/tricoteuses/`
--              (dont `personnes.sql` et `amendements.sql`) dans la même session DuckDB.
-- Convention : chaque assertion lève `error(...)` si une ligne viole la règle,
--              et la dernière requête renvoie un résumé `PASS` si tout réussit.
-- =============================================================================

-- 1. Grain unique (`uid`) et parité avec `assemblee.acteurs`.
SELECT error(
    'FAIL [personnes.grain]: COUNT(*)=' || cnt || ' vs DISTINCT uid=' || dist_cnt
    || ' vs assemblee.acteurs=' || src_cnt
)
FROM (
    SELECT
        COUNT(*) AS cnt,
        COUNT(DISTINCT uid) AS dist_cnt,
        (SELECT COUNT(*) FROM assemblee.acteurs) AS src_cnt
    FROM personnes
) t
WHERE cnt != dist_cnt OR cnt != src_cnt OR cnt = 0;

-- 2. Colonnes obligatoires et domaines.
SELECT error('FAIL [personnes.not_null]: colonne obligatoire NULL, vide ou hors domaine pour ' || uid)
FROM personnes
WHERE uid IS NULL
   OR nom IS NULL OR nom = ''
   OR prenom IS NULL OR prenom = ''
   OR civilite IS DISTINCT FROM 'm' AND civilite IS DISTINCT FROM 'mme'
   OR source IS NULL
LIMIT 1;

-- 3. Slug unique et au format du modèle interne ('marie-dupont').
SELECT error('FAIL [personnes.slug]: slug en double ou mal formé : ' || COALESCE(slug, 'NULL'))
FROM (
    SELECT slug, COUNT(*) OVER (PARTITION BY slug) AS n
    FROM personnes
) t
WHERE n > 1 OR NOT COALESCE(regexp_full_match(slug, '[a-z0-9]+(-[a-z0-9]+)*'), FALSE)
LIMIT 1;

-- 4. Dates cohérentes.
SELECT error('FAIL [personnes.dates]: date_deces < date_naissance pour ' || uid)
FROM personnes
WHERE date_deces < date_naissance
LIMIT 1;

-- 5. Identifiants : un identifiant désigne une seule personne, chaque personne a son uid AN.
SELECT error('FAIL [personne_identifiants.unique]: ' || source || ' ' || valeur || ' en double')
FROM personne_identifiants
GROUP BY source, valeur
HAVING COUNT(*) > 1
LIMIT 1;

SELECT error('FAIL [personne_identifiants.coherence]: identifiant invalide pour ' || COALESCE(i.personne_uid, 'NULL'))
FROM personne_identifiants i
LEFT JOIN personnes p ON p.uid = i.personne_uid
WHERE p.uid IS NULL
   OR i.source NOT IN ('assemblee', 'hatvp')
   OR i.valeur IS NULL OR i.valeur = ''
   OR (i.source = 'assemblee' AND i.valeur != i.personne_uid)
LIMIT 1;

SELECT error('FAIL [personne_identifiants.assemblee]: ' || n || ' personne(s) sans identifiant assemblee')
FROM (
    SELECT COUNT(*) AS n
    FROM personnes
    WHERE uid NOT IN (SELECT personne_uid FROM personne_identifiants WHERE source = 'assemblee')
) t
WHERE n > 0;

-- 6. Références des amendements : chaque auteur et cosignataire existe.
SELECT error('FAIL [personnes.references_amendements]: auteur ' || auteur_uid || ' de ' || uid || ' absent')
FROM amendements
WHERE auteur_uid IS NOT NULL AND auteur_uid NOT IN (SELECT uid FROM personnes)
LIMIT 1;

SELECT error('FAIL [personnes.references_cosignataires]: cosignataire ' || personne_uid || ' de ' || amendement_uid || ' absent')
FROM amendement_cosignataires
WHERE personne_uid NOT IN (SELECT uid FROM personnes)
LIMIT 1;

-- Résumé
SELECT
    'PASS' AS status,
    (SELECT COUNT(*) FROM personnes) AS personnes,
    (SELECT COUNT(*) FROM personne_identifiants WHERE source = 'hatvp') AS identifiants_hatvp;
