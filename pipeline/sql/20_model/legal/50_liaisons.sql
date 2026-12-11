-- =====================================================================
-- BLOC LIAISONS (provisoire)
-- Tables qui relient des objets des blocs précédents : liens entre organes,
-- filiations d'articles (inférées par l'adaptateur, à valider),
-- cosignatures, et liaisons du bloc Séances
-- (amendement_discussions, scrutin_*, intervention_*), à valider avec lui.
-- Contrôles qui portent sur ces tables.
-- Dépend de : tous les blocs précédents.
-- =====================================================================

-- Lien daté entre deux organes (organe_liens).
-- ex. membre_de = groupe LFI-NUPES membre de l'alliance NUPES ;
--     succede_a = groupe SOC de la XVIIe vers SOC de la XVIe ;
--     affilie_a = groupe politique vers son parti, ou vers un groupe du PE.
CREATE TYPE type_lien_organe AS ENUM ('membre_de', 'succede_a', 'affilie_a');

-- Rôle : liens datés entre organes : appartenance d'un groupe à une alliance,
-- succession d'un groupe d'une législature à l'autre, affiliation d'un
-- groupe à un parti ou à un groupe du Parlement européen. Les personnes ne
-- sont pas membres des alliances : leur appartenance se déduit de leur
-- mandat de groupe.
CREATE TABLE ORGANE_LIENS (
  ORGANE_ID       INTEGER NOT NULL REFERENCES ORGANES (ID)  -- ex. le groupe LFI-NUPES
  , ORGANE_CIBLE_ID INTEGER NOT NULL REFERENCES ORGANES (ID)  -- ex. l'alliance NUPES
  , ORGANE_LIEN_TYPE            type_lien_organe NOT NULL        -- valeurs : membre_de | succede_a | affilie_a
  , DATE_DEBUT      DATE NOT NULL
  , DATE_FIN        DATE                             -- NULL = lien en cours
  , CREATED_AT      TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , UPDATED_AT      TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , IMPORT_ID       INTEGER REFERENCES IMPORTS (ID)  -- NULL = saisie manuelle
  , CHECK (ORGANE_CIBLE_ID != ORGANE_ID)
  , CHECK (DATE_FIN >= DATE_DEBUT)
  , CHECK (UPDATED_AT >= CREATED_AT)
  , PRIMARY KEY (ORGANE_ID, ORGANE_CIBLE_ID, ORGANE_LIEN_TYPE, DATE_DEBUT)
  -- Cible d'un lien membre_de de type ALLIANCE ou PARPOL : macro liens_cible_incoherente().
);
COMMENT ON TABLE ORGANE_LIENS IS 'Liens datés entre organes : alliance, succession, affiliation.';

-- Rôle : filiation d'un article d'un texte à l'autre de la navette
-- (B3058 -> BTC3058 -> BTA0749 -> texte transmis au Sénat). La source peut
-- être un emplacement : l'article 2 bis (nouveau) du texte de commission
-- vient de l'emplacement « après l'article 2 » du texte déposé. Plusieurs
-- sources (fusion) ou plusieurs descendants (scission) sont possibles.
-- Table séparée plutôt qu'une colonne de articles : remplie après tous les
-- articles, sans ordre d'insertion à respecter ni UPDATE (refusé par DuckDB
-- sur une ligne référencée).
CREATE TABLE ARTICLE_FILIATIONS (
  ARTICLE_ID        INTEGER NOT NULL REFERENCES ARTICLES (ID)  -- l'article du texte suivant
  , ARTICLE_SOURCE_ID INTEGER NOT NULL REFERENCES ARTICLES (ID)  -- article ou emplacement du texte précédent
  , CREATED_AT        TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , UPDATED_AT        TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , IMPORT_ID         INTEGER REFERENCES IMPORTS (ID)
  , CHECK (ARTICLE_SOURCE_ID != ARTICLE_ID)
  , CHECK (UPDATED_AT >= CREATED_AT)
  , PRIMARY KEY (ARTICLE_ID, ARTICLE_SOURCE_ID)
  -- Source dans le même dossier, dans un texte antérieur : macro filiations_hors_navette().
);
COMMENT ON TABLE ARTICLE_FILIATIONS IS 'Filiation d''un article d''un texte à l''autre de la navette.';

