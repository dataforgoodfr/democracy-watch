-- =============================================================================
-- Tests SQL CI (DuckDB) pour les tables `amendements` et `amendement_cosignataires`
-- =============================================================================
-- Périmètre  : celui de `amendements.sql` (textes du périmètre de `textes`, 17e législature).
--              Invariants valables sur toute version de canutes.
--              Les vérifications figées sur l'extrait du 2026-11-20 sont dans
--              `pipeline/sql/checks/tricoteuses/test_amendements_snapshot.sql`.
-- Prérequis  : exécuter `pipeline/sql/adapters/tricoteuses/amendements.sql` dans la même session DuckDB
--              (les contrôles 1, 10 et 11 lisent ses tables temporaires `source_*`).
-- Convention : chaque assertion lève `error(...)` si une ligne viole la règle,
--              et la dernière requête renvoie un résumé `PASS` si tout réussit.
-- =============================================================================

-- 1. Grain : un uid par ligne, tous les amendements du périmètre présents.
SELECT error('FAIL [amendements.grain]: COUNT(*)=' || cnt || ' vs DISTINCT uid=' || dist_cnt
             || ' vs source=' || expected_cnt)
FROM (
    SELECT
        COUNT(*) AS cnt,
        COUNT(DISTINCT uid) AS dist_cnt,
        (SELECT COUNT(*) FROM source_amendements) AS expected_cnt
    FROM amendements
) t
WHERE cnt != dist_cnt OR cnt != expected_cnt OR cnt = 0;

-- 2. Correspondance des statuts complète : un libellé absent de denouement_libelles laisse statut NULL.
SELECT error('FAIL [amendements.statut_inconnu]: libellé absent de denouement_libelles pour '
             || a.uid || ' : '
             || COALESCE(json_extract_string(s.data, '$.cycleDeVie.etatDesTraitements.etat.libelle'), 'NULL') || ' / '
             || COALESCE(json_extract_string(s.data, '$.cycleDeVie.etatDesTraitements.sousEtat.libelle'), 'NULL'))
FROM amendements a
JOIN assemblee.amendements s USING (uid)
WHERE a.statut IS NULL
LIMIT 1;

-- 3. Valeurs du modèle : statut, dénouement et motif dans leurs types, et cohérents entre eux.
--    Reprend `categorie_du_motif` de DATA_MODEL_V3.sql.
SELECT error('FAIL [amendements.denouement]: statut/dénouement/motif incohérents pour ' || uid
             || ' : ' || statut || ' / ' || COALESCE(denouement, 'NULL') || ' / ' || COALESCE(motif_denouement, 'NULL'))
FROM amendements
WHERE statut NOT IN ('en_recevabilite', 'a_discuter', 'en_traitement', 'traite')
   OR denouement NOT IN ('adopte', 'rejete', 'retire', 'tombe', 'non_soutenu', 'irrecevable', 'autre')
   OR (statut = 'traite') != (denouement IS NOT NULL)
   OR (date_denouement IS NOT NULL AND statut != 'traite')
   OR (motif_denouement IS NOT NULL AND denouement IS DISTINCT FROM CASE
        WHEN motif_denouement = 'adopte_modifie' THEN 'adopte'
        WHEN motif_denouement IN ('retire_avant_publication', 'retire_apres_publication', 'retire_avant_seance') THEN 'retire'
        WHEN motif_denouement IN ('doublon', 'efface', 'satisfait', 'non_examine') THEN 'autre'
        WHEN motif_denouement IN ('irrecevable_40_charge', 'irrecevable_40_autre', 'irrecevable_gage', 'irrecevable_credits',
                 'irrecevable_lolf', 'irrecevable_lolf_autre', 'irrecevable_lolfss', 'irrecevable_lolfss_autre',
                 'irrecevable_premiere_partie', 'irrecevable_seconde_partie', 'irrecevable_98', 'irrecevable_autre',
                 'cavalier_45', 'cavalier_social', 'cavalier_budgetaire', 'entonnoir_45', 'cmp_45',
                 'satisfait_inoperant_42', 'domaine_loi_41', 'reglementaire_37', 'habilitation_38',
                 'injonction_20', 'ordre_du_jour_48', 'ratification_53', 'loi_organique_127',
                 'hors_champ', 'hors_delais') THEN 'irrecevable'
       END)
LIMIT 1;

-- 4. Colonnes obligatoires.
SELECT error('FAIL [amendements.not_null]: colonne obligatoire NULL pour ' || uid)
FROM amendements
WHERE numero IS NULL OR texte_uid IS NULL OR organe_examen_uid IS NULL OR type_auteur IS NULL
   OR (type_auteur = 'Gouvernement' AND auteur_organe_uid IS NULL)
LIMIT 1;

