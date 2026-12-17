-- =====================================================================
-- 0. IDENTIFIANTS PUBLIÉS : un `id` reste le même d'un chargement à l'autre
-- =====================================================================

-- Pour chaque table à identifiant : lecture des couples (clé source, id) déjà
-- publiés dans lake.dw_<source> (table vide au premier chargement), puis avance de
-- la séquence du modèle jusqu'au plus grand id publié. L'adaptateur écrit
-- ensuite coalesce(id publié, nextval(...)) : nextval n'est appelé que pour les
-- nouvelles lignes. La séquence est avancée en consommant ses valeurs, car
-- DuckDB refuse de la recréer (le DEFAULT de la colonne en dépend).
CREATE TEMP MACRO REQUETE_PUBLIEE(t, colonnes, vide) AS (
  SELECT if(count(1) > 0, 'SELECT ' || COLONNES || ' FROM lake.dw_{source}.' || T, 'SELECT ' || VIDE || ' LIMIT 0') AS REQUETE_SQL
  FROM duckdb_tables()
  WHERE DATABASE_NAME = 'lake' AND SCHEMA_NAME = 'dw_{source}' AND lower(TABLE_NAME) = T);

SET VARIABLE REQUETE = REQUETE_PUBLIEE('imports', 'id, source_name, jeu_de_donnees'
  , 'NULL::INTEGER AS id, NULL::VARCHAR AS source_name, NULL::VARCHAR AS jeu_de_donnees');
CREATE TEMP TABLE PUBLIE_IMPORTS AS FROM query(getvariable('requete'));
SET VARIABLE ID_MAX = (SELECT coalesce(max(ID), 0) AS ID_MAX FROM PUBLIE_IMPORTS);
SELECT count(nextval('imports_id_seq')) AS NB_IDS FROM range(getvariable('id_max'));

SET VARIABLE REQUETE = REQUETE_PUBLIEE('periodes_legislatives', 'id, chambre, numero'
  , 'NULL::INTEGER AS id, NULL::VARCHAR AS chambre, NULL::SMALLINT AS numero');
CREATE TEMP TABLE PUBLIE_PERIODES_LEGISLATIVES AS FROM query(getvariable('requete'));
SET VARIABLE ID_MAX = (SELECT coalesce(max(ID), 0) AS ID_MAX FROM PUBLIE_PERIODES_LEGISLATIVES);
SELECT count(nextval('periodes_legislatives_id_seq')) AS NB_IDS FROM range(getvariable('id_max'));

SET VARIABLE REQUETE = REQUETE_PUBLIEE('organes', 'id, code_organe'
  , 'NULL::INTEGER AS id, NULL::VARCHAR AS code_organe');
CREATE TEMP TABLE PUBLIE_ORGANES AS FROM query(getvariable('requete'));
SET VARIABLE ID_MAX = (SELECT coalesce(max(ID), 0) AS ID_MAX FROM PUBLIE_ORGANES);
SELECT count(nextval('organes_id_seq')) AS NB_IDS FROM range(getvariable('id_max'));

SET VARIABLE REQUETE = REQUETE_PUBLIEE('circonscriptions', 'id, code'
  , 'NULL::INTEGER AS id, NULL::VARCHAR AS code');
CREATE TEMP TABLE PUBLIE_CIRCONSCRIPTIONS AS FROM query(getvariable('requete'));
SET VARIABLE ID_MAX = (SELECT coalesce(max(ID), 0) AS ID_MAX FROM PUBLIE_CIRCONSCRIPTIONS);
SELECT count(nextval('circonscriptions_id_seq')) AS NB_IDS FROM range(getvariable('id_max'));

SET VARIABLE REQUETE = REQUETE_PUBLIEE('personnes', 'id, slug'
  , 'NULL::INTEGER AS id, NULL::VARCHAR AS slug');
CREATE TEMP TABLE PUBLIE_PERSONNES AS FROM query(getvariable('requete'));
SET VARIABLE ID_MAX = (SELECT coalesce(max(ID), 0) AS ID_MAX FROM PUBLIE_PERSONNES);
SELECT count(nextval('personnes_id_seq')) AS NB_IDS FROM range(getvariable('id_max'));

SET VARIABLE REQUETE = REQUETE_PUBLIEE('dossiers', 'id, code_dossier'
  , 'NULL::INTEGER AS id, NULL::VARCHAR AS code_dossier');
