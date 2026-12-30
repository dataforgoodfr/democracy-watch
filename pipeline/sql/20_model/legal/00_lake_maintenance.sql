-- =====================================================================
-- Clair : modèle de données V3, version DuckDB (v2.0)
-- Base de travail du pipeline (staging.duckdb), reconstruite vide à chaque
-- passage. Toute ligne incohérente est refusée à l'insertion, ce qui arrête
-- le chargement ; les règles que DuckDB ne sait pas vérifier à l'insertion
-- sont des macros de contrôle, définies dans le bloc de leur dernière
-- dépendance et résumées par controles() en fin de fichier, appelées en étape 7.
-- Exécution : duckdb staging.duckdb -c ".read DATA_MODEL_LOT1.sql"
--
-- Sources : DATA_MODEL_LOT1.sql est compilé par compile_model.py depuis les
-- blocs sql/NN_*.sql, concaténés dans l'ordre de leur préfixe. Un bloc ne
-- référence que des objets des blocs précédents (DuckDB lie tables et types
-- à la création, y compris dans les macros) :
--   00 LakeMaintenance : macros générales, sources, imports ;
--   10 Personnes       : personnes et tables personne_* ;
--   20 Organes         : périodes, organes, groupes, circonscriptions,
--                        mandats (dépend donc de Personnes) ;
--   30 Legislatif      : dossiers, textes, articles, amendements ;
--   40 Séances         : réunions, scrutins, votes, interventions ;
--   50 Liaisons        : tables de liaison entre objets des blocs précédents ;
--   60 vues de lecture du travail législatif ;
--   90 LakeMaintenance : contrôles transverses et synthèse controles().
--
-- Conventions (reprises du modèle Postgres DATA_MODEL_V3.sql) :
--   - clés internes INTEGER (SMALLINT pour les petits référentiels) ; chaque
--     table à clé autonome (colonne id) a sa séquence <table>_id_seq et
--     DEFAULT nextval : l'adaptateur alloue par nextval, car un id explicite
--     n'avance pas la séquence. Pas de séquence pour les clés étrangères ou
--     composites ; identifiants sources en VARCHAR UNIQUE ;
--   - noms en français snake_case ; booléens préfixés est_ ;
--   - colonnes de contexte = copie d'un identifiant du parent, vérifiée
--     par une clé étrangère composite ;
--   - colonnes d'entrepôt sur toutes les tables : created_at, updated_at,
--     import_id ; plus source_hash sur les tables alimentées document par
--     document depuis une source ;
--   - chaque colonne de type ENUM rappelle ses valeurs en commentaire ;
--   - libellés d'affichage des ENUM dans des macros libelle_*() ;
--   - un contrôle qui dépend d'une valeur d'ENUM cite toutes les valeurs
--     (CASE exhaustif, ELSE false) : une valeur ajoutée sans règle, ou mal
--     orthographiée dans le contrôle, fait échouer l'insertion au lieu de
--     passer sans contrôle.
--
-- Adaptations à DuckDB (mesures : ../../target_archi/MESURES_DUCKDB.md) :
--   - stockage en colonnes : l'ordre des colonnes n'a plus d'effet sur la
--     place ; colonnes rangées dans un ordre logique (clés, attributs,
--     colonnes d'entrepôt) ;
--   - tables *_contenus fusionnées dans leur table principale (articles,
--     amendements, interventions) : une requête ne lit que les colonnes
--     qu'elle cite, séparer le texte long n'apporte rien ;
--   - pas de daterange : date_debut / date_fin + CHECK d'ordre ; les
--     chevauchements (EXCLUDE de Postgres) deviennent des macros de contrôle ;
--   - colonnes booléennes générées (cibles de clés composites) remplacées
--     par des colonnes normales + CHECK qui imposent la même valeur ;
--   - pas de cascade (ON UPDATE / ON DELETE CASCADE refusés) : la base est
--     reconstruite à chaque passage, l'ordre de chargement suffit ;
--   - pas de ALTER TABLE ... ADD FOREIGN KEY : chaque table référencée est
--     créée avant ses enfants (reunions avant amendement_discussions) ;
--   - auto-références : parent et enfant en instructions INSERT séparées ;
--   - une ligne référencée par une clé étrangère ne peut être ni supprimée
--     ni mise à jour sur une colonne indexée (DuckDB traite l'UPDATE en
--     suppression + insertion) : la base se recharge, elle ne se corrige pas ;
--   - pas de déclencheurs : created_at / updated_at posés par le pipeline,
--     DEFAULT current_timestamp en secours, CHECK updated_at >= created_at ;
--   - pas de tsvector : l'index plein texte (extension fts) est construit
--     par l'API sur amendements et interventions, pas dans cette base ;
--   - pas d'index secondaires : DuckDB crée un index (ART) pour chaque clé
--     primaire, UNIQUE et clé étrangère ; les filtres s'appuient sur les
--     statistiques min/max par bloc ;
--   - ENUM non modifiables (pas de ALTER TYPE) : modifier le bloc suffit,
--     la base est recréée à chaque passage ;
--   - pas de COLLATE "C" : la comparaison binaire est celle par défaut.
--
-- Contrôles en plus du modèle Postgres (profilés sur les données de clair) :
--   chaînes obligatoires non vides, formats d'identifiants (uid AN, PA,
--   matricule Sénat, Wikidata), cohérence uid / colonnes dérivées (nature,
--   numéro, délibération), dates dans le bon ordre, décomptes positifs et
--   cohérents, couleurs, URL, courriels, champs de loi réservés aux
--   dossiers promulgués.
-- Écart au modèle Postgres : amendements reçoit organe_examen_id et
--   deliberation, car le numéro n'est unique que par texte, organe
--   d'examen et délibération (23 620 doublons (texte, numéro) dans clair).
-- =====================================================================

