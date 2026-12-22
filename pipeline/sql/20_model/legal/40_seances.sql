-- #####################################################################
-- #####################################################################
-- BLOC SÉANCES — PARTIE À VALIDER
-- Tables pas encore discutées : réunions, scrutins, votes, interventions.
-- Leur structure peut changer ; elles sont regroupées ici pour être
-- validées ensemble. Leurs tables de liaison (amendement_discussions,
-- scrutin_amendements, scrutin_groupes, intervention_amendements,
-- intervention_scrutins) sont dans le bloc Liaisons, à valider aussi.
-- Dépend de : LakeMaintenance, Personnes, Organes, Legislatif.
-- #####################################################################
-- #####################################################################

-- Nature d'une réunion.
CREATE TYPE type_reunion AS ENUM ('seance', 'commission', 'initiative_parlementaire');

-- Avancement d'une réunion.
CREATE TYPE statut_reunion AS ENUM ('confirme', 'annule');

-- Nature d'une prise de parole.
-- ex. interruption = « Très bien ! », reponse_gouvernement = réponse d'un ministre en séance de questions.
CREATE TYPE type_intervention AS ENUM ('intervention', 'interruption', 'question', 'reponse_gouvernement', 'explication_vote');

-- Mode de scrutin public.
CREATE TYPE type_vote AS ENUM ('ordinaire', 'solennel', 'motion_censure');

-- Objet soumis au vote.
-- ex. ensemble = vote sur l'ensemble du texte ; credits = vote d'une mission budgétaire.
CREATE TYPE objet_vote AS ENUM ('amendement', 'article', 'ensemble', 'motion', 'credits', 'declaration', 'autre');

-- Dénouement d'un scrutin public.
CREATE TYPE denouement_scrutin AS ENUM ('adopte', 'rejete');

-- Position d'un votant, ou position majoritaire d'un groupe.
CREATE TYPE position_vote AS ENUM ('pour', 'contre', 'abstention', 'non_votant', 'absent');

CREATE SEQUENCE REUNIONS_ID_SEQ START 1;

-- Rôle : réunions, séances publiques comme réunions de commission.
CREATE TABLE REUNIONS (
  ID          INTEGER PRIMARY KEY DEFAULT nextval('reunions_id_seq')
  , CODE_REUNION         VARCHAR NOT NULL UNIQUE CHECK (non_vide(CODE_REUNION))  -- ex. 'RUANR5L17S2025IDS29396', 'CRSANR5L15S2018O1N123', 'SENAT-d20250429'
  , ORGANE_ID   INTEGER NOT NULL REFERENCES ORGANES (ID)  -- l'assemblée pour une séance, la commission sinon
  , REUNION_TYPE        type_reunion NOT NULL                -- valeurs : seance | commission | initiative_parlementaire
  , STATUT      statut_reunion NOT NULL              -- valeurs : confirme | annule
  , DEBUT       TIMESTAMPTZ NOT NULL
  , FIN         TIMESTAMPTZ
  , LIEU        VARCHAR CHECK (non_vide(LIEU))       -- ex. 'Sénat', 'Salle 4223 – Commission des affaires étrangères, ...'
  , CREATED_AT  TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , UPDATED_AT  TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , IMPORT_ID   INTEGER REFERENCES IMPORTS (ID)
  , SOURCE_HASH VARCHAR CHECK (est_md5(SOURCE_HASH))
  , CHECK (FIN >= DEBUT)
  , CHECK (UPDATED_AT >= CREATED_AT)
  -- Organe d'une séance = l'assemblée ou le Sénat : macro seances_hors_hemicycle().
);
COMMENT ON TABLE REUNIONS IS 'Réunion : séance publique ou réunion de commission.';

CREATE SEQUENCE SCRUTINS_ID_SEQ START 1;

