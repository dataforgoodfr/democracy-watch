-- =============================================================================
-- Tests SQL statiques (extrait figé) pour la table `textes`
-- =============================================================================
-- Périmètre  : spot-checks sur des UID et rangs précis issus de l'extrait figé
--              `data/canutes_extract_big_search_20261120.duckdb` (17e législature).
--              Ces tests ne doivent PAS tourner en CI sur la base mise à jour
--              quotidiennement : ils reposent sur des UID propres à cet extrait
--              et des positions exactes (`rang_dans_dossier`) susceptibles de
--              changer si de nouveaux documents sont rattachés au dossier.
--              Pour la CI quotidienne, voir `pipeline/sql/checks/tricoteuses/test_textes.sql`.
-- Prérequis  : exécuter `pipeline/sql/adapters/tricoteuses/textes.sql` sur l'extrait du 2026-11-20.
-- =============================================================================

-- 1. Cohérence du tri procédural : `proposition` (B) précède `texte_commission` (BTC)
--    qui précède `texte_adopte` (BTA) au sein d'un dossier de 1re lecture simple (`DLR5L17N51979`).
SELECT error('FAIL [textes.stage_order]: ordre B -> BTC -> BTA non respecté sur DLR5L17N51979')
FROM (
    SELECT
        MAX(CASE WHEN uid = 'PIONANR5L17B1342' AND nature = 'proposition' THEN rang_dans_dossier END) AS r_b,
        MAX(CASE WHEN uid = 'PIONANR5L17BTC1473' AND nature = 'texte_commission' THEN rang_dans_dossier END) AS r_btc,
        MAX(CASE WHEN uid = 'PIONANR5L17BTA0135' AND nature = 'texte_adopte' THEN rang_dans_dossier END) AS r_bta
    FROM textes
    WHERE dossier_uid = 'DLR5L17N51979'
) t
WHERE NOT COALESCE(r_b = 1 AND r_btc = 2 AND r_bta = 3, FALSE);

-- 2. Spot-check sur les métadonnées initiales du PLF 2025 (`PRJLANR5L17B0324`).
SELECT error('FAIL [textes.spot_check.PRJLANR5L17B0324]: métadonnées PLF 2025 absentes ou inattendues')
FROM (
    SELECT
        COUNT(*) AS cnt,
        COUNT(*) FILTER (
            WHERE dossier_uid = 'DLR5L17N50198'
              AND nature = 'projet'
              AND type_document = 'Projet de loi'
              AND numero = '324'
              AND rang_dans_dossier = 1
              AND date_depot = DATE '2024-10-10'
              AND source = 'canutes'
        ) AS ok_cnt
    FROM textes
    WHERE uid = 'PRJLANR5L17B0324'
) t
WHERE cnt != 1 OR ok_cnt != 1;

-- 3. Séquence exacte des textes AN du PLF 2025 (`DLR5L17N50198`, hors TAP et hors Sénat).
SELECT error('FAIL [textes.spot_check.DLR5L17N50198_order]: séquence AN PLF 2025 inattendue')
FROM (
    SELECT
        COUNT(*) AS cnt,
        MAX(CASE WHEN uid = 'PRJLANR5L17B0324' THEN rang_dans_dossier END) AS r_1,
        MAX(CASE WHEN uid = 'PRJLANR5L17BTA0008' THEN rang_dans_dossier END) AS r_2,
        MAX(CASE WHEN uid = 'PRJLANR5L17B0851' THEN rang_dans_dossier END) AS r_3,
        MAX(CASE WHEN uid = 'PRJLANR5L17BTC0873' THEN rang_dans_dossier END) AS r_4,
        MAX(CASE WHEN uid = 'PRJLANR5L17BTA0042' THEN rang_dans_dossier END) AS r_5
    FROM textes
    WHERE dossier_uid = 'DLR5L17N50198'
) t
WHERE NOT COALESCE(cnt = 5 AND r_1 = 1 AND r_2 = 2 AND r_3 = 3 AND r_4 = 4 AND r_5 = 5, FALSE);

-- 4. Exclusions vérifiées : TAP, Sénat, dossier initié au Sénat, Résolution, Motion et Rapport absents de `textes`.
SELECT error('FAIL [textes.spot_check.exclusions]: document exclu retrouvé (' || uid || ')')
FROM textes
WHERE uid IN (
    'PRJLANR5L17TAP0042',
    'PRJLSNR5S459BTA0048',
    'PIONANR5L17B0482',
    'RIONANR5L17BTA0067',
    'MIONANR5L17-N1',
    'RAPPANR5L17B0291'
)
LIMIT 1;

SELECT 'PASS: test_textes_snapshot.sql (' || COUNT(*) || ' textes dans l''extrait)' AS result
FROM textes;
