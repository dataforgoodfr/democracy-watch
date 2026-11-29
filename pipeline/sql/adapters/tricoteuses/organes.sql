-- =====================================================================
-- Adaptateur canutes : organes et groupes politiques (#148)
--
-- Remplit organes et groupes_politiques du modèle DATA_MODEL_LOT1.sql,
-- qui doit être chargé avant :
--   duckdb base.duckdb -c ".read DATA_MODEL_LOT1.sql" -c ".read organes.sql"
--
-- Même logique que l'adaptateur CLAIR : le JSON n'est lu que dans
-- src_organes, puis on insère les parents avant les enfants. Une ligne qui
-- ne respecte pas le modèle fait échouer le chargement.
--
-- CHOIX :
--   - tous les organes de l'archive, pas seulement la 17e : un amendement
--     de la 17e peut citer un ancien organe, et la clé étrangère casserait ;
--   - id = numéro dans l'ordre des uid, comme chez Régis ;
--   - parent_id pas rempli (pareil côté CLAIR).
-- =====================================================================


-- 1. TRAÇABILITÉ : un lot d'import, fermé à la fin du fichier.

INSERT INTO imports (source, jeu_de_donnees, statut, version_chargeur)
VALUES ('assemblee', 'canutes_organes', 'en_cours', 'organes.sql');

-- OR REPLACE : personnes.sql crée la même table temporaire dans la même session.
CREATE OR REPLACE TEMP TABLE id_import AS
  SELECT max(id) AS id FROM imports WHERE jeu_de_donnees = 'canutes_organes';


-- 2. SOURCE

-- canutes range les circonscriptions avec les organes (6 555 lignes), mais
-- le modèle les met dans une autre table, hors périmètre : on les écarte.
CREATE TEMP TABLE src_organes AS
SELECT
  uid,
  json_extract_string(data, '$.codeType') AS type,
  json_extract_string(data, '$.libelle') AS nom,
  -- Deux champs proches : libelleAbrege est lisible ('RN', 'Affaires
  -- sociales'), libelleAbrev est un code interne ('CION-SOC', '284').
  json_extract_string(data, '$.libelleAbrege') AS nom_court,
  CAST(json_extract_string(data, '$.viMoDe.dateDebut') AS DATE) AS date_debut,
  CAST(json_extract_string(data, '$.viMoDe.dateFin') AS DATE) AS date_fin,
  json_extract_string(data, '$.couleurAssociee') AS couleur,
  md5(data) AS source_hash
FROM assemblee.organes
WHERE json_extract_string(data, '$.codeType') <> 'CIRCONSCRIPTION';


-- 3. ORGANES

-- Le modèle exige une chambre, mais canutes ne la donne pas. Et les données
-- de l'AN contiennent aussi des organes du Sénat (COMSENAT...) et hors
-- Parlement (ministères...). On la déduit donc du type, avec les macros du
-- modèle : NULL hors Parlement, 'senat' pour les types du Sénat (le modèle
-- refuse sinon), 'assemblee' pour le reste.
-- nom_court : 439 organes ont un nom court identique au nom. On le garde
-- quand même, comme chez Régis, pour qu'il ne soit jamais vide.
INSERT INTO organes (id, uid, type, chambre, nom, nom_court, date_debut, date_fin, import_id, source_hash)
SELECT
  row_number() OVER (ORDER BY uid),
  uid,
  type,
  CASE
    WHEN famille_du_type(type) IN ('gouvernement', 'juridiction', 'externe') THEN NULL
    ELSE coalesce(chambre_du_type(type), 'assemblee')
  END,
  nom,
  nom_court,
  date_debut,
  date_fin,
  (SELECT id FROM id_import),
  source_hash
FROM src_organes;

-- uid -> id, aussi utile pour les amendements (#60).
CREATE TEMP TABLE id_organes AS SELECT uid, id, type FROM organes;


-- 4. GROUPES POLITIQUES (sous-table d'organes, même id)

-- CHOIX : position_politique vide. Le modèle attend une position
-- gauche-droite, alors que canutes donne Majoritaire / Minoritaire /
-- Opposition (la place face au Gouvernement) : ce n'est pas la même info.
INSERT INTO groupes_politiques (organe_id, type, couleur, import_id)
SELECT o.id, o.type, s.couleur, (SELECT id FROM id_import)
FROM src_organes s
JOIN id_organes o ON o.uid = s.uid
WHERE o.type IN ('GP', 'GROUPESENAT');


-- 5. FIN : on ferme le lot d'import.

UPDATE imports
SET statut = 'termine',
    fin = current_timestamp,
    updated_at = current_timestamp,
    nb_lignes_ecrites = (SELECT count(*) FROM organes) + (SELECT count(*) FROM groupes_politiques)
WHERE id = (SELECT id FROM id_import);
