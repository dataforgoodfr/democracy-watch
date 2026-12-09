-- =============================================================================
-- Tests SQL CI (DuckDB) pour les tables `organes` et `groupes_politiques`
-- =============================================================================
-- Périmètre  : invariants génériques, compatibles avec une base mise à jour
--              quotidiennement. Les spot-checks figés sur l'extrait de référence
--              sont dans `pipeline/sql/checks/tricoteuses/test_organes_snapshot.sql`.
-- Prérequis  : exécuter les adaptateurs `pipeline/sql/adapters/tricoteuses/`
--              (dont `organes.sql` et `amendements.sql`) dans la même session DuckDB.
-- Convention : chaque assertion lève `error(...)` si une ligne viole la règle,
--              et la dernière requête renvoie un résumé `PASS` si tout réussit.
-- =============================================================================

-- 1. Grain unique (`uid`) et parité avec `assemblee.organes` hors circonscriptions.
SELECT error(
    'FAIL [organes.grain]: COUNT(*)=' || cnt || ' vs DISTINCT uid=' || dist_cnt
    || ' vs assemblee.organes(hors CIRCONSCRIPTION)=' || src_cnt
)
FROM (
    SELECT
        COUNT(*) AS cnt,
        COUNT(DISTINCT uid) AS dist_cnt,
        (
            SELECT COUNT(*)
            FROM assemblee.organes
            WHERE json_extract_string(data, '$.codeType') IS DISTINCT FROM 'CIRCONSCRIPTION'
        ) AS src_cnt
    FROM organes
) t
WHERE cnt != dist_cnt OR cnt != src_cnt OR cnt = 0;

-- 2. Colonnes obligatoires.
SELECT error('FAIL [organes.not_null]: colonne obligatoire NULL ou vide pour ' || uid)
FROM organes
WHERE uid IS NULL OR type IS NULL OR nom IS NULL OR TRIM(nom) = '' OR source IS NULL
LIMIT 1;

-- 3. Chambre cohérente avec le type : types du Sénat -> senat, hors Parlement -> NULL.
SELECT error('FAIL [organes.chambre]: chambre ' || COALESCE(chambre, 'NULL') || ' incohérente pour ' || uid || ' (' || type || ')')
FROM organes
WHERE chambre IS NOT NULL AND chambre NOT IN ('assemblee', 'senat')
   OR (type IN ('SENAT', 'COMSENAT', 'COMSPSENAT', 'DELEGSENAT', 'GROUPESENAT') AND chambre IS DISTINCT FROM 'senat')
   OR (type IN ('GOUVERNEMENT', 'MINISTERE', 'PRESREP', 'CONSTITU', 'HCJ', 'CJR', 'API', 'ORGEXTPARL') AND chambre IS NOT NULL)
LIMIT 1;

-- 4. Dates cohérentes.
SELECT error('FAIL [organes.dates]: date_fin < date_debut pour ' || uid)
FROM organes
WHERE date_fin < date_debut
LIMIT 1;

-- 5. Groupes politiques : uniquement GP / GROUPESENAT, tous présents dans `organes`, couleur #RRGGBB.
SELECT error('FAIL [groupes_politiques.coherence]: groupe invalide ' || g.organe_uid)
FROM groupes_politiques g
LEFT JOIN organes o ON o.uid = g.organe_uid
WHERE o.uid IS NULL
   OR g.type NOT IN ('GP', 'GROUPESENAT')
   OR g.type != o.type
   OR NOT regexp_full_match(COALESCE(g.couleur, '#000000'), '#[0-9A-Fa-f]{6}')
LIMIT 1;

SELECT error('FAIL [groupes_politiques.complet]: ' || n || ' organe(s) GP / GROUPESENAT absent(s) de groupes_politiques')
FROM (
    SELECT COUNT(*) AS n
    FROM organes
    WHERE type IN ('GP', 'GROUPESENAT')
      AND uid NOT IN (SELECT organe_uid FROM groupes_politiques)
) t
WHERE n > 0;

-- 6. Références des amendements : chaque organe cité existe.
SELECT error('FAIL [organes.references_amendements]: organe ' || ref || ' cité par ' || amendement_uid || ' absent')
FROM (
    SELECT uid AS amendement_uid, unnest([organe_examen_uid, auteur_organe_uid]) AS ref
    FROM amendements
) t
WHERE ref IS NOT NULL AND ref NOT IN (SELECT uid FROM organes)
LIMIT 1;

SELECT error('FAIL [groupes_politiques.references_amendements]: groupe ' || groupe_uid || ' cité par ' || uid || ' absent')
FROM amendements
WHERE groupe_uid IS NOT NULL AND groupe_uid NOT IN (SELECT organe_uid FROM groupes_politiques)
LIMIT 1;

-- Résumé
SELECT
    'PASS' AS status,
    (SELECT COUNT(*) FROM organes) AS organes,
    (SELECT COUNT(*) FROM organes WHERE chambre IS NULL) AS hors_parlement,
    (SELECT COUNT(*) FROM groupes_politiques) AS groupes_politiques;
