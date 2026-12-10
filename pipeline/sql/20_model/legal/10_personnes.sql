-- =====================================================================
-- BLOC PERSONNES
-- Identité, formations, activités, identifiants et coordonnées des personnes,
-- avec leurs vocabulaires, macros de format et le contrôle
-- identifiants_hors_format().
-- Dépend de : LakeMaintenance.
-- =====================================================================

-- Civilité publiée par la source (AN : civ ; Sénat : quacod, « Mlle » = mme).
CREATE TYPE civilite AS ENUM ('m', 'mme');

-- Genre déclaré publiquement par la personne. Jamais déduit du prénom ni de
-- la civilité : NULL tant qu'aucune déclaration n'est connue.
CREATE TYPE genre AS ENUM ('femme', 'homme', 'non_binaire');

-- Niveau du diplôme le plus élevé d'une formation.
CREATE TYPE niveau_formation AS ENUM (
  'sans_diplome', 'secondaire', 'bac', 'bac_2', 'licence', 'master', 'doctorat', 'grande_ecole');

-- Type de coordonnée publique. Union des types AN (adresses de type
-- AdresseMail, AdresseTelephonique, AdresseSiteWeb) et Sénat (sens_typurl).
-- Adresses postales hors modèle. Format : macro coordonnee_valide() ; URL
-- d'un identifiant de réseau : macro url_coordonnee().
CREATE TYPE type_coordonnee AS ENUM (
  'email', 'telephone', 'telecopie', 'site', 'blog', 'page_institutionnelle'
  , 'x', 'facebook', 'instagram', 'linkedin', 'bluesky', 'threads', 'tiktok', 'youtube', 'tumblr'
  , 'mediapart', 'huffpost');

-- Coordonnée au format de son type (CASE exhaustif). Réseaux : identifiant
-- ('@mariedupont', 'mariedupont') ou URL, sans espace.
CREATE MACRO coordonnee_valide(TYPE_COORDONNEE, v) AS CASE
  WHEN TYPE_COORDONNEE = 'email' THEN regexp_full_match(V, '[^@\s]+@[^@\s]+\.[^@\s]+')
  WHEN TYPE_COORDONNEE IN ('telephone', 'telecopie') THEN regexp_full_match(V, '\+?[0-9][0-9 .()-]{5,}')
  WHEN TYPE_COORDONNEE IN ('site', 'blog', 'page_institutionnelle', 'mediapart', 'huffpost') THEN regexp_full_match(V, 'https?://\S+')
  WHEN TYPE_COORDONNEE IN ('x', 'facebook', 'instagram', 'linkedin', 'bluesky', 'threads', 'tiktok', 'youtube', 'tumblr')
    THEN regexp_full_match(V, '\S+')
  ELSE FALSE END;

-- URL d'une coordonnée : la valeur si c'est déjà une URL, sinon le modèle
-- du réseau. NULL = pas de modèle connu.
CREATE MACRO url_coordonnee(TYPE_COORDONNEE, v) AS CASE
  WHEN regexp_matches(V, '^https?://') THEN V
  WHEN TYPE_COORDONNEE = 'email' THEN 'mailto:' || V
  WHEN TYPE_COORDONNEE IN ('telephone', 'telecopie') THEN 'tel:' || replace(V, ' ', '')
  WHEN TYPE_COORDONNEE = 'x' THEN 'https://x.com/' || ltrim(V, '@')
  WHEN TYPE_COORDONNEE = 'facebook' THEN 'https://www.facebook.com/' || ltrim(V, '@')
  WHEN TYPE_COORDONNEE = 'instagram' THEN 'https://www.instagram.com/' || ltrim(V, '@')
  WHEN TYPE_COORDONNEE = 'linkedin' THEN 'https://www.linkedin.com/in/' || ltrim(V, '@')
  WHEN TYPE_COORDONNEE = 'bluesky' THEN 'https://bsky.app/profile/' || ltrim(V, '@')
  WHEN TYPE_COORDONNEE = 'threads' THEN 'https://www.threads.net/@' || ltrim(V, '@')
  WHEN TYPE_COORDONNEE = 'tiktok' THEN 'https://www.tiktok.com/@' || ltrim(V, '@')
  WHEN TYPE_COORDONNEE = 'youtube' THEN 'https://www.youtube.com/@' || ltrim(V, '@')
END;

-- =====================================================================
-- PERSONNES
-- =====================================================================

CREATE SEQUENCE PERSONNES_ID_SEQ START 1;