-- Rôle : cosignataires d'un amendement (l'auteur est dans amendements.auteur_id).
CREATE TABLE AMENDEMENT_COSIGNATAIRES (
  AMENDEMENT_ID INTEGER NOT NULL
  , PERSONNE_ID   INTEGER NOT NULL REFERENCES PERSONNES (ID)
  , DOSSIER_ID    INTEGER NOT NULL                   -- contexte : copie de amendements.dossier_id
  , RANG          SMALLINT CHECK (RANG >= 1)         -- ordre de signature dans la source, ex. 1, 2, 3
  , CREATED_AT    TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , UPDATED_AT    TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , IMPORT_ID     INTEGER REFERENCES IMPORTS (ID)
  , CHECK (UPDATED_AT >= CREATED_AT)
  , PRIMARY KEY (AMENDEMENT_ID, PERSONNE_ID)
  -- Impact : dossier_id suit l'amendement.
  , FOREIGN KEY (AMENDEMENT_ID, DOSSIER_ID) REFERENCES AMENDEMENTS (ID, DOSSIER_ID)
);
COMMENT ON TABLE AMENDEMENT_COSIGNATAIRES IS 'Cosignataires d''un amendement (hors auteur).';

-- Rôle : la discussion d'un amendement en réunion (séance ou commission) :
-- où et dans quel ordre. Une ligne par amendement discuté.
CREATE TABLE AMENDEMENT_DISCUSSIONS (
  AMENDEMENT_ID INTEGER PRIMARY KEY REFERENCES AMENDEMENTS (ID)
  , REUNION_ID    INTEGER REFERENCES REUNIONS (ID)   -- réunion où l'amendement est discuté
  , CLE_TRI       VARCHAR CHECK (non_vide(CLE_TRI))  -- ordre de discussion fourni par l'AN (triAmendement), ex. 'bgaaaa…aag'
  , CREATED_AT    TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , UPDATED_AT    TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , IMPORT_ID     INTEGER REFERENCES IMPORTS (ID)
  -- Impact : une ligne de discussion porte au moins une information.
  , CHECK (REUNION_ID IS NOT NULL OR CLE_TRI IS NOT NULL)
  , CHECK (UPDATED_AT >= CREATED_AT)
);
COMMENT ON TABLE AMENDEMENT_DISCUSSIONS IS 'Discussion d''un amendement : réunion et ordre de passage.';

-- Rôle : amendements soumis à un scrutin. Un scrutin peut porter sur
-- plusieurs amendements identiques.
CREATE TABLE SCRUTIN_AMENDEMENTS (
  SCRUTIN_ID    INTEGER NOT NULL REFERENCES SCRUTINS (ID)
  , AMENDEMENT_ID INTEGER NOT NULL REFERENCES AMENDEMENTS (ID)
  , CREATED_AT    TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , UPDATED_AT    TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , IMPORT_ID     INTEGER REFERENCES IMPORTS (ID)
  , CHECK (UPDATED_AT >= CREATED_AT)
  , PRIMARY KEY (SCRUTIN_ID, AMENDEMENT_ID)
);
COMMENT ON TABLE SCRUTIN_AMENDEMENTS IS 'Amendements soumis à un scrutin.';