CREATE TEMP TABLE PUBLIE_DOSSIERS AS FROM query(getvariable('requete'));
SET VARIABLE ID_MAX = (SELECT coalesce(max(ID), 0) AS ID_MAX FROM PUBLIE_DOSSIERS);
SELECT count(nextval('dossiers_id_seq')) AS NB_IDS FROM range(getvariable('id_max'));

SET VARIABLE REQUETE = REQUETE_PUBLIEE('textes', 'id, code_texte'
  , 'NULL::INTEGER AS id, NULL::VARCHAR AS code_texte');
CREATE TEMP TABLE PUBLIE_TEXTES AS FROM query(getvariable('requete'));
SET VARIABLE ID_MAX = (SELECT coalesce(max(ID), 0) AS ID_MAX FROM PUBLIE_TEXTES);
SELECT count(nextval('textes_id_seq')) AS NB_IDS FROM range(getvariable('id_max'));

SET VARIABLE REQUETE = REQUETE_PUBLIEE('articles', 'id, texte_id, numero, libelle'
  , 'NULL::INTEGER AS id, NULL::INTEGER AS texte_id, NULL::VARCHAR AS numero, NULL::VARCHAR AS libelle');
CREATE TEMP TABLE PUBLIE_ARTICLES AS FROM query(getvariable('requete'));
SET VARIABLE ID_MAX = (SELECT coalesce(max(ID), 0) AS ID_MAX FROM PUBLIE_ARTICLES);
SELECT count(nextval('articles_id_seq')) AS NB_IDS FROM range(getvariable('id_max'));

SET VARIABLE REQUETE = REQUETE_PUBLIEE('amendements', 'id, code_amendement'
  , 'NULL::INTEGER AS id, NULL::VARCHAR AS code_amendement');
CREATE TEMP TABLE PUBLIE_AMENDEMENTS AS FROM query(getvariable('requete'));
SET VARIABLE ID_MAX = (SELECT coalesce(max(ID), 0) AS ID_MAX FROM PUBLIE_AMENDEMENTS);
SELECT count(nextval('amendements_id_seq')) AS NB_IDS FROM range(getvariable('id_max'));

SET VARIABLE REQUETE = REQUETE_PUBLIEE('mandats', 'id, personne_id, organe_id, qualite, date_debut'
  , 'NULL::INTEGER AS id, NULL::INTEGER AS personne_id, NULL::INTEGER AS organe_id, NULL::VARCHAR AS qualite, NULL::DATE AS date_debut');
CREATE TEMP TABLE PUBLIE_MANDATS AS FROM query(getvariable('requete'));
SET VARIABLE ID_MAX = (SELECT coalesce(max(ID), 0) AS ID_MAX FROM PUBLIE_MANDATS);
SELECT count(nextval('mandats_id_seq')) AS NB_IDS FROM range(getvariable('id_max'));

SET VARIABLE REQUETE = REQUETE_PUBLIEE('reunions', 'id, code_reunion'
  , 'NULL::INTEGER AS id, NULL::VARCHAR AS code_reunion');
CREATE TEMP TABLE PUBLIE_REUNIONS AS FROM query(getvariable('requete'));
SET VARIABLE ID_MAX = (SELECT coalesce(max(ID), 0) AS ID_MAX FROM PUBLIE_REUNIONS);
SELECT count(nextval('reunions_id_seq')) AS NB_IDS FROM range(getvariable('id_max'));

SET VARIABLE REQUETE = REQUETE_PUBLIEE('scrutins', 'id, code_scrutin'
  , 'NULL::INTEGER AS id, NULL::VARCHAR AS code_scrutin');
CREATE TEMP TABLE PUBLIE_SCRUTINS AS FROM query(getvariable('requete'));
SET VARIABLE ID_MAX = (SELECT coalesce(max(ID), 0) AS ID_MAX FROM PUBLIE_SCRUTINS);
SELECT count(nextval('scrutins_id_seq')) AS NB_IDS FROM range(getvariable('id_max'));

SET VARIABLE REQUETE = REQUETE_PUBLIEE('interventions', 'id, code_intervention'
  , 'NULL::INTEGER AS id, NULL::VARCHAR AS code_intervention');
CREATE TEMP TABLE PUBLIE_INTERVENTIONS AS FROM query(getvariable('requete'));
SET VARIABLE ID_MAX = (SELECT coalesce(max(ID), 0) AS ID_MAX FROM PUBLIE_INTERVENTIONS);
SELECT count(nextval('interventions_id_seq')) AS NB_IDS FROM range(getvariable('id_max'));
