-- =============================================================================
-- Tables : `amendements`, `amendement_contenus`, `amendement_cosignataires` (SQL DuckDB)
-- =============================================================================
-- Périmètre : amendements de la 17e législature (`assemblee.amendements.legislature = 17`).
-- Grain :
--   - `amendements`               : 1 ligne par amendement (uid)
--   - `amendement_contenus`       : 1 ligne par amendement (dispositif, exposé, discussions)
--   - `amendement_cosignataires`  : 1 ligne par (amendement, cosignataire), auteur exclu
-- Sources :
--   - `assemblee.amendements` : JSON de l'AN (colonne `data`)
--   - `assemblee.documents`   : rattachement du texte amendé à son dossier
-- Choix (version simple, à reprendre lors du passage au modèle interne) :
--   - tout est identifié par les uid de l'AN (`PA...`, `PO...`), pas par des id entiers ;
--   - l'article visé n'est pas résolu : on garde le libellé brut (`article_vise`) et
--     le numéro d'alinéa ;
--   - le groupe de l'auteur est celui que l'AN a figé dans l'amendement au dépôt
--     (`groupePolitiqueRef`), pas son groupe actuel.
-- =============================================================================


-- -----------------------------------------------------------------------------
-- 1. NETTOYAGE DU TEXTE (le JSON de l'AN contient du HTML)
-- -----------------------------------------------------------------------------

-- Décode les entités numériques (`&#x00E8;`, `&#233;`). On découpe sur `&#` :
-- chaque morceau après le premier commence par le code de l'entité.
CREATE OR REPLACE MACRO decode_entites_numeriques(s) AS
    array_to_string(list_transform(string_split(s, '&#'), lambda p, i:
        CASE
            WHEN i = 1 THEN p
            WHEN regexp_matches(p, '^[xX][0-9a-fA-F]{1,6};')
                THEN chr(('0x' || regexp_extract(p, '^[xX]([0-9a-fA-F]+)', 1))::INTEGER) || p[strpos(p, ';') + 1:]
            WHEN regexp_matches(p, '^[0-9]{1,7};')
                THEN chr(regexp_extract(p, '^([0-9]+)', 1)::INTEGER) || p[strpos(p, ';') + 1:]
            ELSE '&#' || p
        END), '');

-- Retire les balises : fins de paragraphe, de ligne et de liste en retours à
-- la ligne, fins de cellule en espaces, les autres sans rien (`I<sup>er</sup>`
-- donne `Ier`). `&amp;`, `&lt;` et `&gt;` sont décodés avant : une partie des
-- amendements est encodée deux ou trois fois (`&amp;nbsp;`, `&lt;p&gt;`,
-- `R&amp;amp;D`). Le motif de balise exige une lettre après `<`, pour garder
-- un « < » écrit dans le texte (« < 2 000 km »).
CREATE OR REPLACE MACRO retire_balises(html) AS
    regexp_replace(
        regexp_replace(
            regexp_replace(
                replace(replace(replace(replace(html, '&amp;amp;', '&'), '&amp;', '&'), '&lt;', '<'), '&gt;', '>'),
                '</p>|<br\s*/?>|</tr>|</li>|</div>', chr(10), 'gi'),
            '</t[dh]>', ' ', 'gi'),
        '</?[a-zA-Z][^<>]*>', '', 'g');

-- HTML -> texte propre : balises retirées, entités décodées, espaces (dont
-- insécables) réduits, lignes vides supprimées.
CREATE OR REPLACE MACRO texte_propre(html) AS
    nullif(trim(
        regexp_replace(                                      -- lignes vides
            regexp_replace(                                  -- espaces en bord de ligne
                regexp_replace(                              -- suites d'espaces -> 1 espace
                    replace(replace(replace(
                        decode_entites_numeriques(retire_balises(html)),
                        '&nbsp;', ' '), '&quot;', '"'), '&apos;', ''''),
                    '[ \t' || chr(160) || chr(8239) || ']+', ' ', 'g'),
                ' ?' || chr(10) || ' ?', chr(10), 'g'),
            chr(10) || '{2,}', chr(10), 'g'),
        chr(10) || ' '), '');


-- -----------------------------------------------------------------------------
-- 2. SOURCE
-- -----------------------------------------------------------------------------

CREATE OR REPLACE TEMP TABLE source_amendements AS
SELECT
    uid,
    data,
    json_extract_string(data, '$.identification.numeroLong') AS numero,
    TRY_CAST(json_extract_string(data, '$.identification.numeroOrdreDepot') AS INTEGER) AS numero_ordre,
    json_extract_string(data, '$.texteLegislatifRef') AS texte_uid,
    json_extract_string(data, '$.amendementParentRef') AS parent_uid,
    TRY_CAST(LEFT(json_extract_string(data, '$.cycleDeVie.dateDepot'), 10) AS DATE) AS date_depot,
    TRY_CAST(json_extract_string(data, '$.cycleDeVie.dateSort') AS TIMESTAMPTZ) AS date_sort,
    json_extract_string(data, '$.cycleDeVie.etatDesTraitements.etat.libelle') AS etat,
    json_extract_string(data, '$.cycleDeVie.etatDesTraitements.sousEtat.libelle') AS sous_etat,
    json_extract_string(data, '$.pointeurFragmentTexte.division.articleDesignationCourte') AS article_vise,
    TRY_CAST(json_extract_string(data, '$.pointeurFragmentTexte.alinea.numero') AS SMALLINT) AS alinea_numero,
    json_extract_string(data, '$.signataires.auteur.typeAuteur') AS type_auteur,
    json_extract_string(data, '$.signataires.auteur.acteurRef') AS auteur_uid,
    COALESCE(
        json_extract_string(data, '$.signataires.auteur.gouvernementRef'),
        json_extract_string(data, '$.signataires.auteur.auteurRapporteurOrganeRef')
    ) AS auteur_organe_uid,
    json_extract_string(data, '$.signataires.auteur.groupePolitiqueRef') AS groupe_uid
FROM assemblee.amendements
WHERE legislature = 17;


-- -----------------------------------------------------------------------------
-- 3. CORRESPONDANCE DES STATUTS
-- -----------------------------------------------------------------------------
-- (état, sous-état) de l'AN -> (statut, dénouement, motif) du modèle interne
-- (types `statut_amendement`, `categorie_denouement`, `motif_denouement`).
-- Un sous-état NULL dans cette table vaut pour tous les sous-états de l'état.
-- Une combinaison absente donne un statut NULL, que les contrôles refusent :
-- un nouveau libellé de l'AN doit être ajouté ici.
-- L'état prime sur `cycleDeVie.sort` : 3 amendements « A discuter » ont un sort
-- (Adopté, Rejeté) dans l'extrait du 2026-11-20, ils restent `a_discuter`.

CREATE OR REPLACE TEMP TABLE correspondance_statuts (etat, sous_etat, statut, denouement, motif_denouement) AS
VALUES
    ('A discuter',     NULL,                             'a_discuter',    NULL,          NULL),
    ('En traitement',  NULL,                             'en_traitement', NULL,          NULL),
    ('Discuté',        'Adopté',                         'traite',        'adopte',      NULL),
    ('Discuté',        'Rejeté',                         'traite',        'rejete',      NULL),
    ('Discuté',        'Tombé',                          'traite',        'tombe',       NULL),
    ('Discuté',        'Non soutenu',                    'traite',        'non_soutenu', NULL),
    ('Discuté',        'Retiré',                         'traite',        'retire',      NULL),
    ('Retiré',         'Retiré avant publication',       'traite',        'retire',      'retire_avant_publication'),
    ('Retiré',         'Retiré après publication',       'traite',        'retire',      'retire_apres_publication'),
    ('Retiré',         'R',                              'traite',        'retire',      NULL),
    ('Irrecevable 40', 'Charge',                         'traite',        'irrecevable', 'irrecevable_40_charge'),
    ('Irrecevable 40', 'Gage',                           'traite',        'irrecevable', 'irrecevable_gage'),
    ('Irrecevable 40', 'Crédits',                        'traite',        'irrecevable', 'irrecevable_credits'),
    ('Irrecevable 40', 'Cavalier social',                'traite',        'irrecevable', 'cavalier_social'),
    ('Irrecevable 40', 'Cavalier budgétaire',            'traite',        'irrecevable', 'cavalier_budgetaire'),
    ('Irrecevable 40', 'Irr en première partie',         'traite',        'irrecevable', 'irrecevable_premiere_partie'),
    ('Irrecevable 40', 'Irr en seconde partie',          'traite',        'irrecevable', 'irrecevable_seconde_partie'),
    ('Irrecevable 40', 'Autres irr LOLF',                'traite',        'irrecevable', 'irrecevable_lolf_autre'),
    ('Irrecevable 40', 'Autres irr LOLFSS',              'traite',        'irrecevable', 'irrecevable_lolfss_autre'),
    ('Irrecevable',    'Cavalier (45)',                  'traite',        'irrecevable', 'cavalier_45'),
    ('Irrecevable',    'Entonnoir (45)',                 'traite',        'irrecevable', 'entonnoir_45'),
    ('Irrecevable',    'Sous-amendement (98)',           'traite',        'irrecevable', 'irrecevable_98'),
    ('Irrecevable',    'Autre irrecevabilité',           'traite',        'irrecevable', 'irrecevable_autre'),
    ('Irrecevable',    'Autre irrecevabilité 40',        'traite',        'irrecevable', 'irrecevable_40_autre'),
    ('Irrecevable',    'Satisfait ou inopérant (42)',    'traite',        'irrecevable', 'satisfait_inoperant_42'),
    ('Irrecevable',    'Domaine de la loi (41)',         'traite',        'irrecevable', 'domaine_loi_41'),
    ('Irrecevable',    'Disposition réglementaire (37)', 'traite',        'irrecevable', 'reglementaire_37'),
    ('Irrecevable',    'Champ de l''habilitation (38)',  'traite',        'irrecevable', 'habilitation_38'),
    ('Irrecevable',    'Injonction (20)',                'traite',        'irrecevable', 'injonction_20'),
    ('Irrecevable',    'Ordre du jour (48)',             'traite',        'irrecevable', 'ordre_du_jour_48'),
    ('Irrecevable',    'Ratification traité (53)',       'traite',        'irrecevable', 'ratification_53'),
    ('Irrecevable',    'Domaine loi organique (127)',    'traite',        'irrecevable', 'loi_organique_127'),
    ('Irrecevable',    'Hors champ',                     'traite',        'irrecevable', 'hors_champ'),
    ('Irrecevable',    'Hors-délais',                    'traite',        'irrecevable', 'hors_delais'),
    ('Irrecevable',    'R',                              'traite',        'irrecevable', NULL),
    -- Doublon et effacé sont dans la catégorie `autre` du modèle.
    ('Irrecevable',    'Doublon',                        'traite',        'autre',       'doublon'),
    ('effacé',         NULL,                             'traite',        'autre',       'efface');


-- -----------------------------------------------------------------------------
-- 4. TABLES
-- -----------------------------------------------------------------------------

CREATE OR REPLACE TABLE amendements AS
SELECT
    a.uid,
    a.numero,
    a.numero_ordre,
    a.texte_uid,
    json_extract_string(doc.data, '$.dossierRef') AS dossier_uid,
    regexp_extract(a.uid, 'PO[0-9]+') AS organe_examen_uid,
    a.parent_uid,
    a.date_depot,
    a.article_vise,
    a.alinea_numero,
    a.type_auteur,
    a.auteur_uid,
    a.auteur_organe_uid,
    a.groupe_uid,
    c.statut,
    c.denouement,
    c.motif_denouement,
    CASE WHEN c.statut = 'traite' THEN a.date_sort END AS date_denouement,
    'canutes' AS source
FROM source_amendements a
LEFT JOIN assemblee.documents doc
    ON doc.uid = a.texte_uid
-- Correspondance exacte sur le sous-état, sinon ligne générique de l'état (sous_etat NULL).
LEFT JOIN correspondance_statuts c
    ON c.etat = a.etat
   AND (c.sous_etat = a.sous_etat
        OR (c.sous_etat IS NULL
            AND NOT EXISTS (SELECT 1 FROM correspondance_statuts c2
                            WHERE c2.etat = a.etat AND c2.sous_etat = a.sous_etat)))
ORDER BY a.uid;

CREATE OR REPLACE TABLE amendement_contenus AS
SELECT
    uid AS amendement_uid,
    texte_propre(json_extract_string(data, '$.corps.contenuAuteur.dispositif')) AS dispositif,
    texte_propre(json_extract_string(data, '$.corps.contenuAuteur.exposeSommaire')) AS expose_sommaire,
    TRY_CAST(json_extract_string(data, '$.discussionCommune.idDiscussion') AS INTEGER) AS discussion_commune_id,
    lower(json_extract_string(data, '$.discussionCommune.typePosition')) AS position_commune,
    TRY_CAST(json_extract_string(data, '$.discussionIdentique.idDiscussion') AS INTEGER) AS discussion_identique_id,
    lower(json_extract_string(data, '$.discussionIdentique.typePosition')) AS position_identique
FROM source_amendements
ORDER BY uid;

-- Les cosignataires sont lus dans le JSON plutôt que dans
-- `assemblee.deputes_signataires_amendements`, qui ne donne pas l'ordre de signature.
CREATE OR REPLACE TABLE amendement_cosignataires AS
WITH signatures AS (
    -- Première signature de chaque cosignataire, auteur écarté.
    SELECT
        a.uid AS amendement_uid,
        cosig.personne_uid,
        min(cosig.idx) AS idx
    FROM source_amendements a
    CROSS JOIN UNNEST(json_extract_string(a.data, '$.signataires.cosignatairesRefs[*]'))
        WITH ORDINALITY AS cosig(personne_uid, idx)
    WHERE cosig.personne_uid IS DISTINCT FROM a.auteur_uid
    GROUP BY ALL
)
SELECT
    amendement_uid,
    personne_uid,
    -- Rang recalculé après avoir écarté l'auteur, pour rester continu (1..N).
    row_number() OVER (PARTITION BY amendement_uid ORDER BY idx)::SMALLINT AS rang
FROM signatures
ORDER BY amendement_uid, rang;


-- -----------------------------------------------------------------------------
-- 5. MÉTADONNÉES DUCKDB (`COMMENT ON TABLE` / `COMMENT ON COLUMN`)
-- -----------------------------------------------------------------------------
-- Seules les colonnes transformées sont commentées ; les autres sont des
-- extractions JSON directes (chemin visible dans `source_amendements`).

COMMENT ON TABLE amendements IS
    'Périmètre : 17e législature (assemblee.amendements.legislature = 17). Grain : 1 ligne par amendement (uid). Identifiants AN (PA..., PO...), pas d''id interne.';

COMMENT ON COLUMN amendements.dossier_uid IS
    'Source : assemblee.documents.data ($.dossierRef) du texte amendé (texteLegislatifRef). Signification : dossier législatif. Transformation : LEFT JOIN, NULL si le texte est absent de assemblee.documents.';

COMMENT ON COLUMN amendements.organe_examen_uid IS
    'Source : uid de l''amendement. Signification : organe qui examine l''amendement (commission ou séance). Transformation : regexp_extract(uid, ''PO[0-9]+'').';

COMMENT ON COLUMN amendements.article_vise IS
    'Source : $.pointeurFragmentTexte.division.articleDesignationCourte. Signification : libellé brut de l''article visé, ex. ''APRÈS ART. 15''. Transformation : aucune (article non résolu).';

COMMENT ON COLUMN amendements.auteur_organe_uid IS
    'Source : $.signataires.auteur.gouvernementRef, sinon auteurRapporteurOrganeRef. Signification : organe auteur (Gouvernement, commission du rapporteur). Transformation : COALESCE.';

COMMENT ON COLUMN amendements.groupe_uid IS
    'Source : $.signataires.auteur.groupePolitiqueRef. Signification : groupe politique de l''auteur au moment du dépôt (instantané AN, pas le groupe actuel). Transformation : aucune.';

COMMENT ON COLUMN amendements.statut IS
    'Source : $.cycleDeVie.etatDesTraitements (etat, sousEtat). Signification : en_recevabilite | a_discuter | en_traitement | traite. Transformation : table correspondance_statuts.';

COMMENT ON COLUMN amendements.denouement IS
    'Source : idem statut. Signification : adopte | rejete | retire | tombe | non_soutenu | irrecevable | autre ; NULL tant que statut <> ''traite''. Transformation : table correspondance_statuts.';

COMMENT ON COLUMN amendements.motif_denouement IS
    'Source : idem statut. Signification : détail du dénouement (valeurs du type motif_denouement, ex. ''cavalier_45''), NULL sans détail. Transformation : table correspondance_statuts.';

COMMENT ON COLUMN amendements.date_denouement IS
    'Source : $.cycleDeVie.dateSort. Signification : date du dénouement. Transformation : TIMESTAMPTZ, NULL si statut <> ''traite''.';

COMMENT ON TABLE amendement_contenus IS
    'Grain : 1 ligne par amendement. Dispositif et exposé en texte propre (HTML retiré, entités décodées, paragraphes séparés par des retours à la ligne), groupes de discussion commune et identique avec la position (premier | milieu | dernier).';

COMMENT ON TABLE amendement_cosignataires IS
    'Source : $.signataires.cosignatairesRefs. Grain : 1 ligne par (amendement_uid, personne_uid), auteur exclu. rang = ordre de signature, continu de 1 à N.';