-- Rôle : un scrutin public, avec son décompte officiel.
CREATE TABLE SCRUTINS (
  ID                     INTEGER PRIMARY KEY DEFAULT nextval('scrutins_id_seq')
  , CODE_SCRUTIN                    VARCHAR NOT NULL UNIQUE   -- ex. 'VTANR5L17V8745', 'SENAT-SCR-2025-123'
  , PERIODE_LEGISLATIVE_ID SMALLINT NOT NULL         -- conservée : le numéro recommence à chaque période
  , CHAMBRE                chambre NOT NULL          -- valeurs : assemblee | senat
  , NUMERO                 INTEGER NOT NULL CHECK (NUMERO > 0)  -- par législature (AN) ou par session (Sénat), ex. 8745
  , DATE_SCRUTIN           DATE NOT NULL
  , REUNION_ID             INTEGER REFERENCES REUNIONS (ID)
  , DOSSIER_ID             INTEGER REFERENCES DOSSIERS (ID)
  , TEXTE_ID               INTEGER
  , ARTICLE_ID             INTEGER
  , TYPE_VOTE              type_vote NOT NULL        -- valeurs : ordinaire | solennel | motion_censure
  , OBJET_VOTE             objet_vote NOT NULL       -- valeurs : amendement | article | ensemble | motion | credits | declaration | autre
  , TITRE                  VARCHAR NOT NULL CHECK (non_vide(TITRE))  -- ex. 'l''amendement n° 83 de M. Dupont à l''article 2'
  , DEMANDEUR              VARCHAR CHECK (non_vide(DEMANDEUR))       -- ex. 'Présidente du groupe "Rassemblement National"'
  , DENOUEMENT             denouement_scrutin NOT NULL  -- valeurs : adopte | rejete
  , NB_VOTANTS             SMALLINT NOT NULL CHECK (NB_VOTANTS >= 0)  -- ex. 545
  , NB_POUR                SMALLINT NOT NULL CHECK (NB_POUR >= 0)
  , NB_CONTRE              SMALLINT NOT NULL CHECK (NB_CONTRE >= 0)
  , NB_ABSTENTION          SMALLINT NOT NULL CHECK (NB_ABSTENTION >= 0)
  , CREATED_AT             TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , UPDATED_AT             TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , IMPORT_ID              INTEGER REFERENCES IMPORTS (ID)
  , SOURCE_HASH            VARCHAR CHECK (est_md5(SOURCE_HASH))
  -- Impact : uid au format de sa chambre ; pour l'AN, le numéro est celui de l'uid.
  , CHECK (CASE CHAMBRE
           WHEN 'senat' THEN regexp_full_match(CODE_SCRUTIN, 'SENAT-SCR-[0-9]{4}-[0-9]+')
           WHEN 'assemblee' THEN regexp_full_match(CODE_SCRUTIN, 'VT(ANR|CGR)5L[0-9]+V[0-9]+')  -- CGR = Congrès
                AND NUMERO = CAST(regexp_extract(CODE_SCRUTIN, '[0-9]+$') AS INTEGER)
           ELSE FALSE END)                                -- chambre sans règle (PE) : refusée
  -- Impact : votants = pour + contre + abstentions (100 % des scrutins de clair).
  , CHECK (NB_POUR + NB_CONTRE + NB_ABSTENTION = NB_VOTANTS)
  -- Impact : une motion de censure est un vote sur une motion.
  , CHECK (TYPE_VOTE != 'motion_censure' OR OBJET_VOTE = 'motion')
  , CHECK (UPDATED_AT >= CREATED_AT)
  , FOREIGN KEY (PERIODE_LEGISLATIVE_ID, CHAMBRE) REFERENCES PERIODES_LEGISLATIVES (ID, CHAMBRE)
  -- Impact : si texte et dossier sont renseignés, le texte appartient au dossier.
  , FOREIGN KEY (TEXTE_ID, DOSSIER_ID) REFERENCES TEXTES (ID, DOSSIER_ID)
  , FOREIGN KEY (ARTICLE_ID, TEXTE_ID) REFERENCES ARTICLES (ID, TEXTE_ID)
  , UNIQUE (PERIODE_LEGISLATIVE_ID, NUMERO)
  -- Date du scrutin dans sa période : macro scrutins_hors_periode().
);
COMMENT ON TABLE SCRUTINS IS 'Scrutin public et son décompte officiel.';

-- Rôle : vote nominatif d'une personne dans un scrutin.
CREATE TABLE VOTES (
  SCRUTIN_ID     INTEGER NOT NULL REFERENCES SCRUTINS (ID)
  , PERSONNE_ID    INTEGER NOT NULL REFERENCES PERSONNES (ID)
  , GROUPE_ID      INTEGER REFERENCES GROUPES_POLITIQUES (ORGANE_ID)  -- groupe du votant au moment du vote (calcul de loyauté)
  , POSITION_VOTE       position_vote NOT NULL            -- valeurs : pour | contre | abstention | non_votant | absent
  , PAR_DELEGATION BOOLEAN NOT NULL DEFAULT FALSE    -- vote exprimé par délégation
  , CREATED_AT     TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , UPDATED_AT     TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , IMPORT_ID      INTEGER REFERENCES IMPORTS (ID)
  -- Impact : une délégation porte un vote exprimé (pour, contre, abstention).
  , CHECK (NOT PAR_DELEGATION OR POSITION_VOTE IN ('pour', 'contre', 'abstention'))
  , CHECK (UPDATED_AT >= CREATED_AT)
  , PRIMARY KEY (SCRUTIN_ID, PERSONNE_ID)
);
COMMENT ON TABLE VOTES IS 'Vote nominatif d''une personne dans un scrutin.';

CREATE SEQUENCE INTERVENTIONS_ID_SEQ START 1;

