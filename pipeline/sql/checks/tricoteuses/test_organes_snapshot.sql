-- =============================================================================
-- Tests SQL statiques (extrait figé) pour les tables `organes` et `groupes_politiques`
-- =============================================================================
-- Périmètre  : vérifications sur des uid précis de l'extrait figé
--              `big_search_20261120.duckdb`. Ils ne doivent PAS tourner sur la
--              base mise à jour quotidiennement. Pour les invariants, voir
--              `pipeline/sql/checks/tricoteuses/test_organes.sql`.
-- Prérequis  : exécuter `pipeline/sql/adapters/tricoteuses/organes.sql` sur l'extrait du 2026-11-20.
-- =============================================================================

-- 1. Chambre déduite du type : groupe de l'AN, commission du Sénat, ministère, parti.
SELECT error('FAIL [organes.snapshot_chambre]: valeurs inattendues pour ' || uid)
FROM organes
WHERE (uid = 'PO845419' AND NOT COALESCE(type = 'GP' AND chambre = 'assemblee' AND nom_court = 'SOC', FALSE))
   OR (uid = 'PO211494' AND NOT COALESCE(type = 'COMSENAT' AND chambre = 'senat' AND nom_court = 'Finances', FALSE))
   OR (uid = 'PO268781' AND NOT COALESCE(type = 'MINISTERE' AND chambre IS NULL, FALSE))
   OR (uid = 'PO684926' AND NOT COALESCE(type = 'PARPOL' AND chambre = 'assemblee', FALSE));

-- 2. Couleur des groupes.
SELECT error('FAIL [groupes_politiques.snapshot_couleur]: couleur inattendue pour ' || organe_uid)
FROM groupes_politiques
WHERE (organe_uid = 'PO845419' AND couleur IS DISTINCT FROM '#F5B4CE')
   OR (organe_uid = 'PO840056' AND couleur IS DISTINCT FROM '#8D949A');

-- 3. Volumes de l'extrait.
SELECT error('FAIL [organes.snapshot_volumes]: ' || n_organes || ' organes, ' || n_groupes || ' groupes')
FROM (
    SELECT
        (SELECT COUNT(*) FROM organes) AS n_organes,
        (SELECT COUNT(*) FROM groupes_politiques) AS n_groupes
) t
WHERE n_organes != 4270 OR n_groupes != 74;

-- 4. Toutes les lignes attendues existent (une assertion ci-dessus ne voit rien si l'uid manque).
SELECT error('FAIL [organes.snapshot_presence]: ' || (4 - n) || ' uid de référence absent(s)')
FROM (
    SELECT COUNT(*) AS n FROM organes
    WHERE uid IN ('PO845419', 'PO211494', 'PO268781', 'PO684926')
) t
WHERE n != 4;

SELECT 'PASS' AS status;
