-- =============================================================================
-- Tests SQL statiques (extrait figé) pour les tables d'amendements
-- =============================================================================
-- Périmètre  : vérifications sur des uid précis de l'extrait figé
--              `big_search_20261120.duckdb` (17e législature). Ils ne doivent
--              PAS tourner sur la base mise à jour quotidiennement : un
--              amendement peut changer de statut. Pour les invariants, voir
--              `pipeline/sql/checks/tricoteuses/test_amendements.sql`.
-- Prérequis  : exécuter `pipeline/sql/adapters/tricoteuses/amendements.sql` sur l'extrait du 2026-11-20.
-- =============================================================================

-- 1. Amendement de séance non soutenu, avec groupe, article additionnel, discussion commune et 7 cosignataires.
SELECT error('FAIL [amendements.snapshot_non_soutenu]: valeurs inattendues pour AMANR5L17PO838901B3210P1D1N003220')
FROM amendements a
WHERE a.uid = 'AMANR5L17PO838901B3210P1D1N003220'
  AND NOT COALESCE(
        a.numero = 'I-3220'
    AND a.texte_uid = 'PRJLANR5L17B3210'
    AND a.dossier_uid = 'DLR5L17N54629'
    AND a.organe_examen_uid = 'PO838901'
    AND a.article_vise = 'APRÈS ART. 15'
    AND a.date_depot = DATE '2026-10-10'
    AND a.auteur_uid = 'PA942'
    AND a.groupe_uid = 'PO845485'
    AND a.statut = 'traite' AND a.denouement = 'non_soutenu' AND a.motif_denouement IS NULL
    AND a.discussion_commune_id = 43575 AND a.position_commune = 'milieu'
    -- HTML retiré, entités décodées, `I<sup>er</sup>` recollé, un paragraphe par ligne.
    AND a.dispositif LIKE 'I. – À la fin de la première phrase%'
    AND a.dispositif LIKE '%« 30 000 € ».' || chr(10) || 'II. – La perte%'
    AND a.dispositif LIKE '%du titre Ier du livre III%'
    -- HTML brut conservé : balises de paragraphe présentes.
    AND a.dispositif_html LIKE '<p style="text-align: justify;">I.&nbsp;&#x2013;%',
    FALSE);

SELECT error('FAIL [amendement_cosignataires.snapshot]: 7 cosignataires attendus, PA267763 au rang 1 et PA720960 au rang 7')
FROM (
    SELECT
        COUNT(*) AS n,
        MAX(CASE WHEN rang = 1 THEN personne_uid END) AS premier,
        MAX(CASE WHEN rang = 7 THEN personne_uid END) AS dernier
    FROM amendement_cosignataires
    WHERE amendement_uid = 'AMANR5L17PO838901B3210P1D1N003220'
) t
WHERE NOT COALESCE(n = 7 AND premier = 'PA267763' AND dernier = 'PA720960', FALSE);

-- 2. Statuts hors séance : irrecevable (cavalier) et retiré avant publication.
SELECT error('FAIL [amendements.snapshot_statuts]: statut inattendu pour ' || uid)
FROM amendements
WHERE (uid = 'AMANR5L17PO838901BTC0475P0D1N000013'
       AND NOT COALESCE(statut = 'traite' AND denouement = 'irrecevable' AND motif_denouement = 'cavalier_45', FALSE))
   OR (uid = 'AMANR5L17PO419604B0324P2D1N000004'
       AND NOT COALESCE(statut = 'traite' AND denouement = 'retire' AND motif_denouement = 'retire_avant_publication', FALSE));

-- 3. Amendement du Gouvernement : auteur institutionnel, sans député ni groupe.
SELECT error('FAIL [amendements.snapshot_gouvernement]: auteur inattendu pour AMANR5L17PO838901B0324P2D1N001311')
FROM amendements
WHERE uid = 'AMANR5L17PO838901B0324P2D1N001311'
  AND NOT COALESCE(type_auteur = 'Gouvernement' AND auteur_organe_uid = 'PO847639'
                   AND auteur_uid IS NULL AND groupe_uid IS NULL, FALSE);

-- 4. Groupe au dépôt, pas groupe actuel : PA822617 a quitté LIOT (PO845485) pour
--    Socialistes et apparentés (PO845419) ; ses amendements gardent le groupe du moment.
SELECT error('FAIL [amendements.snapshot_groupe_depot]: groupe au dépôt inattendu pour ' || uid)
FROM amendements
WHERE (uid = 'AMANR5L17PO59048B0324P1D1N000684'
       AND NOT COALESCE(auteur_uid = 'PA822617' AND groupe_uid = 'PO845485', FALSE))
   OR (uid = 'AMANR5L17PO420120B1907P0D1N000806'
       AND NOT COALESCE(auteur_uid = 'PA822617' AND groupe_uid = 'PO845419', FALSE));

-- 5. Toutes les lignes attendues existent (une assertion ci-dessus ne voit rien si l'uid manque).
SELECT error('FAIL [amendements.snapshot_presence]: ' || (6 - n) || ' uid de référence absent(s)')
FROM (
    SELECT COUNT(*) AS n FROM amendements
    WHERE uid IN ('AMANR5L17PO838901B3210P1D1N003220', 'AMANR5L17PO838901BTC0475P0D1N000013',
                  'AMANR5L17PO419604B0324P2D1N000004', 'AMANR5L17PO838901B0324P2D1N001311',
                  'AMANR5L17PO59048B0324P1D1N000684', 'AMANR5L17PO420120B1907P0D1N000806')
) t
WHERE n != 6;

SELECT 'PASS' AS status;