-- Rôle : position majoritaire et décompte de chaque groupe, tels que publiés par l'AN.
CREATE TABLE SCRUTIN_GROUPES (
  SCRUTIN_ID           INTEGER NOT NULL REFERENCES SCRUTINS (ID)
  , GROUPE_ID            INTEGER NOT NULL REFERENCES GROUPES_POLITIQUES (ORGANE_ID)
  , POSITION_MAJORITAIRE position_vote NOT NULL      -- valeurs : pour | contre | abstention | non_votant | absent
  , NB_POUR              SMALLINT NOT NULL CHECK (NB_POUR >= 0)
  , NB_CONTRE            SMALLINT NOT NULL CHECK (NB_CONTRE >= 0)
  , NB_ABSTENTION        SMALLINT NOT NULL CHECK (NB_ABSTENTION >= 0)
  , NB_NON_VOTANTS       SMALLINT NOT NULL CHECK (NB_NON_VOTANTS >= 0)
  , CREATED_AT           TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , UPDATED_AT           TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , IMPORT_ID            INTEGER REFERENCES IMPORTS (ID)
  , CHECK (UPDATED_AT >= CREATED_AT)
  , PRIMARY KEY (SCRUTIN_ID, GROUPE_ID)
  -- Décomptes des groupes <= décompte du scrutin : macro scrutin_groupes_excedentaires().
);
COMMENT ON TABLE SCRUTIN_GROUPES IS 'Position majoritaire et décompte de chaque groupe dans un scrutin.';

-- Rôle : amendements cités dans une prise de parole (remplace le tableau
-- text[] amendements_vises de clair).
CREATE TABLE INTERVENTION_AMENDEMENTS (
  INTERVENTION_ID INTEGER NOT NULL REFERENCES INTERVENTIONS (ID)
  , AMENDEMENT_ID   INTEGER NOT NULL REFERENCES AMENDEMENTS (ID)
  , CREATED_AT      TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , UPDATED_AT      TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , IMPORT_ID       INTEGER REFERENCES IMPORTS (ID)
  , CHECK (UPDATED_AT >= CREATED_AT)
  , PRIMARY KEY (INTERVENTION_ID, AMENDEMENT_ID)
);
COMMENT ON TABLE INTERVENTION_AMENDEMENTS IS 'Amendements cités dans une prise de parole.';

-- Rôle : scrutins liés à une prise de parole (ex. explication de vote).
CREATE TABLE INTERVENTION_SCRUTINS (
  INTERVENTION_ID INTEGER NOT NULL REFERENCES INTERVENTIONS (ID)
  , SCRUTIN_ID      INTEGER NOT NULL REFERENCES SCRUTINS (ID)
  , CREATED_AT      TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , UPDATED_AT      TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , IMPORT_ID       INTEGER REFERENCES IMPORTS (ID)
  , CHECK (UPDATED_AT >= CREATED_AT)
  , PRIMARY KEY (INTERVENTION_ID, SCRUTIN_ID)
);
COMMENT ON TABLE INTERVENTION_SCRUTINS IS 'Scrutins liés à une prise de parole.';

-- Lien d'organes incohérent : membre_de vise une alliance ou un parti ;
-- affilie_a part d'un groupe ; succede_a relie deux organes de même type.
CREATE MACRO liens_cible_incoherente() AS TABLE
  SELECT
LIEN.ORGANE_ID
, LIEN.ORGANE_CIBLE_ID
, LIEN.ORGANE_LIEN_TYPE
, ORGANE.ORGANE_TYPE
, CIBLE.ORGANE_TYPE AS CIBLE_TYPE
  FROM ORGANE_LIENS AS LIEN
  INNER JOIN ORGANES AS ORGANE
ON LIEN.ORGANE_ID = ORGANE.ID
  INNER JOIN ORGANES AS CIBLE
ON LIEN.ORGANE_CIBLE_ID = CIBLE.ID
  WHERE CASE LIEN.ORGANE_LIEN_TYPE
          WHEN 'membre_de' THEN CIBLE.ORGANE_TYPE NOT IN ('ALLIANCE', 'PARPOL')
          WHEN 'affilie_a' THEN ORGANE.ORGANE_TYPE NOT IN ('GP', 'GROUPESENAT')
          WHEN 'succede_a' THEN ORGANE.ORGANE_TYPE != CIBLE.ORGANE_TYPE
          ELSE TRUE END;

-- Filiation d'article hors navette : la source est dans le même dossier,
-- dans un texte de rang antérieur.
CREATE MACRO filiations_hors_navette() AS TABLE
  SELECT
FILIATION.ARTICLE_ID
, FILIATION.ARTICLE_SOURCE_ID
  FROM ARTICLE_FILIATIONS AS FILIATION
  INNER JOIN ARTICLES AS ARTICLE
