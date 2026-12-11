-- =====================================================================
-- Clair : remplissage du modèle lot 1 DuckDB depuis le schéma lake.clair_pg
-- (modèle actuel, clés UUID texte). Lecture seule côté clair_pg.
-- Exécution : par pipeline/run.py (le modèle est créé avant l'adaptateur).
-- Principe :
--   1. copie des colonnes utiles de clair dans des tables temporaires (src_*) ;
--   2. tables de correspondance UUID clair -> identifiant entier (id_*),
--      repris du lac pour une clé source déjà publiée (bloc 00), sinon
--      attribués par les séquences du modèle ;
--   3. insertion table par table, parents avant enfants. Les contraintes du
--      modèle refusent toute ligne incohérente : l'adaptateur écarte d'abord
--      les lignes qu'il sait non conformes et les compte dans rejets ;
--   4. bilan : lignes chargées, lignes écartées, résultat des contrôles.
-- Tout ce qui est temporaire (TEMP) disparaît à la fin de la session.
-- Choix provisoires, à valider (repérés « CHOIX » ci-dessous) :
--   - libellés 'R' (AN) et NULL (Sénat) : statut 'a_discuter' ;
--   - AN, législature close : statut ouvert => 'traite', 'autre', 'non_examine'
--     (règle de DENOUEMENTS.md § 5) ;
--   - dossier d'un texte = dossier le plus cité par ses amendements et articles
--     (égalité : plus petit uid de dossier) ;
--   - session Sénat d'un texte = celle de son premier amendement déposé ;
--   - séances publiques sans réunion dans clair : créées depuis les interventions ;
--   - mandats de groupe : AN, mandats GP réels des données AN gardées par
--     clair (source_data) ; Sénat, dates du mandat parlementaire (clair ne
--     garde que le groupe courant) ;
--   - mandats exclusifs (mandat parlementaire d'une chambre, groupe) qui se
--     recouvrent : fin ramenée à la veille du suivant ;
--   - même personne, organe et qualité, périodes qui se chevauchent : une
--     ligne (dates min / max) ; « membre » découpé autour des périodes où la
--     personne a une autre qualité dans le même organe ;
--   - qualités de clair (87 libellés) ramenées aux codes qualite_mandat par
--     préfixe ; libellé source gardé dans qualite_precision s'il dit plus ;
--   - filiation d'articles : texte dérivé (BTC, BTA) -> texte source, même
--     numéro d'article.
-- Codes sources réécrits (clair s'écarte des conventions des sources) :
--   - types d'organes du Sénat inventés par clair (COMMISSION,
--     DELEGATION/OFFICE, INTERNE) -> codeType AN (COMSENAT, DELEGSENAT,
--     BUREAU) ; groupes du Sénat -> GROUPESENAT ;
--   - codes de procédure Sénat : libellés de clair faux pour PJLR, PJLG,
--     PPRE, MREF ; correspondance refaite depuis senat.dosleg_typloi
--     (base canutes).
-- =====================================================================

-- Les tables de clair sont lues dans le schéma `clair_pg` du lac DuckLake (copie de
-- la base Postgres, attaché par run.py sous le nom `lake`). Contrat : pipeline/README.md.

SET force_compression = 'zstd';

-- Horodatages de clair : timestamp sans fuseau, UTC par convention.
CREATE TEMP MACRO utc(ts) AS timezone('UTC', TS);
-- Chaîne vide ou faite d'espaces => NULL.
CREATE TEMP MACRO vide_null(s) AS nullif(trim(S), '');
-- Clé d'organe : PO... (AN) tel quel ; référence Sénat préfixée 'SENAT-'.
CREATE TEMP MACRO uid_organe(r) AS
  CASE WHEN R IS NULL THEN NULL WHEN R LIKE 'PO%' OR R LIKE 'SENAT-%' THEN R ELSE 'SENAT-' || R END;
-- Session du Sénat d'une date : du 1er octobre N au 30 septembre N+1 => N.
CREATE TEMP MACRO session_senat(d) AS year(D) - CASE WHEN month(D) < 10 THEN 1 ELSE 0 END;

-- Lignes écartées, par table et par motif.
CREATE TEMP TABLE REJETS (TABLE_CIBLE VARCHAR, MOTIF VARCHAR, NB BIGINT);

-- =====================================================================
-- 1. COPIE DES SOURCES
-- =====================================================================

CREATE TEMP TABLE SRC_AMENDEMENTS AS
  SELECT
ID
, UID AS CODE_AMENDEMENT  -- colonne source en mot-clé -- noqa: RF04
, CHAMBRE
, LEGISLATURE
, TEXTE_REF
, DOSSIER_ID
, NUMERO
, NUMERO_ORDRE
, ARTICLE_VISE
         , ALINEA_NUMERO
, SORT
, DATE_DEPOT
, DATE_SORT
, PARLEMENTAIRE_ID
, AUTEUR_REF
, GROUPE_REF
         , AMENDEMENT_PARENT_ID
, DISPOSITIF
, EXPOSE_SOMMAIRE
, ID_DISCUSSION_COMMUNE
, ID_DISCUSSION_IDENTIQUE
         , POSITION_DISCUSSION_COMMUNE
, POSITION_DISCUSSION_IDENTIQUE
, SEANCE_DISCUSSION_REF
, TRI_AMENDEMENT
         , CREATED_AT
, UPDATED_AT
  FROM LAKE.CLAIR_PG.AMENDEMENTS;
CREATE TEMP TABLE SRC_COSIGNATAIRES AS SELECT
A AS AMENDEMENT_ID
, B AS PARLEMENTAIRE_ID
FROM LAKE.CLAIR_PG._AMENDEMENTCOSIGNATAIRES;
CREATE TEMP TABLE SRC_AMENDEMENT_SCRUTIN AS SELECT
A AS AMENDEMENT_ID
, B AS SCRUTIN_ID
FROM LAKE.CLAIR_PG._AMENDEMENTTOSCRUTIN;
CREATE TEMP TABLE SRC_COMMISSIONS AS FROM LAKE.CLAIR_PG.COMMISSIONS;
ALTER TABLE SRC_COMMISSIONS RENAME COLUMN TYPE TO COMMISSION_TYPE;  -- colonne source en mot-clé -- noqa: RF04
CREATE TEMP TABLE SRC_DOSSIERS AS
  SELECT
ID
, UID AS CODE_DOSSIER  -- colonne source en mot-clé -- noqa: RF04
, TITRE
, TITRE_COURT
, PROCEDURE_CODE
, PROCEDURE_LIBELLE
, ETAT
, DATE_DEPOT
, DATE_ADOPTION
         , LOI_NUMERO
, LOI_TITRE
, LOI_DATE_JO
, URL_LEGIFRANCE
, CREATED_AT
, UPDATED_AT
  FROM LAKE.CLAIR_PG.DOSSIERS_LEGISLATIFS;
CREATE TEMP TABLE SRC_GROUPES AS FROM LAKE.CLAIR_PG.GROUPES_POLITIQUES;
ALTER TABLE SRC_GROUPES RENAME COLUMN POSITION TO POSITION_GROUPE;  -- colonne source en mot-clé -- noqa: RF04
CREATE TEMP TABLE SRC_INTERVENTIONS AS
  SELECT
ID
, SEANCE_ID
, SEANCE_UID
, REUNION_ID
, CHAMBRE
, DATE AS DATE_INTERVENTION  -- colonne source en mot-clé -- noqa: RF04
, TYPE AS INTERVENTION_TYPE  -- colonne source en mot-clé -- noqa: RF04
, CONTENU
, PARLEMENTAIRE_ID
, ORDRE
, ORDRE_ABSOLU
         , ORATEUR_NOM
, ORATEUR_PRENOM
, ORATEUR_QUALITE
, SOURCE_UID
, AMENDEMENTS_VISES
, EST_PRESIDENCE
, DOSSIER_ID
         , CREATED_AT
, UPDATED_AT
  FROM LAKE.CLAIR_PG.INTERVENTIONS;
CREATE TEMP TABLE SRC_INTERVENTION_SCRUTIN AS FROM LAKE.CLAIR_PG.INTERVENTION_SCRUTIN;
CREATE TEMP TABLE SRC_MANDATS AS FROM LAKE.CLAIR_PG.MANDATS;
CREATE TEMP TABLE SRC_MANDATS_PARLEMENTAIRES AS
  SELECT
ID
, PERSONNE_ID
, CHAMBRE
, LEGISLATURE
, DATE_DEBUT
, DATE_FIN
, GROUPE_ID
, CIRCONSCRIPTION_ID
, CREATED_AT
, UPDATED_AT
  FROM LAKE.CLAIR_PG.MANDATS_PARLEMENTAIRES;
CREATE TEMP TABLE SRC_PARLEMENTAIRES AS
  SELECT
ID
, SLUG
, CHAMBRE
, NOM
, PRENOM
, SEXE
, DATE_NAISSANCE
, LIEU_NAISSANCE
, PROFESSION
, PHOTO_URL
         , TWITTER
, FACEBOOK
, EMAIL
, SITE_WEB
, SOURCE_ID
         , CASE WHEN CHAMBRE = 'assemblee' THEN SOURCE_DATA::JSON->'etatCivil' END AS ETAT_CIVIL
         , CASE WHEN CHAMBRE = 'assemblee' THEN SOURCE_DATA::JSON->>'uri_hatvp' END AS URI_HATVP
         , CASE WHEN CHAMBRE = 'assemblee' THEN SOURCE_DATA::JSON->'mandats'->'mandat' END AS MANDATS_AN
         , CREATED_AT
, UPDATED_AT
  FROM LAKE.CLAIR_PG.PARLEMENTAIRES;
CREATE TEMP TABLE SRC_IDENTIFIANTS AS FROM LAKE.CLAIR_PG.PARLEMENTAIRES_IDENTIFIANTS;
CREATE TEMP TABLE SRC_HATVP AS SELECT DISTINCT
PARLEMENTAIRE_ID
, URL_DOSSIER
FROM LAKE.CLAIR_PG.DECLARATIONS_HATVP;
CREATE TEMP TABLE SRC_REUNIONS AS
  SELECT
ID
, UID AS CODE_REUNION  -- colonne source en mot-clé -- noqa: RF04
, TYPE AS REUNION_TYPE  -- colonne source en mot-clé -- noqa: RF04
, ETAT
, DATE_DEBUT
, DATE_FIN
, LIEU
, ORGANE_REF
, CREATED_AT
, UPDATED_AT
FROM LAKE.CLAIR_PG.REUNIONS;
CREATE TEMP TABLE SRC_SCRUTINS AS
  SELECT
ID
, NUMERO
, DATE AS DATE_SCRUTIN  -- colonne source en mot-clé -- noqa: RF04
, TITRE
, TYPE_VOTE
, NATURE_VOTE
, SORT
, NOMBRE_VOTANTS
, NOMBRE_POUR
, NOMBRE_CONTRE
         , NOMBRE_ABSTENTION
, CHAMBRE
, SESSION AS SESSION_SCRUTIN  -- colonne source en mot-clé -- noqa: RF04
, SEANCE_REF
, DOSSIER_ID
, AMENDEMENT_ID
, DEMANDEUR_TEXTE
         , CASE WHEN CHAMBRE = 'assemblee' THEN SOURCE_DATA::JSON END AS SOURCE_DATA
, CREATED_AT
, UPDATED_AT
  FROM LAKE.CLAIR_PG.SCRUTINS;
CREATE TEMP TABLE SRC_TEXTES_ARTICLES AS FROM LAKE.CLAIR_PG.TEXTES_ARTICLES;
CREATE TEMP TABLE SRC_VOTES AS FROM LAKE.CLAIR_PG.VOTES;
ALTER TABLE SRC_VOTES RENAME COLUMN POSITION TO POSITION_VOTE;  -- colonne source en mot-clé -- noqa: RF04
CREATE TEMP TABLE SRC_CIRCONSCRIPTIONS AS FROM LAKE.CLAIR_PG.CIRCONSCRIPTIONS;
ALTER TABLE SRC_CIRCONSCRIPTIONS RENAME COLUMN TYPE TO CIRCONSCRIPTION_TYPE;  -- colonne source en mot-clé -- noqa: RF04
