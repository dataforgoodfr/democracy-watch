-- =============================================================================
-- Tables : `amendements`, `amendement_cosignataires` (SQL DuckDB)
-- =============================================================================
-- Périmètre : amendements de la 17e législature portant sur un texte du périmètre
--   de `textes` : document `PRJL`/`PION` de l'AN (hors `TAP`) rattaché à un dossier
--   lancé à l'AN (1er acte `AN%`). Les amendements sur les dossiers lancés au Sénat
--   et sur les propositions de résolution sont écartés pour l'instant.
-- Grain :
--   - `amendements`               : 1 ligne par amendement (uid), métadonnées, dispositif
--                                   et exposé (HTML brut et texte propre), discussions
--   - `amendement_cosignataires`  : 1 ligne par (amendement, cosignataire), auteur exclu
-- Sources :
--   - `assemblee.amendements` : JSON de l'AN (colonne `data`)
--   - `assemblee.documents`   : rattachement du texte amendé à son dossier
--   - `assemblee.dossiers`    : périmètre (dossiers lancés à l'AN)
-- Prérequis : la table `denouement_libelles` (statuts), créée par
--   `pipeline/sql/model/legal/denouement_libelles.sql` dans la même base.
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

-- Code d'une entité numérique en début de morceau (`x00E8;...`, `233;...`),
-- NULL s'il est mal formé ou n'est pas un caractère valide (0, demi-codets
-- D800-DFFF, au-delà de 10FFFF) : `chr()` planterait dessus.
CREATE OR REPLACE MACRO code_entite_brut(p) AS
    CASE
        WHEN regexp_matches(p, '^[xX][0-9a-fA-F]{1,6};')
            THEN TRY_CAST('0x' || regexp_extract(p, '^[xX]([0-9a-fA-F]+)', 1) AS INTEGER)
        WHEN regexp_matches(p, '^[0-9]{1,7};')
            THEN TRY_CAST(regexp_extract(p, '^([0-9]+)', 1) AS INTEGER)
    END;

CREATE OR REPLACE MACRO code_entite(p) AS
    CASE WHEN code_entite_brut(p) BETWEEN 1 AND 1114111
          AND code_entite_brut(p) NOT BETWEEN 55296 AND 57343
         THEN code_entite_brut(p) END;

-- Décode les entités numériques (`&#x00E8;`, `&#233;`). On découpe sur `&#` :
-- chaque morceau après le premier commence par le code de l'entité. Une
-- entité invalide est laissée telle quelle.
CREATE OR REPLACE MACRO decode_entites_numeriques(s) AS
    array_to_string(list_transform(string_split(s, '&#'), lambda p, i:
        CASE
            WHEN i = 1 THEN p
            WHEN code_entite(p) IS NOT NULL
                THEN chr(code_entite(p)) || p[strpos(p, ';') + 1:]
            ELSE '&#' || p
        END), '');

-- Décode les entités nommées les plus courantes en français. L'extrait du
-- 2026-11-20 n'en contient aucune, mais rien ne garantit qu'il en sera
-- toujours ainsi : le contrôle 7 signale celles qui resteraient.
CREATE OR REPLACE MACRO decode_entites_nommees(s) AS
    replace(replace(replace(replace(replace(replace(replace(replace(replace(replace(
    replace(replace(replace(replace(replace(replace(replace(replace(replace(replace(
        s,
        '&eacute;', 'é'), '&egrave;', 'è'), '&ecirc;', 'ê'), '&agrave;', 'à'), '&acirc;', 'â'),
        '&ccedil;', 'ç'), '&ocirc;', 'ô'), '&icirc;', 'î'), '&ucirc;', 'û'), '&Eacute;', 'É'),
        '&rsquo;', '’'), '&lsquo;', '‘'), '&laquo;', '«'), '&raquo;', '»'), '&hellip;', '…'),
        '&ndash;', '–'), '&mdash;', '—'), '&euro;', '€'), '&deg;', '°'), '&oelig;', 'œ');

-- Retire les balises : fins de paragraphe, de ligne et de liste en retours à
-- la ligne, fins de cellule en espaces, les autres sans rien (`I<sup>er</sup>`
-- donne `Ier`). `&amp;`, `&lt;` et `&gt;` sont décodés avant : une partie des
-- amendements est encodée plusieurs fois, jusqu'à quatre (`&amp;nbsp;`,
-- `&lt;p&gt;`, `Defence &amp;amp;amp;amp; Space`), d'où `&(amp;)+` -> `&`.
-- Le motif de balise exige une lettre après `<`, pour garder
-- un « < » écrit dans le texte (« < 2 000 km »).
CREATE OR REPLACE MACRO retire_balises(html) AS
    regexp_replace(
        regexp_replace(
            regexp_replace(
                replace(replace(regexp_replace(html, '&(amp;)+', '&', 'g'), '&lt;', '<'), '&gt;', '>'),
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
                        decode_entites_nommees(decode_entites_numeriques(retire_balises(html))),
                        '&nbsp;', ' '), '&quot;', '"'), '&apos;', ''''),
                    '[ \t' || chr(160) || chr(8239) || ']+', ' ', 'g'),
                ' ?' || chr(10) || ' ?', chr(10), 'g'),
            chr(10) || '{2,}', chr(10), 'g'),
        chr(10) || ' '), '');


-- -----------------------------------------------------------------------------
-- 2. SOURCES
-- -----------------------------------------------------------------------------

-- Textes amendables du périmètre, mêmes filtres que `textes.sql`.
-- Grain : 1 ligne par document (uid)
CREATE OR REPLACE TEMP TABLE source_textes AS
SELECT
    doc.uid,
    json_extract_string(doc.data, '$.dossierRef') AS dossier_uid
FROM assemblee.documents doc
INNER JOIN assemblee.dossiers dos
    ON dos.uid = json_extract_string(doc.data, '$.dossierRef')
WHERE json_extract_string(doc.data, '$.classification.type.code') IN ('PRJL', 'PION') -- projets et propositions de loi
  AND substr(doc.uid, 5, 2) = 'AN'                                                   -- textes de l'AN
  AND doc.uid NOT ILIKE '%TAP%'                                                      -- hors textes adoptés provisoires
  AND dos.legislature = 17
  AND json_extract_string(dos.data, '$.actesLegislatifs[0].codeActe') ILIKE 'AN%';   -- dossiers lancés à l'AN

-- Amendements sources. L'INNER JOIN sur `source_textes` applique le périmètre.
-- Grain : 1 ligne par amendement (uid)
CREATE OR REPLACE TEMP TABLE source_amendements AS
SELECT
    am.uid,
    am.data,
    t.dossier_uid,
    json_extract_string(data, '$.identification.numeroLong') AS numero,
    TRY_CAST(json_extract_string(data, '$.identification.numeroOrdreDepot') AS INTEGER) AS numero_ordre,
    json_extract_string(data, '$.texteLegislatifRef') AS texte_uid,
    json_extract_string(data, '$.amendementParentRef') AS parent_uid,
    TRY_CAST(LEFT(json_extract_string(data, '$.cycleDeVie.dateDepot'), 10) AS DATE) AS date_depot,
    TRY_CAST(json_extract_string(data, '$.cycleDeVie.dateSort') AS TIMESTAMPTZ) AS date_sort,
    -- Libellé de statut : le sous-état, ou l'état si le sous-état est absent ou vaut 'R'
    -- (code sans signification). Voir `denouement_libelles`.
    COALESCE(
        nullif(json_extract_string(data, '$.cycleDeVie.etatDesTraitements.sousEtat.libelle'), 'R'),
        json_extract_string(data, '$.cycleDeVie.etatDesTraitements.etat.libelle')
    ) AS libelle_statut,
    json_extract_string(data, '$.pointeurFragmentTexte.division.articleDesignationCourte') AS article_vise,
    TRY_CAST(json_extract_string(data, '$.pointeurFragmentTexte.alinea.numero') AS SMALLINT) AS alinea_numero,
    json_extract_string(data, '$.signataires.auteur.typeAuteur') AS type_auteur,
    json_extract_string(data, '$.signataires.auteur.acteurRef') AS auteur_uid,
    COALESCE(
        json_extract_string(data, '$.signataires.auteur.gouvernementRef'),
        json_extract_string(data, '$.signataires.auteur.auteurRapporteurOrganeRef')
    ) AS auteur_organe_uid,
    json_extract_string(data, '$.signataires.auteur.groupePolitiqueRef') AS groupe_uid
FROM assemblee.amendements am
INNER JOIN source_textes t
    ON t.uid = json_extract_string(am.data, '$.texteLegislatifRef')
WHERE am.legislature = 17;


-- -----------------------------------------------------------------------------
-- 3. TABLES
-- -----------------------------------------------------------------------------

CREATE OR REPLACE TABLE amendements AS
SELECT
    a.uid,
    a.numero,
    a.numero_ordre,
    a.texte_uid,
    a.dossier_uid,
    nullif(regexp_extract(a.uid, 'PO[0-9]+'), '') AS organe_examen_uid,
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
    -- Texte propre (affichage, recherche) et HTML brut de l'AN (découpe en alinéas).
    texte_propre(json_extract_string(a.data, '$.corps.contenuAuteur.dispositif')) AS dispositif,
    texte_propre(json_extract_string(a.data, '$.corps.contenuAuteur.exposeSommaire')) AS expose_sommaire,
    json_extract_string(a.data, '$.corps.contenuAuteur.dispositif') AS dispositif_html,
    json_extract_string(a.data, '$.corps.contenuAuteur.exposeSommaire') AS expose_sommaire_html,
    TRY_CAST(json_extract_string(a.data, '$.discussionCommune.idDiscussion') AS INTEGER) AS discussion_commune_id,
    lower(json_extract_string(a.data, '$.discussionCommune.typePosition')) AS position_commune,
    TRY_CAST(json_extract_string(a.data, '$.discussionIdentique.idDiscussion') AS INTEGER) AS discussion_identique_id,
    lower(json_extract_string(a.data, '$.discussionIdentique.typePosition')) AS position_identique,
    'canutes' AS source
FROM source_amendements a
-- Un libellé absent de denouement_libelles laisse statut NULL : les contrôles le refusent.
LEFT JOIN denouement_libelles c
    ON c.chambre = 'assemblee'
   AND c.libelle_source = a.libelle_statut
ORDER BY a.uid;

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
-- 4. MÉTADONNÉES DUCKDB (`COMMENT ON TABLE` / `COMMENT ON COLUMN`)
-- -----------------------------------------------------------------------------
-- Seules les colonnes transformées sont commentées ; les autres sont des
-- extractions JSON directes (chemin visible dans `source_amendements`).

COMMENT ON TABLE amendements IS
    'Périmètre : 17e législature, amendements sur les textes du périmètre de textes (PRJL/PION de l''AN hors TAP, dossiers lancés à l''AN). Grain : 1 ligne par amendement (uid). Identifiants AN (PA..., PO...), pas d''id interne.';

COMMENT ON COLUMN amendements.dossier_uid IS
    'Source : assemblee.documents.data ($.dossierRef) du texte amendé (texteLegislatifRef). Signification : dossier législatif. Transformation : INNER JOIN, jamais NULL (périmètre de textes).';

COMMENT ON COLUMN amendements.organe_examen_uid IS
    'Source : uid de l''amendement. Signification : organe qui examine l''amendement (commission ou séance). Transformation : nullif(regexp_extract(uid, ''PO[0-9]+''), ''''). L''uid est cohérent avec identification.prefixeOrganeExamen ; examenRef désigne parfois un autre organe (1 501 cas dans l''extrait du 2026-11-20, ex. commission permanente au lieu de la commission spéciale).';

COMMENT ON COLUMN amendements.article_vise IS
    'Source : $.pointeurFragmentTexte.division.articleDesignationCourte. Signification : libellé brut de l''article visé, ex. ''APRÈS ART. 15''. Transformation : aucune (article non résolu).';

COMMENT ON COLUMN amendements.auteur_organe_uid IS
    'Source : $.signataires.auteur.gouvernementRef, sinon auteurRapporteurOrganeRef. Signification : organe auteur (Gouvernement, commission du rapporteur). Transformation : COALESCE.';

COMMENT ON COLUMN amendements.groupe_uid IS
    'Source : $.signataires.auteur.groupePolitiqueRef. Signification : groupe politique de l''auteur au moment du dépôt (instantané AN, pas le groupe actuel). Transformation : aucune.';

COMMENT ON COLUMN amendements.statut IS
    'Source : $.cycleDeVie.etatDesTraitements (sousEtat, sinon etat). Signification : en_recevabilite | a_discuter | en_traitement | traite. Transformation : table denouement_libelles.';

COMMENT ON COLUMN amendements.denouement IS
    'Source : idem statut. Signification : adopte | rejete | retire | tombe | non_soutenu | irrecevable | autre ; NULL tant que statut <> ''traite''. Transformation : table denouement_libelles.';

COMMENT ON COLUMN amendements.motif_denouement IS
    'Source : idem statut. Signification : détail du dénouement (valeurs du type motif_denouement, ex. ''cavalier_45''), NULL sans détail. Transformation : table denouement_libelles.';

COMMENT ON COLUMN amendements.date_denouement IS
    'Source : $.cycleDeVie.dateSort. Signification : date du dénouement. Transformation : TIMESTAMPTZ, NULL si statut <> ''traite''.';

COMMENT ON COLUMN amendements.dispositif IS
    'Source : $.corps.contenuAuteur.dispositif. Signification : dispositif en texte propre (affichage, recherche). Transformation : texte_propre (HTML retiré, entités décodées, un alinéa par ligne).';

COMMENT ON COLUMN amendements.expose_sommaire IS
    'Source : $.corps.contenuAuteur.exposeSommaire. Signification : exposé sommaire en texte propre. Transformation : texte_propre (HTML retiré, entités décodées, un paragraphe par ligne).';

COMMENT ON COLUMN amendements.dispositif_html IS
    'Source : $.corps.contenuAuteur.dispositif. Signification : dispositif en HTML, un <p> par alinéa (découpe en alinéas). Transformation : aucune ; une partie des amendements est encodée plusieurs fois par l''AN (&lt;p&gt;, &amp;lt;p&amp;gt;...).';

COMMENT ON COLUMN amendements.expose_sommaire_html IS
    'Source : $.corps.contenuAuteur.exposeSommaire. Signification : exposé sommaire en HTML. Transformation : aucune (même remarque d''encodage que dispositif_html).';

COMMENT ON COLUMN amendements.position_commune IS
    'Source : $.discussionCommune.typePosition. Signification : position dans le groupe de discussion commune (premier | milieu | dernier). Transformation : lower. Idem position_identique avec $.discussionIdentique.';

COMMENT ON TABLE amendement_cosignataires IS
    'Source : $.signataires.cosignatairesRefs. Grain : 1 ligne par (amendement_uid, personne_uid), auteur exclu. rang = ordre de signature, continu de 1 à N.';