ON FILIATION.ARTICLE_ID = ARTICLE.ID         INNER JOIN TEXTES AS TEXTE
ON ARTICLE.TEXTE_ID = TEXTE.ID
  INNER JOIN ARTICLES AS ART_SRC
ON FILIATION.ARTICLE_SOURCE_ID = ART_SRC.ID  INNER JOIN TEXTES AS TXT_SRC
ON ART_SRC.TEXTE_ID = TXT_SRC.ID
  WHERE TXT_SRC.DOSSIER_ID != TEXTE.DOSSIER_ID OR TXT_SRC.ORDRE_DOSSIER >= TEXTE.ORDRE_DOSSIER;

-- Décomptes de groupes : leur somme ne dépasse pas le décompte du scrutin.
CREATE MACRO scrutin_groupes_excedentaires() AS TABLE
  SELECT
SCRUT.ID
, SCRUT.CODE_SCRUTIN
  FROM SCRUTINS AS SCRUT INNER JOIN SCRUTIN_GROUPES AS SCR_GRP
ON SCRUT.ID = SCR_GRP.SCRUTIN_ID
  GROUP BY SCRUT.ID, SCRUT.CODE_SCRUTIN, SCRUT.NB_POUR, SCRUT.NB_CONTRE, SCRUT.NB_ABSTENTION
  HAVING sum(SCR_GRP.NB_POUR) > SCRUT.NB_POUR OR sum(SCR_GRP.NB_CONTRE) > SCRUT.NB_CONTRE
      OR sum(SCR_GRP.NB_ABSTENTION) > SCRUT.NB_ABSTENTION;

-- Amendement soumis à un scrutin : même texte que le scrutin, quand il est connu.
CREATE MACRO scrutin_amendements_autre_texte() AS TABLE
  SELECT
LIEN.SCRUTIN_ID
, LIEN.AMENDEMENT_ID
  FROM SCRUTIN_AMENDEMENTS AS LIEN
  INNER JOIN SCRUTINS AS SCRUT
ON LIEN.SCRUTIN_ID = SCRUT.ID
  INNER JOIN AMENDEMENTS AS AMENDEMENT
ON LIEN.AMENDEMENT_ID = AMENDEMENT.ID
  WHERE SCRUT.TEXTE_ID IS NOT NULL AND SCRUT.TEXTE_ID != AMENDEMENT.TEXTE_ID;

-- Alerte (non bloquante) : dénouement d'un amendement contraire au scrutin
-- qui le porte (97,5 % de concordance dans clair : amendements identiques).
CREATE MACRO denouements_contraires_au_scrutin() AS TABLE
  SELECT
LIEN.AMENDEMENT_ID
, LIEN.SCRUTIN_ID
, AMENDEMENT.DENOUEMENT
, SCRUT.DENOUEMENT AS DENOUEMENT_SCRUTIN
  FROM SCRUTIN_AMENDEMENTS AS LIEN
  INNER JOIN AMENDEMENTS AS AMENDEMENT
ON LIEN.AMENDEMENT_ID = AMENDEMENT.ID
  INNER JOIN SCRUTINS AS SCRUT
ON LIEN.SCRUTIN_ID = SCRUT.ID
  WHERE AMENDEMENT.DENOUEMENT IN ('adopte', 'rejete') AND CAST(AMENDEMENT.DENOUEMENT AS VARCHAR) != CAST(SCRUT.DENOUEMENT AS VARCHAR);

-- Alerte (non bloquante) : l'auteur figure aussi parmi les cosignataires.
CREATE MACRO auteurs_cosignataires() AS TABLE
  SELECT
COSIGN.AMENDEMENT_ID
, COSIGN.PERSONNE_ID
  FROM AMENDEMENT_COSIGNATAIRES AS COSIGN INNER JOIN AMENDEMENTS AS AMENDEMENT
ON COSIGN.AMENDEMENT_ID = AMENDEMENT.ID
  WHERE AMENDEMENT.AUTEUR_ID = COSIGN.PERSONNE_ID;