-- 5. Auteur et groupe au dépôt renseignés pour les députés. Tolérance : quelques
--    amendements de l'AN n'ont ni acteurRef ni groupePolitiqueRef (respectivement
--    4 et 5 dans l'extrait du 2026-11-20).
SELECT error('FAIL [amendements.auteur_groupe]: ' || n || ' amendement(s) de député sans auteur ou sans groupe au dépôt')
FROM (SELECT COUNT(*) AS n FROM amendements
      WHERE type_auteur = 'Député' AND (auteur_uid IS NULL OR groupe_uid IS NULL)) t
WHERE n > 20;

-- 6. Sous-amendements : le parent existe dans la table.
SELECT error('FAIL [amendements.parent]: parent_uid absent de amendements : ' || a.parent_uid || ' pour ' || a.uid)
FROM amendements a
LEFT JOIN amendements p ON p.uid = a.parent_uid
WHERE a.parent_uid IS NOT NULL AND p.uid IS NULL
LIMIT 1;

-- 7. Texte propre : plus de balises HTML ni d'entités (numériques ou nommées) encodées.
--    Une entité nommée signalée ici est à ajouter à `decode_entites_nommees`.
--    Les colonnes `*_html` gardent le HTML brut : elles ne sont pas contrôlées ici.
SELECT error('FAIL [amendements.html]: HTML résiduel pour ' || uid || ' : '
             || regexp_extract(COALESCE(dispositif, '') || ' ' || COALESCE(expose_sommaire, ''),
                               '</?[a-zA-Z][^<>]*>|&#[0-9xX][0-9a-fA-F]*;?|&[a-zA-Z]+;'))
FROM amendements
WHERE regexp_matches(COALESCE(dispositif, '') || ' ' || COALESCE(expose_sommaire, ''),
                     '</?[a-zA-Z][^<>]*>|&#[0-9xX]|&[a-zA-Z]+;')
LIMIT 1;

-- 8. Discussions : une position si et seulement si un groupe, et des positions connues.
SELECT error('FAIL [amendements.discussion]: groupe et position incohérents pour ' || uid)
FROM amendements
WHERE (discussion_commune_id IS NULL) != (position_commune IS NULL)
   OR (discussion_identique_id IS NULL) != (position_identique IS NULL)
   OR position_commune NOT IN ('premier', 'milieu', 'dernier')
   OR position_identique NOT IN ('premier', 'milieu', 'dernier')
LIMIT 1;

-- 9. Cosignataires : pas de doublon, jamais l'auteur, rangs continus de 1 à N.
SELECT error('FAIL [amendement_cosignataires.grain]: doublon, auteur ou rangs non continus pour ' || amendement_uid)
FROM (
    SELECT
        c.amendement_uid,
        COUNT(*) AS n,
        COUNT(DISTINCT c.personne_uid) AS n_dist,
        MIN(c.rang) AS rang_min,
        MAX(c.rang) AS rang_max,
        COUNT(DISTINCT c.rang) AS n_rangs,
        BOOL_OR(c.personne_uid = a.auteur_uid) AS contient_auteur
    FROM amendement_cosignataires c
    JOIN amendements a ON a.uid = c.amendement_uid
    GROUP BY c.amendement_uid
) t
WHERE n != n_dist OR rang_min != 1 OR rang_max != n OR n_rangs != n OR contient_auteur
LIMIT 1;

-- 10. Périmètre de `textes` : chaque amendement porte sur un texte du périmètre
--     et a un dossier (INNER JOIN dans l'adaptateur).
SELECT error('FAIL [amendements.perimetre]: texte hors périmètre ou dossier absent pour ' || a.uid)
FROM amendements a
LEFT JOIN source_textes t ON t.uid = a.texte_uid
WHERE t.uid IS NULL OR a.dossier_uid IS NULL OR a.dossier_uid != t.dossier_uid
LIMIT 1;

-- 11. HTML brut : `dispositif_html` et `expose_sommaire_html` sont la chaîne exacte
--     du JSON de l'AN (aucune transformation), et un texte propre a toujours son HTML.
SELECT error('FAIL [amendements.html_brut]: HTML différent de la source ou absent pour ' || a.uid)
FROM amendements a
JOIN source_amendements s USING (uid)
WHERE a.dispositif_html IS DISTINCT FROM json_extract_string(s.data, '$.corps.contenuAuteur.dispositif')
   OR a.expose_sommaire_html IS DISTINCT FROM json_extract_string(s.data, '$.corps.contenuAuteur.exposeSommaire')
   OR (a.dispositif IS NOT NULL AND a.dispositif_html IS NULL)
   OR (a.expose_sommaire IS NOT NULL AND a.expose_sommaire_html IS NULL)
LIMIT 1;

-- Résumé
SELECT
    'PASS' AS status,
    (SELECT COUNT(*) FROM amendements) AS amendements,
    (SELECT COUNT(*) FROM amendements WHERE statut = 'traite') AS traites,
    (SELECT COUNT(*) FROM amendements WHERE dispositif IS NOT NULL) AS avec_dispositif,
    (SELECT COUNT(*) FROM amendement_cosignataires) AS cosignatures;
