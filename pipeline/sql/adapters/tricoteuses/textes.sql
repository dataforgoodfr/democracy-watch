-- =============================================================================
-- Table : `textes` (SQL DuckDB)
-- =============================================================================
-- Périmètre : 17e législature, dossiers initiés à l'Assemblée nationale (1er acte AN%),
--             documents législatifs AN (`PRJL`/`PION`, hors textes adoptés provisoires `TAP`).
-- Grain : 1 ligne par document (`assemblee.documents.uid`) rattaché à un dossier de ce périmètre.
-- Sources :
--   - `assemblee.documents` : métadonnées documentaires (type, notice, dates)
--   - `assemblee.dossiers`  : périmètre des dossiers (17e législature / L17) + arbre `actesLegislatifs`
--                             pour ordonner chronologiquement les textes
-- =============================================================================

CREATE OR REPLACE TABLE textes AS
WITH RECURSIVE

-- -----------------------------------------------------------------------------
-- 1. SOURCES
-- -----------------------------------------------------------------------------

-- Dossiers sources (17e législature, initiés à l'Assemblée nationale).
-- Filtre sur le 1er acte (`AN%`) pour écarter les dossiers initiés au Sénat (`SN1`)
-- tout en conservant les textes de navette des dossiers initiés à l'AN.
-- Grain : 1 ligne par dossier (uid)
source_dossiers AS (
    SELECT
        uid,
        data
    FROM assemblee.dossiers
    WHERE legislature = 17
      AND json_extract_string(data, '$.actesLegislatifs[0].codeActe') ILIKE 'AN%'
),

-- Documents sources : extraction des champs JSON utiles, filtrés aux textes législatifs AN (`PRJL`/`PION`, hors `TAP`).
-- Grain : 1 ligne par document (uid)
-- Note date : `BTA` (Texte adopté) en séance n'ayant pas de `dateDepot`,
-- on se replie sur `dateCreation`, puis `datePublication`, en prenant `LEFT(..., 10)`
-- pour éviter tout décalage d'un jour lié aux fuseaux horaires.
source_documents AS (
    SELECT
        uid,
        json_extract_string(data, '$.dossierRef') AS dossier_uid,
        json_extract_string(data, '$.classification.type.libelle') AS type_document,
        json_extract_string(data, '$.notice.numNotice') AS numero,
        COALESCE(
            TRY_CAST(LEFT(json_extract_string(data, '$.cycleDeVie.chrono.dateDepot'), 10) AS DATE),
            TRY_CAST(LEFT(json_extract_string(data, '$.cycleDeVie.chrono.dateCreation'), 10) AS DATE),
            TRY_CAST(LEFT(json_extract_string(data, '$.cycleDeVie.chrono.datePublication'), 10) AS DATE)
        ) AS date_depot
    FROM assemblee.documents
    WHERE json_extract_string(data, '$.classification.type.code') IN ('PRJL', 'PION') -- projets et propositions de loi uniquement (écarte rapports, avis, études d'impact…)
      AND substr(uid, 5, 2) = 'AN'                                                   -- textes de l'Assemblée nationale uniquement (écarte les textes du Sénat `SN`)
      AND uid NOT ILIKE '%TAP%'                                                      -- écarte les textes adoptés provisoires (doublons des `BTA` définitifs)
),

-- -----------------------------------------------------------------------------
-- 2. APLATISSEMENT RÉCURSIF DE L'ARBRE `actesLegislatifs`
-- -----------------------------------------------------------------------------
-- Parcours récursif de tous les niveaux de `actesLegislatifs` afin de calculer
-- `sort_path` (`001.002.001.003`), qui donne l'ordre procédural exact de chaque
-- événement dans le dossier.

actes_tous AS (
    -- Cas de base (niveau 1)
    SELECT
        d.uid AS dossier_uid,
        elem.idx::INTEGER AS top_idx,
        LPAD(elem.idx::VARCHAR, 3, '0') AS sort_path,
        elem.acte_json
    FROM source_dossiers d
    CROSS JOIN UNNEST(TRY_CAST(json_extract(d.data, '$.actesLegislatifs') AS JSON[]))
        WITH ORDINALITY AS elem(acte_json, idx)

    UNION ALL

    -- Étape récursive (niveaux 2..N)
    SELECT
        parent.dossier_uid,
        parent.top_idx,
        parent.sort_path || '.' || LPAD(elem.idx::VARCHAR, 3, '0') AS sort_path,
        elem.acte_json
    FROM actes_tous parent
    CROSS JOIN UNNEST(TRY_CAST(json_extract(parent.acte_json, '$.actesLegislatifs') AS JSON[]))
        WITH ORDINALITY AS elem(acte_json, idx)
),

-- -----------------------------------------------------------------------------
-- 3. PREMIÈRE APPARITION DE CHAQUE DOCUMENT DANS LE PARCOURS LÉGISLATIF
-- -----------------------------------------------------------------------------
-- Un acte peut référencer un ou plusieurs documents via 4 emplacements JSON.
-- `WITH ORDINALITY` numérote leur ordre d'extraction au sein d'un même acte
-- (texte associé, puis texte adopté, puis annexes, puis texte de loi promulguée).

-- Position la plus précoce du document dans `actesLegislatifs` du dossier
doc_premiere_position AS (
    SELECT
        a.dossier_uid,
        ref.doc_uid,
        MIN_BY(
            {
                'top_idx': a.top_idx,
                'acte_date': TRY_CAST(LEFT(json_extract_string(a.acte_json, '$.dateActe'), 10) AS DATE),
                'sort_key': a.sort_path || '.' || LPAD(ref.idx::VARCHAR, 3, '0')
            },
            (
                a.top_idx,
                COALESCE(TRY_CAST(LEFT(json_extract_string(a.acte_json, '$.dateActe'), 10) AS DATE), DATE '9999-12-31'),
                a.sort_path || '.' || LPAD(ref.idx::VARCHAR, 3, '0')
            )
        ) AS first_pos
    FROM actes_tous a
    -- Assemble les 4 champs JSON dans l'ordre logique du parcours législatif,
    -- puis déplie chaque entrée avec son rang 1-based (`idx`) avant de filtrer les NULL
    CROSS JOIN UNNEST(list_concat(
        [
            json_extract_string(a.acte_json, '$.texteAssocieRef'), -- 1 : texte associé principal
            json_extract_string(a.acte_json, '$.texteAdopteRef')   -- 2 : texte adopté à l'issue de l'acte
        ],
        -- 3..N : liste éventuelle de textes associés complémentaires (`[]` si absente pour éviter un NULL dans `list_concat`)
        COALESCE(json_extract_string(a.acte_json, '$.textesAssocies[*].texteAssocieRef'), []),
        [
            json_extract_string(a.acte_json, '$.texteLoiRef')      -- dernier : texte de loi promulguée
        ]
    )) WITH ORDINALITY AS ref(doc_uid, idx)
    WHERE ref.doc_uid IS NOT NULL -- écarte les emplacements JSON absents sur cet acte
    GROUP BY a.dossier_uid, ref.doc_uid
),

-- -----------------------------------------------------------------------------
-- 4. ENRICHISSEMENT ET CALCUL DU RÔLE / RANG DANS LE DOSSIER
-- -----------------------------------------------------------------------------

-- L'INNER JOIN sur `source_dossiers` garantit le périmètre et l'intégrité référentielle
-- de `dossier_uid` (exclut les documents orphelins ou rattachés à un dossier hors périmètre).
documents_enrichis AS (
    SELECT
        doc.uid,
        doc.dossier_uid,
        doc.type_document,
        doc.numero,
        doc.date_depot,
        pos.first_pos.top_idx AS first_top_idx,
        pos.first_pos.acte_date AS first_acte_date,
        pos.first_pos.sort_key AS first_sort_key
    FROM source_documents doc
    INNER JOIN source_dossiers d ON d.uid = doc.dossier_uid
    LEFT JOIN doc_premiere_position pos ON pos.dossier_uid = d.uid AND pos.doc_uid = doc.uid
),

-- Normalisation du rôle parlementaire (`nature`) et numérotation continue par dossier
final AS (
    SELECT
        uid,
        dossier_uid,

        -- Rôle parlementaire : les marqueurs structurels dans `uid` (`BTC`, `BTA`)
        -- priment sur le préfixe (`PRJL%` vs `PION%`).
        CASE
            WHEN uid LIKE '%BTC%' THEN 'texte_commission' -- BTC : Texte de commission
            WHEN uid LIKE '%BTA%' THEN 'texte_adopte'     -- BTA : Texte adopté (en séance publique)
            WHEN uid LIKE 'PRJL%' THEN 'projet'           -- PRJL : Projet de loi
            ELSE 'proposition'                            -- PION : Proposition de loi
        END AS nature,
        type_document,
        numero,

        -- Rang consécutif (1..N) : préserve les étapes de premier niveau (`first_top_idx`),
        -- trie chronologiquement au sein de chaque étape (`first_acte_date NULLS LAST`),
        -- puis départage le même jour par `first_sort_key`, `date_depot` et `uid`.
        ROW_NUMBER() OVER (
            PARTITION BY dossier_uid
            ORDER BY
                first_top_idx NULLS LAST,
                first_acte_date NULLS LAST,
                first_sort_key NULLS LAST,
                date_depot NULLS LAST,
                uid
        )::INTEGER AS rang_dans_dossier,
        date_depot
    FROM documents_enrichis
)

SELECT
    uid,
    dossier_uid,
    nature,
    type_document,
    numero,
    rang_dans_dossier,
    date_depot,
    'canutes' AS source
FROM final
ORDER BY dossier_uid, rang_dans_dossier;

-- -----------------------------------------------------------------------------
-- 5. MÉTADONNÉES DUCKDB (`COMMENT ON TABLE` / `COMMENT ON COLUMN`)
-- -----------------------------------------------------------------------------

COMMENT ON TABLE textes IS
    'Périmètre : 17e législature, dossiers initiés à l''Assemblée nationale (legislature = 17 et 1er acte AN%), documents législatifs AN (type.code IN (''PRJL'', ''PION''), substr(uid, 5, 2) = ''AN'', hors TAP). Grain : 1 ligne par document (assemblee.documents.uid) rattaché à un dossier de ce périmètre. Ordonné par (dossier_uid, rang_dans_dossier).';

COMMENT ON COLUMN textes.uid IS
    'Source : assemblee.documents.uid. Signification : identifiant unique du document parlementaire. Transformation : aucune.';

COMMENT ON COLUMN textes.dossier_uid IS
    'Source : assemblee.documents.data ($.dossierRef), filtré par INNER JOIN sur assemblee.dossiers (legislature = 17, 1er acte AN%). Signification : identifiant du dossier législatif parent. Transformation : extraction JSON et filtrage de périmètre.';

COMMENT ON COLUMN textes.nature IS
    'Source : assemblee.documents.uid (filtré à PRJL/PION AN hors TAP). Signification : rôle parlementaire normalisé du document (texte_commission, texte_adopte, projet, proposition). Transformation : CASE priorisant %BTC% -> texte_commission, puis %BTA% -> texte_adopte, puis PRJL% -> projet, sinon proposition.';

COMMENT ON COLUMN textes.type_document IS
    'Source : assemblee.documents.data ($.classification.type.libelle). Signification : libellé brut du type de document. Transformation : extraction JSON sans normalisation.';

COMMENT ON COLUMN textes.numero IS
    'Source : assemblee.documents.data ($.notice.numNotice). Signification : numéro de notice du document parlementaire. Transformation : extraction JSON.';

COMMENT ON COLUMN textes.rang_dans_dossier IS
    'Source : assemblee.dossiers.data (arbre $.actesLegislatifs : top_idx de niveau 1, dateActe, texteAssocieRef, texteAdopteRef, textesAssocies[*].texteAssocieRef, texteLoiRef), date_depot et uid. Signification : rang chronologique et procédural continu (1..N) du document dans son dossier. Transformation : aplatissement récursif de actesLegislatifs pour calculer top_idx et sort_path, sélection de la 1re apparition via MIN_BY((first_top_idx, first_acte_date, first_sort_key)) avec ref.idx complété à 3 chiffres (LPAD(ref.idx::VARCHAR, 3, ''0'')), puis ROW_NUMBER() OVER (PARTITION BY dossier_uid ORDER BY first_top_idx NULLS LAST, first_acte_date NULLS LAST, first_sort_key NULLS LAST, date_depot NULLS LAST, uid)::INTEGER.';

COMMENT ON COLUMN textes.date_depot IS
    'Source : assemblee.documents.data ($.cycleDeVie.chrono.dateDepot, avec repli sur dateCreation puis datePublication). Signification : date de dépôt, de création ou de publication du document (BTA en séance n''ayant pas de dateDepot). Transformation : COALESCE des trois champs, LEFT(..., 10) pour éviter tout décalage de fuseau horaire, puis TRY_CAST(... AS DATE).';

COMMENT ON COLUMN textes.source IS
    'Source : constante pipeline. Signification : identifiant de la source de données d''origine. Transformation : littéral ''canutes''.';
