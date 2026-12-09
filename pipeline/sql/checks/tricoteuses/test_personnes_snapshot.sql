-- =============================================================================
-- Tests SQL statiques (extrait figé) pour les tables `personnes` et `personne_identifiants`
-- =============================================================================
-- Périmètre  : vérifications sur des uid précis de l'extrait figé
--              `big_search_20261120.duckdb`. Ils ne doivent PAS tourner sur la
--              base mise à jour quotidiennement. Pour les invariants, voir
--              `pipeline/sql/checks/tricoteuses/test_personnes.sql`.
-- Prérequis  : exécuter `pipeline/sql/adapters/tricoteuses/personnes.sql` sur l'extrait du 2026-11-20.
-- =============================================================================

-- 1. Civilité, lieu de naissance et identifiant HATVP.
SELECT error('FAIL [personnes.snapshot_etat_civil]: valeurs inattendues pour PA720614')
FROM personnes
WHERE uid = 'PA720614'
  AND NOT COALESCE(
        slug = 'marine-le-pen'
    AND civilite = 'mme'
    AND date_naissance = DATE '1968-08-05'
    AND lieu_naissance = 'Neuilly-sur-Seine (Hauts-de-Seine)'
    AND (SELECT valeur FROM personne_identifiants WHERE personne_uid = 'PA720614' AND source = 'hatvp') = 'le-pen-marine',
    FALSE);

-- 2. Homonymes : le slug en double reçoit le numéro de l'uid.
SELECT error('FAIL [personnes.snapshot_homonymes]: slug inattendu pour ' || uid)
FROM personnes
WHERE (uid = 'PA494' AND slug IS DISTINCT FROM 'jean-besson-494')
   OR (uid = 'PA497' AND slug IS DISTINCT FROM 'jean-besson-497');

-- 3. Volumes de l'extrait.
SELECT error('FAIL [personnes.snapshot_volumes]: ' || n_personnes || ' personnes, ' || n_identifiants || ' identifiants')
FROM (
    SELECT
        (SELECT COUNT(*) FROM personnes) AS n_personnes,
        (SELECT COUNT(*) FROM personne_identifiants) AS n_identifiants
) t
WHERE n_personnes != 3176 OR n_identifiants != 3749;

-- 4. Toutes les lignes attendues existent (une assertion ci-dessus ne voit rien si l'uid manque).
SELECT error('FAIL [personnes.snapshot_presence]: ' || (3 - n) || ' uid de référence absent(s)')
FROM (
    SELECT COUNT(*) AS n FROM personnes
    WHERE uid IN ('PA720614', 'PA494', 'PA497')
) t
WHERE n != 3;

SELECT 'PASS' AS status;