-- Rôle : identité d'une personne. Une même personne peut être députée,
-- puis sénatrice, puis ministre : les fonctions vivent dans mandats.
CREATE TABLE PERSONNES (
  ID             INTEGER PRIMARY KEY DEFAULT nextval('personnes_id_seq')
  , SLUG           VARCHAR NOT NULL UNIQUE CHECK (regexp_full_match(SLUG, '[a-z0-9]+(-[a-z0-9]+)*'))  -- ex. 'marie-dupont'
  , NOM                  VARCHAR NOT NULL CHECK (non_vide(NOM))     -- nom d'usage, ex. 'Dupont'
  , NOM_NAISSANCE        VARCHAR CHECK (non_vide(NOM_NAISSANCE))    -- si différent du nom d'usage, ex. 'Martin' (rapprochement HATVP, Wikidata)
  , PRENOM               VARCHAR NOT NULL CHECK (non_vide(PRENOM))  -- ex. 'Marie'
  , CIVILITE             civilite                   -- valeurs : m | mme ; telle que publiée par la source
  , GENRE                genre                      -- valeurs : femme | homme | non_binaire ; déclaré par la personne, jamais déduit
  , DATE_NAISSANCE       DATE CHECK (DATE_NAISSANCE >= DATE '1850-01-01')
  , LIEU_NAISSANCE       VARCHAR CHECK (non_vide(LIEU_NAISSANCE))   -- ex. 'Lyon (Rhône)'
  , CODE_INSEE_NAISSANCE VARCHAR CHECK (regexp_full_match(CODE_INSEE_NAISSANCE, '[0-9][0-9AB][0-9]{3}'))  -- commune de naissance, ex. '69123', '2A004'
  , DATE_DECES           DATE
  , PROFESSION           VARCHAR CHECK (non_vide(PROFESSION))       -- ex. 'Avocate' ; l'historique est dans personne_activites
  , PHOTO_URL            VARCHAR CHECK (est_url(PHOTO_URL))
  , CREATED_AT           TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , UPDATED_AT           TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , IMPORT_ID            INTEGER REFERENCES IMPORTS (ID)
  , SOURCE_HASH          VARCHAR CHECK (est_md5(SOURCE_HASH))
  , CHECK (NOM_NAISSANCE != NOM)
  , CHECK (DATE_DECES >= DATE_NAISSANCE)
  , CHECK (UPDATED_AT >= CREATED_AT)
);
COMMENT ON TABLE PERSONNES IS 'Identité d''une personne ; ses fonctions sont dans mandats.';

-- Rôle : formations d'une personne (diplômes, établissements). Plusieurs
-- lignes par personne ; l'établissement le plus récent est celui de la
-- formation à la plus grande annee_fin.
CREATE TABLE PERSONNE_FORMATIONS (
  PERSONNE_ID   INTEGER NOT NULL REFERENCES PERSONNES (ID)
  , RANG          SMALLINT NOT NULL CHECK (RANG >= 1)  -- ordre des formations de la personne, 1 = la plus ancienne
  , ETABLISSEMENT VARCHAR CHECK (non_vide(ETABLISSEMENT))  -- ex. 'Sciences Po Paris', 'Université de Lyon'
  , DIPLOME       VARCHAR CHECK (non_vide(DIPLOME))        -- ex. 'Master de droit public'
  , NIVEAU        niveau_formation                   -- valeurs : sans_diplome | secondaire | bac | bac_2 | licence | master | doctorat | grande_ecole
  , ANNEE_DEBUT   SMALLINT CHECK (ANNEE_DEBUT BETWEEN 1850 AND 2200)
  , ANNEE_FIN     SMALLINT CHECK (ANNEE_FIN BETWEEN 1850 AND 2200)  -- année d'obtention ou de sortie
  , SOURCE_NAME        VARCHAR REFERENCES SOURCES (CODE)  -- ex. 'hatvp', 'wikidata'
  , CREATED_AT    TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , UPDATED_AT    TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , IMPORT_ID     INTEGER REFERENCES IMPORTS (ID)
  -- Impact : une formation dit au moins où, quoi ou à quel niveau.
  , CHECK (ETABLISSEMENT IS NOT NULL OR DIPLOME IS NOT NULL OR NIVEAU IS NOT NULL)
  , CHECK (ANNEE_FIN >= ANNEE_DEBUT)
  , CHECK (UPDATED_AT >= CREATED_AT)
  , PRIMARY KEY (PERSONNE_ID, RANG)
);
COMMENT ON TABLE PERSONNE_FORMATIONS IS 'Formations d''une personne : établissement, diplôme, niveau.';

