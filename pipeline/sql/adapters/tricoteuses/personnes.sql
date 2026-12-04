-- =====================================================================
-- Adaptateur canutes : personnes et leurs identifiants (#148)
--
-- Remplit personnes et personne_identifiants du modèle DATA_MODEL_LOT1.sql,
-- qui doit être chargé avant :
--   duckdb base.duckdb -c ".read DATA_MODEL_LOT1.sql" -c ".read personnes.sql"
--
-- Même logique que l'adaptateur CLAIR : le JSON n'est lu que dans
-- src_acteurs. Une ligne qui ne respecte pas le modèle fait échouer le
-- chargement.
--
-- CHOIX :
--   - toutes les personnes de l'archive, pas seulement la 17e : un
--     amendement peut avoir un ancien député en cosignataire ;
--   - id = numéro dans l'ordre des slugs, comme chez Régis.
-- =====================================================================


-- 1. TRAÇABILITÉ : un lot d'import, fermé à la fin du fichier.

INSERT INTO imports (source, jeu_de_donnees, statut, version_chargeur)
VALUES ('assemblee', 'canutes_personnes', 'en_cours', 'personnes.sql');

-- OR REPLACE : organes.sql crée la même table temporaire dans la même session.
CREATE OR REPLACE TEMP TABLE id_import AS
  SELECT max(id) AS id FROM imports WHERE jeu_de_donnees = 'canutes_personnes';


-- 2. SOURCE

CREATE TEMP TABLE src_acteurs AS
SELECT
  uid,
  slug,  -- colonne de canutes, pas dans le JSON
  json_extract_string(data, '$.etatCivil.ident.civ') AS civ,
  json_extract_string(data, '$.etatCivil.ident.nom') AS nom,
  json_extract_string(data, '$.etatCivil.ident.prenom') AS prenom,
  CAST(json_extract_string(data, '$.etatCivil.infoNaissance.dateNais') AS DATE) AS date_naissance,
  json_extract_string(data, '$.etatCivil.infoNaissance.villeNais') AS ville_naissance,
  json_extract_string(data, '$.etatCivil.infoNaissance.depNais') AS departement_naissance,
  CAST(json_extract_string(data, '$.etatCivil.dateDeces') AS DATE) AS date_deces,
  json_extract_string(data, '$.profession.libelleCourant') AS profession,
  json_extract_string(data, '$.uriHatvp') AS uri_hatvp,
  md5(data) AS source_hash
FROM assemblee.acteurs;


-- 3. PERSONNES

-- personnes n'a pas de colonne uid, or il faut savoir quel id correspond à
-- quel 'PA...' (identifiants, puis amendements). On prépare donc les lignes
-- dans pers, qui garde l'uid.
-- slug : le modèle l'exige unique, mais canutes a 3 homonymes (deux
-- 'jean-besson'...). Pour eux seuls, on ajoute le numéro de l'uid ('jean-besson-494').
-- CHOIX : pas de photo_url. canutes ne donne qu'un chemin interne
-- ('/data/photos_deputes_17/...'), que le modèle refuse car ce n'est pas une URL.
CREATE TEMP TABLE pers AS
WITH nettoye AS (
  SELECT
    uid,
    CASE WHEN count(*) OVER (PARTITION BY slug) > 1
         THEN slug || '-' || replace(uid, 'PA', '')
         ELSE slug END AS slug,
    trim(nom) AS nom,
    trim(prenom) AS prenom,
    -- canutes écrit 'M.' / 'Mme', le modèle attend 'm' / 'mme'.
    CASE civ WHEN 'M.' THEN 'm' WHEN 'Mme' THEN 'mme' END AS civilite,
    date_naissance,
    -- Ville et département arrivent séparés : 'Ville (Département)', ou la ville seule.
    CASE WHEN nullif(trim(departement_naissance), '') IS NULL THEN nullif(trim(ville_naissance), '')
         ELSE trim(ville_naissance) || ' (' || trim(departement_naissance) || ')' END AS lieu_naissance,
    date_deces,
    nullif(trim(profession), '') AS profession,
    source_hash
  FROM src_acteurs
)
SELECT row_number() OVER (ORDER BY slug) AS id, * FROM nettoye;

INSERT INTO personnes (id, slug, nom, prenom, civilite, date_naissance, lieu_naissance, date_deces,
                       profession, import_id, source_hash)
SELECT id, slug, nom, prenom, civilite, date_naissance, lieu_naissance, date_deces,
       profession, (SELECT id FROM id_import), source_hash
FROM pers;

-- uid -> id, aussi utile pour les amendements (#60).
CREATE TEMP TABLE id_personnes AS SELECT uid, id FROM pers;


-- 4. IDENTIFIANTS

-- C'est ici que vit l'uid AN, puisque personnes n'en a pas. Comme côté
-- CLAIR : 'assemblee' (le PA...) et 'hatvp' (fin du lien de la fiche).
-- Un identifiant en double garde la première personne.
INSERT INTO personne_identifiants (personne_id, source, valeur, import_id)
SELECT min(personne_id), source, valeur, (SELECT id FROM id_import)
FROM (
  SELECT x.id AS personne_id, 'assemblee' AS source, a.uid AS valeur
  FROM src_acteurs a JOIN id_personnes x ON x.uid = a.uid
  UNION ALL
  SELECT x.id, 'hatvp', regexp_extract(a.uri_hatvp, 'pages_nominatives/([^/?#]+)', 1)
  FROM src_acteurs a JOIN id_personnes x ON x.uid = a.uid
  WHERE a.uri_hatvp IS NOT NULL
)
WHERE nullif(valeur, '') IS NOT NULL
GROUP BY source, valeur;


-- 5. FIN : on ferme le lot d'import.

UPDATE imports
SET statut = 'termine',
    fin = current_timestamp,
    updated_at = current_timestamp,
    nb_lignes_ecrites = (SELECT count(*) FROM personnes) + (SELECT count(*) FROM personne_identifiants)
WHERE id = (SELECT id FROM id_import);