-- Rôle : une prise de parole dans une réunion, avec son texte.
CREATE TABLE INTERVENTIONS (
  ID              INTEGER PRIMARY KEY DEFAULT nextval('interventions_id_seq')
  , CODE_INTERVENTION             VARCHAR NOT NULL UNIQUE CHECK (non_vide(CODE_INTERVENTION))
  , REUNION_ID      INTEGER NOT NULL REFERENCES REUNIONS (ID)
  , ORDRE           INTEGER NOT NULL CHECK (ORDRE >= 1)  -- rang dans la réunion, ex. 152
  , PERSONNE_ID     INTEGER REFERENCES PERSONNES (ID)    -- NULL si l'orateur n'est pas identifié
  , DOSSIER_ID      INTEGER REFERENCES DOSSIERS (ID)
  , TEXTE_ID        INTEGER REFERENCES TEXTES (ID)
  , ARTICLE_ID      INTEGER
  , INTERVENTION_TYPE            type_intervention NOT NULL       -- valeurs : intervention | interruption | question | reponse_gouvernement | explication_vote
  , EST_PRESIDENCE  BOOLEAN NOT NULL DEFAULT FALSE   -- parole du président de séance
  , ORATEUR_LIBELLE VARCHAR NOT NULL CHECK (non_vide(ORATEUR_LIBELLE))  -- nom tel qu'imprimé, ex. 'Mme Marie Dupont'
  , QUALITE         VARCHAR CHECK (non_vide(QUALITE))  -- ex. 'rapporteure', 'ministre de l''économie'
  , CONTENU         VARCHAR NOT NULL CHECK (non_vide(CONTENU))  -- ex. 'Monsieur le président, mes chers collègues...'
  , CREATED_AT      TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , UPDATED_AT      TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , IMPORT_ID       INTEGER REFERENCES IMPORTS (ID)
  , SOURCE_HASH     VARCHAR CHECK (est_md5(SOURCE_HASH))
  , CHECK (UPDATED_AT >= CREATED_AT)
  -- Impact : l'article cité appartient au texte cité.
  , FOREIGN KEY (ARTICLE_ID, TEXTE_ID) REFERENCES ARTICLES (ID, TEXTE_ID)
  , UNIQUE (REUNION_ID, ORDRE)
);
COMMENT ON TABLE INTERVENTIONS IS 'Prise de parole dans une réunion, avec son texte.';

-- Scrutin : sa date tombe dans sa période ; pour l'AN, la législature de l'uid aussi.
CREATE MACRO scrutins_hors_periode() AS TABLE
  SELECT
SCRUT.ID
, SCRUT.CODE_SCRUTIN
, SCRUT.DATE_SCRUTIN
, PERIODE.NUMERO AS PERIODE_NUMERO
  FROM SCRUTINS AS SCRUT INNER JOIN PERIODES_LEGISLATIVES AS PERIODE
ON SCRUT.PERIODE_LEGISLATIVE_ID = PERIODE.ID
  WHERE NOT en_cours_le(PERIODE.DATE_DEBUT, PERIODE.DATE_FIN, SCRUT.DATE_SCRUTIN)
     OR (SCRUT.CHAMBRE = 'assemblee' AND CAST(regexp_extract(SCRUT.CODE_SCRUTIN, 'L([0-9]+)V', 1) AS INTEGER) != PERIODE.NUMERO);

-- Séance publique : tenue par l'assemblée ou le Sénat (organe de type ASSEMBLEE ou SENAT).
CREATE MACRO seances_hors_hemicycle() AS TABLE
  SELECT
REUN.ID
, REUN.CODE_REUNION
, ORGANE.ORGANE_TYPE
  FROM REUNIONS AS REUN INNER JOIN ORGANES AS ORGANE
ON REUN.ORGANE_ID = ORGANE.ID
  WHERE REUN.REUNION_TYPE = 'seance' AND ORGANE.ORGANE_TYPE NOT IN ('ASSEMBLEE', 'SENAT');

-- Alerte (non bloquante) : vote dont le groupe n'est pas celui du mandat GP
-- de la personne à la date du scrutin.
CREATE MACRO votes_groupe_incoherent() AS TABLE
  SELECT
VOTE.SCRUTIN_ID
, VOTE.PERSONNE_ID
, VOTE.GROUPE_ID
  FROM VOTES AS VOTE INNER JOIN SCRUTINS AS SCRUT
ON VOTE.SCRUTIN_ID = SCRUT.ID
  WHERE VOTE.GROUPE_ID IS NOT NULL
    AND NOT EXISTS (SELECT 1 AS TROUVE FROM MANDATS AS MANDAT
                    WHERE MANDAT.PERSONNE_ID = VOTE.PERSONNE_ID AND MANDAT.ORGANE_ID = VOTE.GROUPE_ID
                      AND en_cours_le(MANDAT.DATE_DEBUT, MANDAT.DATE_FIN, SCRUT.DATE_SCRUTIN));