SET force_compression = 'zstd';

-- =====================================================================
-- BLOC LAKEMAINTENANCE
-- Macros générales, statut des imports, sources et lots d'import.
-- Ne dépend d'aucun autre bloc.
-- =====================================================================

-- =====================================================================
-- MACROS GÉNÉRALES
-- =====================================================================

-- Chaîne renseignée : NULL accepté (la nullité relève de NOT NULL), mais
-- pas une chaîne vide ou faite d'espaces.
CREATE MACRO non_vide(s) AS S IS NULL OR trim(S) != '';

-- Empreinte md5 en hexadécimal (32 caractères), telle que produite par
-- md5(ligne::VARCHAR) au chargement.
CREATE MACRO est_md5(h) AS H IS NULL OR regexp_full_match(H, '[0-9a-f]{32}');

-- URL absolue http(s).
CREATE MACRO est_url(u) AS U IS NULL OR regexp_full_match(U, 'https?://\S+');

-- Deux périodes [debut, fin] se chevauchent (fin NULL = en cours).
-- Remplace l'opérateur && des daterange.
CREATE MACRO se_chevauchent(debut_a, fin_a, debut_b, fin_b) AS
  DEBUT_A <= coalesce(FIN_B, DATE '9999-12-31') AND DEBUT_B <= coalesce(FIN_A, DATE '9999-12-31');

-- Une période [debut, fin] contient la date d. Remplace plage @> d.
-- Requête : WHERE organe_id = X AND en_cours_le(date_debut, date_fin, D).
CREATE MACRO en_cours_le(debut, fin, d) AS
  (DEBUT IS NULL OR DEBUT <= D) AND (FIN IS NULL OR D <= FIN);

