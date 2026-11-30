-- =============================================================================
-- Tests SQL CI (DuckDB) pour la table `textes`
-- =============================================================================
-- Périmètre  : 17e législature, dossiers initiés à l'Assemblée nationale
--              (`assemblee.dossiers.legislature = 17` et 1er acte `AN%`),
--              documents législatifs AN (`PRJL`/`PION`, hors `TAP`).
--              Invariants génériques compatibles avec une base mise à jour
--              quotidiennement (états évolutifs).
--              Les spot-checks figés sur l'extrait de référence sont isolés dans
--              `pipeline/sql/checks/tricoteuses/test_textes_snapshot.sql`.
-- Prérequis  : exécuter `pipeline/sql/adapters/tricoteuses/textes.sql` dans la même session DuckDB.
-- Convention : chaque assertion lève `error(...)` si une ligne viole la règle,
--              et la dernière requête renvoie un résumé `PASS` si tout réussit.
-- =============================================================================

-- 1. Grain unique (`uid`) et parité exacte avec `assemblee.documents` ⋈ `assemblee.dossiers` (L17, 1er acte AN%, AN PRJL/PION hors TAP)
--    Vérifie l'absence de doublons sur `uid`, que la table n'est pas vide et que chaque document du périmètre est présent.
SELECT error(
    'FAIL [textes.grain]: COUNT(*)=' || cnt || ' vs DISTINCT uid=' || dist_cnt
    || ' vs documents_in_dossiers(L17_AN)=' || expected_cnt
)
FROM (
    SELECT
        COUNT(*) AS cnt,
        COUNT(DISTINCT uid) AS dist_cnt,
        (
            SELECT COUNT(*)
            FROM assemblee.documents doc
            INNER JOIN assemblee.dossiers dos
                ON dos.uid = json_extract_string(doc.data, '$.dossierRef')
            WHERE dos.legislature = 17
              AND json_extract_string(dos.data, '$.actesLegislatifs[0].codeActe') ILIKE 'AN%'
              AND json_extract_string(doc.data, '$.classification.type.code') IN ('PRJL', 'PION')
              AND substr(doc.uid, 5, 2) = 'AN'
              AND doc.uid NOT ILIKE '%TAP%'
        ) AS expected_cnt
    FROM textes
) t
WHERE cnt != dist_cnt OR cnt != expected_cnt OR cnt = 0;

-- 2. Intégrité référentielle et périmètre (L17, 1er acte AN%) de `dossier_uid` vers `assemblee.dossiers`
--    Vérifie qu'aucun texte ne référence un dossier inexistant, hors 17e législature ou initié hors AN.
SELECT error('FAIL [textes.fk_dossier]: dossier_uid orphelin, hors L17 ou initié hors AN "' || t.dossier_uid || '" pour ' || t.uid)
FROM textes t
LEFT JOIN assemblee.dossiers d
    ON d.uid = t.dossier_uid
   AND d.legislature = 17
   AND json_extract_string(d.data, '$.actesLegislatifs[0].codeActe') ILIKE 'AN%'
WHERE d.uid IS NULL
LIMIT 1;

-- 3. Colonnes obligatoires sans NULL ni libellés vides
--    Vérifie que les identifiants, nature/type, numéro, rang, date de dépôt et source sont toujours renseignés.
SELECT error('FAIL [textes.not_null]: ' || n_nulls || ' ligne(s) avec colonne obligatoire NULL ou vide')
FROM (
    SELECT COUNT(*) AS n_nulls
    FROM textes
    WHERE uid IS NULL
       OR dossier_uid IS NULL
       OR nature IS NULL
       OR TRIM(nature) = ''
       OR type_document IS NULL
       OR TRIM(type_document) = ''
       OR numero IS NULL
       OR TRIM(numero) = ''
       OR rang_dans_dossier IS NULL
       OR date_depot IS NULL
       OR source IS NULL
       OR TRIM(source) = ''
) t
WHERE n_nulls > 0;

-- 4. Plage cohérente de `date_depot` (Ve République)
--    Vérifie qu'aucun texte n'a une date antérieure à 1958 (détecte les erreurs de parsing ou de date sentinelle).
SELECT error('FAIL [textes.date_depot_bounds]: date_depot aberrante (' || date_depot || ') sur ' || uid)
FROM textes
WHERE date_depot < DATE '1958-01-01'
LIMIT 1;

-- 5. Continuité stricte de `rang_dans_dossier` (1..N sans trou ni doublon par dossier)
--    Vérifie que la numérotation séquentielle au sein de chaque dossier démarre à 1 et reste contiguë.
SELECT error(
    'FAIL [textes.rang_continuity]: dossier ' || dossier_uid
    || ' (cnt=' || cnt || ', min=' || min_r || ', max=' || max_r || ', dist=' || dist_r || ')'
)
FROM (
    SELECT
        dossier_uid,
        COUNT(*) AS cnt,
        MIN(rang_dans_dossier) AS min_r,
        MAX(rang_dans_dossier) AS max_r,
        COUNT(DISTINCT rang_dans_dossier) AS dist_r
    FROM textes
    GROUP BY dossier_uid
) s
WHERE min_r != 1 OR max_r != cnt OR dist_r != cnt
LIMIT 1;

-- 6. Filtres de périmètre documentaire (`AN` uniquement, `PRJL`/`PION` uniquement, sans `TAP`)
--    Vérifie qu'aucun document Sénat, texte provisoire TAP ou annexe/résolution n'a été retenu.
SELECT error('FAIL [textes.scope_filters]: document hors périmètre "' || t.uid || '"')
FROM textes t
JOIN assemblee.documents d ON d.uid = t.uid
WHERE substr(t.uid, 5, 2) != 'AN'
   OR t.uid ILIKE '%TAP%'
   OR json_extract_string(d.data, '$.classification.type.code') NOT IN ('PRJL', 'PION')
LIMIT 1;

-- 7. Cohérence et domaine fermé de `nature`
--    Vérifie que `nature` respecte les 4 valeurs attendues et la priorité des marqueurs (%BTC% > %BTA% > PRJL% > proposition).
SELECT error('FAIL [textes.nature_coherence]: nature="' || nature || '" inattendue pour ' || uid)
FROM textes
WHERE nature NOT IN ('texte_commission', 'texte_adopte', 'projet', 'proposition')
   OR nature != CASE
       WHEN uid LIKE '%BTC%' THEN 'texte_commission'
       WHEN uid LIKE '%BTA%' THEN 'texte_adopte'
       WHEN uid LIKE 'PRJL%' THEN 'projet'
       ELSE 'proposition'
   END
LIMIT 1;

-- 8. Valeur constante de `source`
--    Vérifie que toutes les lignes portent bien la source `'canutes'`.
SELECT error('FAIL [textes.source]: source="' || COALESCE(source, 'NULL') || '" inattendue pour ' || uid)
FROM textes
WHERE source != 'canutes'
LIMIT 1;

SELECT 'PASS: test_textes.sql (' || COUNT(*) || ' textes vérifiés)' AS result
FROM textes;