-- Rôle : activités professionnelles d'une personne (avant, pendant ou après
-- ses mandats). Avant / après se déduit des dates, comparées à mandats.
-- Les employeurs ne sont pas des organes : SIREN pour les rapprocher plus
-- tard du répertoire des représentants d'intérêts (HATVP).
CREATE TABLE PERSONNE_ACTIVITES (
  PERSONNE_ID     INTEGER NOT NULL REFERENCES PERSONNES (ID)
  , RANG            SMALLINT NOT NULL CHECK (RANG >= 1)  -- ordre des activités de la personne
  , EMPLOYEUR       VARCHAR CHECK (non_vide(EMPLOYEUR))  -- ex. 'Cabinet Dupont & associés'
  , EMPLOYEUR_SIREN VARCHAR CHECK (regexp_full_match(EMPLOYEUR_SIREN, '[0-9]{9}'))
  , POSTE           VARCHAR CHECK (non_vide(POSTE))      -- ex. 'Avocate associée'
  , DATE_DEBUT      DATE
  , DATE_FIN        DATE                             -- NULL = en cours ou inconnue
  , SOURCE_NAME          VARCHAR REFERENCES SOURCES (CODE)  -- ex. 'hatvp'
  , CREATED_AT      TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , UPDATED_AT      TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , IMPORT_ID       INTEGER REFERENCES IMPORTS (ID)
  , CHECK (EMPLOYEUR IS NOT NULL OR POSTE IS NOT NULL)
  , CHECK (DATE_FIN >= DATE_DEBUT)
  , CHECK (UPDATED_AT >= CREATED_AT)
  , PRIMARY KEY (PERSONNE_ID, RANG)
);
COMMENT ON TABLE PERSONNE_ACTIVITES IS 'Activités professionnelles d''une personne, datées.';

-- Rôle : identifiants de la personne dans chaque source.
CREATE TABLE PERSONNE_IDENTIFIANTS (
  PERSONNE_ID INTEGER NOT NULL REFERENCES PERSONNES (ID)
  , SOURCE_NAME      VARCHAR NOT NULL REFERENCES SOURCES (CODE)  -- ex. 'assemblee', 'senat', 'hatvp', 'wikidata'
  , VALEUR      VARCHAR NOT NULL CHECK (non_vide(VALEUR))  -- ex. 'PA793246' (AN), '11069T' (Sénat), 'loisier-anne-catherine' (HATVP), 'Q3292150' (Wikidata)
  , CREATED_AT  TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , UPDATED_AT  TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , IMPORT_ID   INTEGER REFERENCES IMPORTS (ID)
  , CHECK (UPDATED_AT >= CREATED_AT)
  -- Impact : un identifiant source désigne une seule personne.
  , PRIMARY KEY (SOURCE_NAME, VALEUR)
  -- Format de l'identifiant = sources.format_identifiant (un CHECK ne lit
  -- pas une autre table) : macro identifiants_hors_format().
);
COMMENT ON TABLE PERSONNE_IDENTIFIANTS IS 'Identifiants d''une personne dans chaque source (AN, Sénat, HATVP, Wikidata).';

-- Rôle : coordonnées publiques d'une personne (courriel, téléphone, site,
-- réseaux), avec leur période de validité. Un nouveau réseau = une valeur
-- de type_coordonnee et une règle dans coordonnee_valide().
CREATE TABLE PERSONNE_COORDONNEES (
  PERSONNE_ID INTEGER NOT NULL REFERENCES PERSONNES (ID)
  , COORDONNEE_TYPE        type_coordonnee NOT NULL             -- valeurs : voir le type type_coordonnee, ex. 'email', 'x', 'bluesky'
  , VALEUR      VARCHAR NOT NULL CHECK (non_vide(VALEUR))  -- ex. 'marie.dupont@assemblee-nationale.fr', '@mariedupont'
  , SOURCE_NAME      VARCHAR REFERENCES SOURCES (CODE)    -- ex. 'assemblee'
  , DATE_DEBUT  DATE
  , DATE_FIN    DATE
  , CREATED_AT  TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , UPDATED_AT  TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , IMPORT_ID   INTEGER REFERENCES IMPORTS (ID)
  -- Impact : chaque valeur a la forme de son type (courriel, téléphone, URL...) ;
  -- un type sans règle dans coordonnee_valide() est refusé.
  , CHECK (coordonnee_valide(COORDONNEE_TYPE, VALEUR))
  , CHECK (DATE_FIN >= DATE_DEBUT)
  , CHECK (UPDATED_AT >= CREATED_AT)
  , PRIMARY KEY (PERSONNE_ID, COORDONNEE_TYPE, VALEUR)
);
COMMENT ON TABLE PERSONNE_COORDONNEES IS 'Coordonnées publiques d''une personne, avec période de validité.';

-- Identifiant hors du format de sa source (sources.format_identifiant) ;
-- une source sans format ne peut pas fournir d'identifiant.
CREATE MACRO identifiants_hors_format() AS TABLE
  SELECT
IDENT.PERSONNE_ID
, IDENT.SOURCE_NAME
, IDENT.VALEUR
  FROM PERSONNE_IDENTIFIANTS AS IDENT INNER JOIN SOURCES AS SRC
ON IDENT.SOURCE_NAME = SRC.CODE
  WHERE SRC.FORMAT_IDENTIFIANT IS NULL OR NOT regexp_full_match(IDENT.VALEUR, SRC.FORMAT_IDENTIFIANT);
