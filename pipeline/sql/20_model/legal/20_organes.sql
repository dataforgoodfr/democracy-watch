-- =====================================================================
-- BLOC ORGANES
-- Périodes législatives, organes, groupes politiques, circonscriptions et
-- mandats, avec leurs vocabulaires, macros de libellé et contrôles.
-- Dépend de : LakeMaintenance, Personnes (mandats.personne_id).
-- =====================================================================

-- Assemblée élue : les deux chambres du Parlement, et le Parlement européen
-- (prévu ; aucun chargement ne l'alimente encore).
CREATE TYPE chambre AS ENUM ('assemblee', 'senat', 'parlement_europeen');

-- Unité de numérotation d'une chambre : législature (AN), session (Sénat),
-- législature européenne (PE, ex. 10 pour 2024-2029).
CREATE TYPE type_periode AS ENUM ('legislature', 'session_senat', 'legislature_europeenne');

-- Type d'organe : codeType des données AN (« AMO »), pour les deux chambres
-- (l'AN code aussi les organes du Sénat : SENAT, COMSENAT, GROUPESENAT...).
-- Seul ALLIANCE n'est pas un code AN : coalition de groupes ou de partis
-- (ex. NUPES, NFP), reliée à ses membres par organe_liens. Famille et
-- libellé de chaque type : macros famille_du_type() et libelle_type_organe().
-- Les circonscriptions (codeType CIRCONSCRIPTION) ont leur propre table.
CREATE TYPE type_organe AS ENUM (
  -- instances
  'ASSEMBLEE', 'SENAT', 'BUREAU', 'CONFPT'
  -- groupes
  , 'GP', 'GROUPESENAT', 'PARPOL', 'ALLIANCE', 'GA', 'GE', 'GEVI'
  -- commissions
  , 'COMPER', 'COMSENAT', 'CMP', 'CNPE', 'CNPS', 'COMSPSENAT', 'COMNL'
  -- missions
  , 'MISINFO', 'MISINFOCOM', 'MISINFOPRE'
  -- délégations et offices
  , 'DELEG', 'DELEGBUREAU', 'DELEGSENAT', 'OFFPAR'
  -- exécutif
  , 'GOUVERNEMENT', 'MINISTERE', 'PRESREP'
  -- juridictions et organismes extérieurs
  , 'CONSTITU', 'HCJ', 'CJR', 'API', 'ORGEXTPARL');

-- Famille d'un type d'organe, pour les regroupements et filtres.
CREATE TYPE famille_organe AS ENUM (
  'instance', 'groupe', 'commission', 'mission', 'delegation', 'gouvernement', 'juridiction', 'externe');

-- Qualité d'une personne dans un organe (mandats). Codes neutres ; le
-- libellé accordé (Présidente, Président, Président·e) vient de la macro
-- libelle_qualite(). Rang (« Premier vice-président ») dans mandats.rang,
-- libellé source plus précis (« Rapporteur spécial au nom de la commission
-- des finances : Sécurité ») dans mandats.qualite_precision.
CREATE TYPE qualite_mandat AS ENUM (
  'membre', 'membre_titulaire', 'membre_suppleant', 'membre_de_droit', 'membre_bureau'
  , 'president', 'president_de_droit', 'president_delegue', 'president_executif', 'co_president'
  , 'vice_president', 'vice_president_delegue', 'vice_president_honneur'
  , 'secretaire', 'secretaire_adjoint', 'secretaire_general', 'secretaire_general_adjoint'
  , 'questeur', 'tresorier', 'tresorier_adjoint'
  , 'rapporteur', 'co_rapporteur', 'rapporteur_adjoint', 'rapporteur_general', 'rapporteur_special'
  , 'rapporteur_pour_avis', 'rapporteur_thematique'
  , 'porte_parole', 'delegue', 'representant', 'representant_suppleant', 'chef'
  , 'president_republique', 'premier_ministre', 'ministre', 'ministre_delegue', 'secretaire_etat', 'en_mission'
  , 'collaborateur', 'autre');

-- Famille de chaque type d'organe. Un type absent de la liste donne NULL :
-- tout nouveau type doit être ajouté ici (contrôle types_sans_famille()).
CREATE MACRO famille_du_type(t) AS CAST(CASE
  WHEN T IN ('ASSEMBLEE', 'SENAT', 'BUREAU', 'CONFPT') THEN 'instance'
  WHEN T IN ('GP', 'GROUPESENAT', 'PARPOL', 'ALLIANCE', 'GA', 'GE', 'GEVI') THEN 'groupe'
  WHEN T IN ('COMPER', 'COMSENAT', 'CMP', 'CNPE', 'CNPS', 'COMSPSENAT', 'COMNL') THEN 'commission'
  WHEN T IN ('MISINFO', 'MISINFOCOM', 'MISINFOPRE') THEN 'mission'
  WHEN T IN ('DELEG', 'DELEGBUREAU', 'DELEGSENAT', 'OFFPAR') THEN 'delegation'
  WHEN T IN ('GOUVERNEMENT', 'MINISTERE', 'PRESREP') THEN 'gouvernement'
  WHEN T IN ('CONSTITU', 'HCJ', 'CJR') THEN 'juridiction'
  WHEN T IN ('API', 'ORGEXTPARL') THEN 'externe'
END AS famille_organe);

-- Chambre imposée par le type d'organe ; NULL = type commun ou hors chambre
-- (ex. CMP, GA : la chambre vient de l'organe ; GP : AN, ou PE plus tard).
CREATE MACRO chambre_du_type(t) AS CAST(CASE
  WHEN T = 'ASSEMBLEE' THEN 'assemblee'
  WHEN T IN ('SENAT', 'COMSENAT', 'COMSPSENAT', 'DELEGSENAT', 'GROUPESENAT') THEN 'senat'
END AS chambre);

-- Libellé de chaque type d'organe.
CREATE MACRO libelle_type_organe(t) AS CASE T
  WHEN 'ASSEMBLEE' THEN 'Assemblée nationale'           WHEN 'SENAT' THEN 'Sénat'
  WHEN 'BUREAU' THEN 'Bureau'                           WHEN 'CONFPT' THEN 'Conférence des présidents'
  WHEN 'GP' THEN 'Groupe politique'                     WHEN 'GROUPESENAT' THEN 'Groupe politique du Sénat'
  WHEN 'PARPOL' THEN 'Parti politique'                  WHEN 'ALLIANCE' THEN 'Alliance politique'
  WHEN 'GA' THEN 'Groupe d''amitié'                     WHEN 'GE' THEN 'Groupe d''études'
  WHEN 'GEVI' THEN 'Groupe d''études à vocation internationale'
  WHEN 'COMPER' THEN 'Commission permanente'            WHEN 'COMSENAT' THEN 'Commission du Sénat'
  WHEN 'CMP' THEN 'Commission mixte paritaire'          WHEN 'CNPE' THEN 'Commission d''enquête'
  WHEN 'CNPS' THEN 'Commission spéciale'                WHEN 'COMSPSENAT' THEN 'Commission spéciale du Sénat'
  WHEN 'COMNL' THEN 'Autre commission'                  WHEN 'MISINFO' THEN 'Mission d''information'
  WHEN 'MISINFOCOM' THEN 'Mission d''information commune'
  WHEN 'MISINFOPRE' THEN 'Mission d''information de la Conférence des présidents'
  WHEN 'DELEG' THEN 'Délégation parlementaire'          WHEN 'DELEGBUREAU' THEN 'Délégation du Bureau'
  WHEN 'DELEGSENAT' THEN 'Délégation du Sénat'          WHEN 'OFFPAR' THEN 'Office parlementaire'
  WHEN 'GOUVERNEMENT' THEN 'Gouvernement'               WHEN 'MINISTERE' THEN 'Ministère'
  WHEN 'PRESREP' THEN 'Présidence de la République'     WHEN 'CONSTITU' THEN 'Conseil constitutionnel'
  WHEN 'HCJ' THEN 'Haute Cour'                          WHEN 'CJR' THEN 'Cour de justice de la République'
  WHEN 'API' THEN 'Assemblée parlementaire internationale'
  WHEN 'ORGEXTPARL' THEN 'Organisme extra-parlementaire'
END;

-- Libellé d'une qualité, accordé à la civilité : 'mme' => féminin,
-- 'm' => masculin, NULL => écriture inclusive (point médian).
-- Requête : libelle_qualite(m.qualite, p.civilite).
CREATE MACRO libelle_qualite(q, civ) AS (
  SELECT CASE CIV WHEN 'mme' THEN F WHEN 'm' THEN H ELSE N END AS LIBELLE
  FROM (VALUES
    ('membre', 'Membre', 'Membre', 'Membre')
    , ('membre_titulaire', 'Membre titulaire', 'Membre titulaire', 'Membre titulaire')
    , ('membre_suppleant', 'Membre suppléant', 'Membre suppléante', 'Membre suppléant·e')
    , ('membre_de_droit', 'Membre de droit', 'Membre de droit', 'Membre de droit')
    , ('membre_bureau', 'Membre du bureau', 'Membre du bureau', 'Membre du bureau')
    , ('president', 'Président', 'Présidente', 'Président·e')
    , ('president_de_droit', 'Président de droit', 'Présidente de droit', 'Président·e de droit')
    , ('president_delegue', 'Président délégué', 'Présidente déléguée', 'Président·e délégué·e')
    , ('president_executif', 'Président exécutif', 'Présidente exécutive', 'Président·e exécutif·ve')
    , ('co_president', 'Coprésident', 'Coprésidente', 'Coprésident·e')
    , ('vice_president', 'Vice-président', 'Vice-présidente', 'Vice-président·e')
    , ('vice_president_delegue', 'Vice-président délégué', 'Vice-présidente déléguée', 'Vice-président·e délégué·e')
    , ('vice_president_honneur', 'Vice-président d''honneur', 'Vice-présidente d''honneur', 'Vice-président·e d''honneur')
    , ('secretaire', 'Secrétaire', 'Secrétaire', 'Secrétaire')
    , ('secretaire_adjoint', 'Secrétaire adjoint', 'Secrétaire adjointe', 'Secrétaire adjoint·e')
    , ('secretaire_general', 'Secrétaire général', 'Secrétaire générale', 'Secrétaire général·e')
    , ('secretaire_general_adjoint', 'Secrétaire général adjoint', 'Secrétaire générale adjointe', 'Secrétaire général·e adjoint·e')
    , ('questeur', 'Questeur', 'Questrice', 'Questeur·rice')
    , ('tresorier', 'Trésorier', 'Trésorière', 'Trésorier·e')
    , ('tresorier_adjoint', 'Trésorier adjoint', 'Trésorière adjointe', 'Trésorier·e adjoint·e')
    , ('rapporteur', 'Rapporteur', 'Rapporteure', 'Rapporteur·e')
    , ('co_rapporteur', 'Corapporteur', 'Corapporteure', 'Corapporteur·e')
    , ('rapporteur_adjoint', 'Rapporteur adjoint', 'Rapporteure adjointe', 'Rapporteur·e adjoint·e')
    , ('rapporteur_general', 'Rapporteur général', 'Rapporteure générale', 'Rapporteur·e général·e')
    , ('rapporteur_special', 'Rapporteur spécial', 'Rapporteure spéciale', 'Rapporteur·e spécial·e')
    , ('rapporteur_pour_avis', 'Rapporteur pour avis', 'Rapporteure pour avis', 'Rapporteur·e pour avis')
    , ('rapporteur_thematique', 'Rapporteur thématique', 'Rapporteure thématique', 'Rapporteur·e thématique')
    , ('porte_parole', 'Porte-parole', 'Porte-parole', 'Porte-parole')
    , ('delegue', 'Délégué', 'Déléguée', 'Délégué·e')
    , ('representant', 'Représentant', 'Représentante', 'Représentant·e')
    , ('representant_suppleant', 'Représentant suppléant', 'Représentante suppléante', 'Représentant·e suppléant·e')
    , ('chef', 'Chef', 'Cheffe', 'Chef·fe')
    , ('president_republique', 'Président de la République', 'Présidente de la République', 'Président·e de la République')
    , ('premier_ministre', 'Premier ministre', 'Première ministre', 'Premier·ère ministre')
    , ('ministre', 'Ministre', 'Ministre', 'Ministre')
    , ('ministre_delegue', 'Ministre délégué', 'Ministre déléguée', 'Ministre délégué·e')
    , ('secretaire_etat', 'Secrétaire d''État', 'Secrétaire d''État', 'Secrétaire d''État')
    , ('en_mission', 'En mission', 'En mission', 'En mission')
    , ('collaborateur', 'Collaborateur', 'Collaboratrice', 'Collaborateur·rice')
    , ('autre', 'Autre fonction', 'Autre fonction', 'Autre fonction')
  ) AS T(CODE, H, F, N)
  WHERE CODE = CAST(Q AS VARCHAR));

-- =====================================================================
-- RÉFÉRENTIEL DES PÉRIODES
-- =====================================================================

CREATE SEQUENCE PERIODES_LEGISLATIVES_ID_SEQ START 1;

-- Rôle : unité de numérotation de chaque chambre. Une ligne par législature
-- de l'Assemblée ou par session du Sénat (le Sénat n'a pas de législature).
-- Seuls textes et scrutins portent une période, car leur numéro recommence
-- à chaque période ; ailleurs, la période se déduit par jointure.
CREATE TABLE PERIODES_LEGISLATIVES (
  ID         SMALLINT PRIMARY KEY DEFAULT nextval('periodes_legislatives_id_seq')
  , CHAMBRE    chambre NOT NULL           -- valeurs : assemblee | senat | parlement_europeen
  , PERIOD_TYPE       type_periode NOT NULL      -- valeurs : legislature | session_senat | legislature_europeenne
  , NUMERO     SMALLINT NOT NULL          -- ex. 17 (AN) ; 2025 pour la session 2025-2026 (Sénat) ; 10 (PE)
  , LIBELLE    VARCHAR NOT NULL CHECK (non_vide(LIBELLE))  -- ex. 'XVIIe législature', 'Session 2025-2026'
  , DATE_DEBUT DATE NOT NULL
  , DATE_FIN   DATE                       -- NULL = période en cours
  , CREATED_AT TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , UPDATED_AT TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , IMPORT_ID  INTEGER REFERENCES IMPORTS (ID)  -- NULL = saisie manuelle
  -- Impact : chaque chambre a son type de période (l'Assemblée des
  -- législatures, le Sénat des sessions, le PE des législatures européennes) ;
  -- numéro plausible (Ve République ; années de session ; PE depuis 1979).
  , CHECK (CASE CHAMBRE
           WHEN 'assemblee'          THEN PERIOD_TYPE = 'legislature' AND NUMERO BETWEEN 1 AND 99
           WHEN 'senat'              THEN PERIOD_TYPE = 'session_senat' AND NUMERO BETWEEN 1958 AND 2200
           WHEN 'parlement_europeen' THEN PERIOD_TYPE = 'legislature_europeenne' AND NUMERO BETWEEN 1 AND 99
           ELSE FALSE END)
  , CHECK (DATE_FIN >= DATE_DEBUT)
  , CHECK (UPDATED_AT >= CREATED_AT)
  , UNIQUE (CHAMBRE, NUMERO)
  -- Cible des clés composites (periode_legislative_id, chambre) : garantit
  -- qu'un texte ou un scrutin porte une période de sa propre chambre.
  , UNIQUE (ID, CHAMBRE)
  -- Pas deux périodes d'une même chambre qui se chevauchent : macro
  -- periodes_qui_se_chevauchent().
);
COMMENT ON TABLE PERIODES_LEGISLATIVES IS 'Législature (AN) ou session (Sénat) : unité de numérotation des textes et scrutins.';

-- =====================================================================
-- ORGANES
-- =====================================================================

CREATE SEQUENCE ORGANES_ID_SEQ START 1;

-- Rôle : tout organe, quel que soit son type (groupes, commissions, CMP,
-- groupes d'amitié, partis, alliances, Gouvernement...). Une seule table
-- cible pour les mandats, les réunions et les auteurs d'amendements.
-- Un même groupe a un organe par chambre et par législature (AN : nouveau
-- PO à chaque législature) ; ils sont reliés par organe_liens.
CREATE TABLE ORGANES (
  ID                  INTEGER PRIMARY KEY DEFAULT nextval('organes_id_seq')
  , CODE_ORGANE                 VARCHAR NOT NULL UNIQUE CHECK (non_vide(CODE_ORGANE))  -- ex. 'PO845401', 'SENAT-COMEUR-AFEU'
  , ORGANE_TYPE         type_organe NOT NULL        -- valeurs : voir le type type_organe, ex. 'GP', 'COMPER', 'COMSENAT'
  , CHAMBRE             chambre                     -- valeurs : assemblee | senat | parlement_europeen ; NULL pour le Gouvernement ou un organe extérieur
  , PARENT_ID           INTEGER REFERENCES ORGANES (ID)  -- ex. une sous-commission vers sa commission
  , NOM                 VARCHAR NOT NULL CHECK (non_vide(NOM))  -- ex. 'Commission des finances, de l''économie générale et du contrôle budgétaire'
  , NOM_COURT           VARCHAR CHECK (non_vide(NOM_COURT))     -- ex. 'Commission des finances'
  , NOM_PRECEDENT       VARCHAR CHECK (non_vide(NOM_PRECEDENT)) -- nom avant le dernier changement de nom
  , NOM_COURT_PRECEDENT VARCHAR CHECK (non_vide(NOM_COURT_PRECEDENT))
  , DATE_DEBUT          DATE
  , DATE_FIN            DATE                        -- NULL = organe actif
  , CREATED_AT          TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , UPDATED_AT          TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , IMPORT_ID           INTEGER REFERENCES IMPORTS (ID)
  , SOURCE_HASH         VARCHAR CHECK (est_md5(SOURCE_HASH))  -- empreinte du document source : ligne inchangée = pas de réécriture
  , CHECK (PARENT_ID != ID)
  -- Impact : un type propre à une chambre (SENAT, COMSENAT, GROUPESENAT,
  -- ASSEMBLEE...) porte cette chambre.
  , CHECK (chambre_du_type(ORGANE_TYPE) IS NULL OR CHAMBRE IS NOT DISTINCT FROM chambre_du_type(ORGANE_TYPE))
  , CHECK (DATE_FIN >= DATE_DEBUT)
  , CHECK (UPDATED_AT >= CREATED_AT)
  -- Cible de la clé composite des sous-types et des mandats : garantit le type de l'organe.
  , UNIQUE (ID, ORGANE_TYPE)
);
COMMENT ON TABLE ORGANES IS 'Tout organe : groupe, parti, alliance, commission, CMP, délégation, Gouvernement...';

-- Rôle : sous-type des organes de type 'GP' (groupe de l'AN, ou du PE plus
-- tard) ou 'GROUPESENAT' (groupe du Sénat), avec les colonnes propres aux
-- groupes. Toute colonne qui doit désigner un groupe politique référence
-- cette table, jamais organes directement.
CREATE TABLE GROUPES_POLITIQUES (
  ORGANE_ID          INTEGER PRIMARY KEY
  , ORGANE_TYPE               type_organe NOT NULL CHECK (ORGANE_TYPE IN ('GP', 'GROUPESENAT'))  -- valeurs : GP | GROUPESENAT
  , COULEUR            VARCHAR CHECK (regexp_full_match(COULEUR, '#[0-9A-Fa-f]{6}'))  -- ex. '#77AA79'
  , LOGO_URL           VARCHAR CHECK (est_url(LOGO_URL))
  , POSITION_POLITIQUE VARCHAR CHECK (POSITION_POLITIQUE IN ('extreme_gauche', 'gauche', 'centre_gauche', 'centre'
                                                           , 'centre_droit', 'droite', 'extreme_droite'))
  , CREATED_AT         TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , UPDATED_AT         TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , IMPORT_ID          INTEGER REFERENCES IMPORTS (ID)
  , CHECK (UPDATED_AT >= CREATED_AT)
  -- Impact : impossible de déclarer comme groupe un organe d'un autre type.
  , FOREIGN KEY (ORGANE_ID, ORGANE_TYPE) REFERENCES ORGANES (ID, ORGANE_TYPE)
);
COMMENT ON TABLE GROUPES_POLITIQUES IS 'Sous-type des organes de type GP ou GROUPESENAT.';

CREATE SEQUENCE CIRCONSCRIPTIONS_ID_SEQ START 1;

-- Rôle : circonscriptions électorales, rattachées aux mandats parlementaires.
CREATE TABLE CIRCONSCRIPTIONS (
  ID          INTEGER PRIMARY KEY DEFAULT nextval('circonscriptions_id_seq')
  , CODE        VARCHAR NOT NULL UNIQUE CHECK (non_vide(CODE))  -- ex. '75-01' (législative), '21' (sénatoriale)
  , DEPARTEMENT VARCHAR NOT NULL CHECK (non_vide(DEPARTEMENT))  -- ex. '75', '2A', '971'
  , NUMERO      SMALLINT CHECK (NUMERO >= 0)         -- ex. 1 ; 0 pour une circonscription sénatoriale (le département)
  , LIBELLE     VARCHAR NOT NULL CHECK (non_vide(LIBELLE))      -- ex. '1re circonscription de Paris'
  , CREATED_AT  TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , UPDATED_AT  TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , IMPORT_ID   INTEGER REFERENCES IMPORTS (ID)
  , CHECK (UPDATED_AT >= CREATED_AT)
);
COMMENT ON TABLE CIRCONSCRIPTIONS IS 'Circonscriptions électorales (législatives et sénatoriales).';

CREATE SEQUENCE MANDATS_ID_SEQ START 1;

-- Rôle : appartenance d'une personne à un organe sur une période, avec une
-- qualité. Remplace mandats, mandats_parlementaires et les colonnes
-- « situation actuelle » de parlementaires (groupe, circonscription, actif).
-- Une personne peut cumuler (ministre, membre d'un groupe dont le groupe est
-- dans une alliance) ; deux mandats dans le même organe (membre et
-- vice-président), ou deux groupes politiques en même temps, sont signalés
-- par des contrôles d'information, pas refusés.
-- Une qualité double de la source (« Président et rapporteur ») donne la
-- qualité principale et le reste dans qualite_precision : deux mandats
-- dans le même organe sur la même période seraient refusés.
CREATE TABLE MANDATS (
  ID                 INTEGER PRIMARY KEY DEFAULT nextval('mandats_id_seq')
  , CODE_MANDAT                VARCHAR UNIQUE CHECK (non_vide(CODE_MANDAT))  -- identifiant du mandat dans la source, ex. 'PM843173'
  , PERSONNE_ID        INTEGER NOT NULL REFERENCES PERSONNES (ID)
  , ORGANE_ID          INTEGER NOT NULL
  , ORGANE_TYPE        type_organe NOT NULL          -- copie de organes.organe_type, ex. 'GP', 'COMPER' (contrôle de circonscription_id, filtres sans jointure)
  , QUALITE            qualite_mandat NOT NULL       -- valeurs : voir le type qualite_mandat, ex. 'membre', 'vice_president' ; libellé : libelle_qualite()
  , RANG               SMALLINT CHECK (RANG >= 1)    -- ex. 1 pour « Premier vice-président »
  , QUALITE_PRECISION  VARCHAR CHECK (non_vide(QUALITE_PRECISION))  -- libellé source quand il dit plus que qualite, ex. 'Rapporteur spécial au nom de la commission des finances : Sécurité'
  , CIRCONSCRIPTION_ID INTEGER REFERENCES CIRCONSCRIPTIONS (ID)
  , DATE_DEBUT         DATE NOT NULL
  , DATE_FIN           DATE                          -- NULL = mandat en cours
  , CREATED_AT         TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , UPDATED_AT         TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , IMPORT_ID          INTEGER REFERENCES IMPORTS (ID)
  , SOURCE_HASH        VARCHAR CHECK (est_md5(SOURCE_HASH))
  -- Impact : seul un mandat parlementaire porte une circonscription.
  , CHECK (CIRCONSCRIPTION_ID IS NULL OR ORGANE_TYPE IN ('ASSEMBLEE', 'SENAT'))
  , CHECK (DATE_FIN >= DATE_DEBUT)
  , CHECK (UPDATED_AT >= CREATED_AT)
  -- Impact : organe_type ne peut pas diverger du type réel de l'organe.
  , FOREIGN KEY (ORGANE_ID, ORGANE_TYPE) REFERENCES ORGANES (ID, ORGANE_TYPE)
  -- Chevauchements signalés (non bloquants) : macros mandats_qui_se_chevauchent(),
  -- groupes_qui_se_chevauchent() ; répartition : chevauchements_par_type().
);
COMMENT ON TABLE MANDATS IS 'Appartenance d''une personne à un organe sur une période, avec une qualité.';

-- Ex-EXCLUDE : deux périodes d'une même chambre qui se chevauchent.
CREATE MACRO periodes_qui_se_chevauchent() AS TABLE
  SELECT
PERIODE_A.ID AS ID_A
, PERIODE_B.ID AS ID_B
, PERIODE_A.CHAMBRE
  FROM PERIODES_LEGISLATIVES AS PERIODE_A INNER JOIN PERIODES_LEGISLATIVES AS PERIODE_B
    ON PERIODE_A.CHAMBRE = PERIODE_B.CHAMBRE AND PERIODE_A.ID < PERIODE_B.ID
   AND se_chevauchent(PERIODE_A.DATE_DEBUT, PERIODE_A.DATE_FIN, PERIODE_B.DATE_DEBUT, PERIODE_B.DATE_FIN);

-- Information : deux mandats d'une personne dans le même organe qui se
-- chevauchent. Cas normal : l'AN publie un mandat par qualité (membre, puis
-- vice-président en parallèle) ; même qualité = doublon probable.
CREATE MACRO mandats_qui_se_chevauchent() AS TABLE
  SELECT
MANDAT_A.ID AS ID_A
, MANDAT_B.ID AS ID_B
, MANDAT_A.PERSONNE_ID
, MANDAT_A.ORGANE_ID
  FROM MANDATS AS MANDAT_A INNER JOIN MANDATS AS MANDAT_B
    ON MANDAT_A.PERSONNE_ID = MANDAT_B.PERSONNE_ID AND MANDAT_A.ORGANE_ID = MANDAT_B.ORGANE_ID AND MANDAT_A.ID < MANDAT_B.ID
   AND se_chevauchent(MANDAT_A.DATE_DEBUT, MANDAT_A.DATE_FIN, MANDAT_B.DATE_DEBUT, MANDAT_B.DATE_FIN);

-- Information : deux groupes politiques en même temps (AN ou Sénat). Cas
-- vus dans clair : bornes de deux législatures qui se recouvrent de quelques
-- jours. Une alliance (ALLIANCE) n'est pas un groupe : pas de conflit.
CREATE MACRO groupes_qui_se_chevauchent() AS TABLE
  SELECT
MANDAT_A.ID AS ID_A
, MANDAT_B.ID AS ID_B
, MANDAT_A.PERSONNE_ID
  FROM MANDATS AS MANDAT_A INNER JOIN MANDATS AS MANDAT_B
    ON MANDAT_A.PERSONNE_ID = MANDAT_B.PERSONNE_ID AND MANDAT_A.ID < MANDAT_B.ID
   AND MANDAT_A.ORGANE_TYPE IN ('GP', 'GROUPESENAT') AND MANDAT_B.ORGANE_TYPE IN ('GP', 'GROUPESENAT')
   AND se_chevauchent(MANDAT_A.DATE_DEBUT, MANDAT_A.DATE_FIN, MANDAT_B.DATE_DEBUT, MANDAT_B.DATE_FIN);

-- Information : répartition des mandats chevauchant un autre mandat du même
-- organe, par type d'organe ; part = mandats concernés / mandats du type.
CREATE MACRO chevauchements_par_type() AS TABLE
  WITH IDS AS (SELECT ID_A AS ID FROM mandats_qui_se_chevauchent()
               UNION
               SELECT ID_B FROM mandats_qui_se_chevauchent()
)

SELECT
MANDAT.ORGANE_TYPE
, famille_du_type(MANDAT.ORGANE_TYPE) AS FAMILLE
, count(1) AS NB_MANDATS
         , count(CHEVAUCHANT.ID) AS NB_CHEVAUCHANTS
, round(100.0 * count(CHEVAUCHANT.ID) / count(1), 1) AS PART_PCT
  FROM MANDATS AS MANDAT LEFT JOIN IDS AS CHEVAUCHANT
ON MANDAT.ID = CHEVAUCHANT.ID
  GROUP BY ALL
ORDER BY NB_CHEVAUCHANTS DESC;