-- =====================================================================
-- VOCABULAIRES FERMÉS (ENUM)
-- Un ENUM est stocké comme un entier (1 octet jusqu'à 255 valeurs).
-- Récapitulatif d'usage : ../ENUMS_V3.md.
-- =====================================================================

-- Avancement d'un lot d'import.
CREATE TYPE statut_import AS ENUM ('en_cours', 'termine', 'echoue');

-- =====================================================================
-- SOURCES ET TRAÇABILITÉ DES IMPORTS
-- =====================================================================

-- Rôle : sources de données : origine d'un lot d'import, d'un identifiant
-- ou d'une coordonnée de personne. Table plutôt qu'ENUM : chaque source
-- porte sa licence, la mention d'attribution exigée et le format de ses
-- identifiants. Référentiel rempli ici même (la base est recréée à chaque
-- passage) : une nouvelle source = une ligne ci-dessous. Pas de import_id :
-- imports référence cette table.
CREATE TABLE SOURCES (
  CODE               VARCHAR PRIMARY KEY CHECK (regexp_full_match(CODE, '[a-z][a-z0-9_]*'))  -- ex. 'assemblee', 'hatvp'
  , LIBELLE            VARCHAR NOT NULL CHECK (non_vide(LIBELLE))       -- ex. 'Assemblée nationale (open data)'
  , URL                VARCHAR CHECK (est_url(URL))                     -- ex. 'https://data.assemblee-nationale.fr'
  , LICENCE            VARCHAR NOT NULL CHECK (non_vide(LICENCE))       -- ex. 'Licence Ouverte 2.0 (Etalab)'
  , ATTRIBUTION        VARCHAR CHECK (non_vide(ATTRIBUTION))            -- mention à afficher, ex. 'Source : Assemblée nationale'
  , FORMAT_IDENTIFIANT VARCHAR CHECK (non_vide(FORMAT_IDENTIFIANT))     -- expression régulière d'un identifiant de personne, ex. 'PA[0-9]+' ; NULL = la source n'en fournit pas
  , CREATED_AT         TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , UPDATED_AT         TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , CHECK (UPDATED_AT >= CREATED_AT)
  -- Identifiant au format de sa source : macro identifiants_hors_format().
);
COMMENT ON TABLE SOURCES IS 'Sources de données : licence, attribution, format des identifiants.';

INSERT INTO SOURCES (CODE, LIBELLE, URL, LICENCE, ATTRIBUTION, FORMAT_IDENTIFIANT) VALUES
  ('assemblee', 'Assemblée nationale (open data)', 'https://data.assemblee-nationale.fr'
   , 'Licence Ouverte 2.0 (Etalab)', 'Source : Assemblée nationale', 'PA[0-9]+')
  , ('senat', 'Sénat (open data)', 'https://data.senat.fr'
   , 'Licence Ouverte 2.0 (Etalab)', 'Source : Sénat', '[0-9]+[A-Z]')
  -- Identifiant : nom de la page nominative, ex. 'loisier-anne-catherine',
  -- 'beaudouin-hubiere-sophie-12855', 'martin-(gironde)-alexandra-26044',
  -- 'echaniz-iñaki-24343' (minuscules accentuées possibles : \p{Ll}).
  , ('hatvp', 'Haute Autorité pour la transparence de la vie publique', 'https://www.hatvp.fr/open-data/'
   , 'Licence Ouverte 2.0 (Etalab)', 'Source : HATVP', '[\p{Ll}0-9()]+(-[\p{Ll}0-9()]+)*')
  , ('wikidata', 'Wikidata', 'https://www.wikidata.org'
   , 'CC0 1.0', NULL, 'Q[0-9]+');

CREATE SEQUENCE IMPORTS_ID_SEQ START 1;

-- Rôle : un lot d'import (un passage du chargeur sur un jeu de données).
-- Chaque ligne du modèle garde dans import_id le dernier lot qui l'a
-- réellement modifiée : on sait d'où vient une valeur et quand elle a changé.
CREATE TABLE IMPORTS (
  ID                  INTEGER PRIMARY KEY DEFAULT nextval('imports_id_seq')
  , SOURCE_NAME              VARCHAR NOT NULL REFERENCES SOURCES (CODE)  -- ex. 'assemblee', 'hatvp'
  , JEU_DE_DONNEES      VARCHAR NOT NULL CHECK (non_vide(JEU_DE_DONNEES))  -- ex. 'amendements', 'scrutins'
  , STATUT              statut_import NOT NULL       -- valeurs : en_cours | termine | echoue
  , DEBUT               TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , FIN                 TIMESTAMPTZ                  -- NULL tant que le lot tourne
  , NB_LIGNES_ECRITES   INTEGER CHECK (NB_LIGNES_ECRITES >= 0)  -- lignes insérées ou réellement modifiées, ex. 12408
  , VERSION_CHARGEUR    VARCHAR CHECK (non_vide(VERSION_CHARGEUR))  -- version du code d'import, ex. un hash git
  , CREATED_AT          TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , UPDATED_AT          TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  -- Impact : un lot terminé ou échoué a une date de fin, postérieure au début.
  , CHECK ((STATUT = 'en_cours') = (FIN IS NULL))
  , CHECK (FIN >= DEBUT)
  , CHECK (UPDATED_AT >= CREATED_AT)
);
COMMENT ON TABLE IMPORTS IS 'Lot d''import : un passage du chargeur sur un jeu de données.';
