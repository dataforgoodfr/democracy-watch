-- =====================================================================
-- BLOC LAKEMAINTENANCE — CONTRÔLES TRANSVERSES
-- Défini après tous les blocs dont il dépend : vocabulaires_incomplets()
-- lit les ENUM d'Organes et de Legislatif ; controles() lit les macros de
-- contrôle de tous les blocs.
-- =====================================================================

-- =====================================================================
-- MACROS DE CONTRÔLE
-- Règles que DuckDB ne vérifie pas à l'insertion (portent sur plusieurs
-- lignes ou plusieurs tables). Chaque macro renvoie les lignes en anomalie ;
-- controles() les résume. Usage en étape 7 :
--   SELECT error('contrôle échoué : ' || controle || ' (' || nb || ')')
--   FROM controles() WHERE bloquant AND nb > 0;
-- =====================================================================

-- Valeur d'ENUM sans règle dans sa macro (famille, libellé) : une valeur
-- ajoutée au type doit l'être aussi dans les macros qui la décrivent.
CREATE MACRO vocabulaires_incomplets() AS TABLE
            SELECT
'type_organe' AS VOCABULAIRE
, CAST(T AS VARCHAR) AS VALEUR
            FROM unnest(enum_range(CAST(NULL AS type_organe))) AS VOCABULAIRES(T)
            WHERE famille_du_type(T) IS NULL OR libelle_type_organe(T) IS NULL
  UNION ALL
  SELECT
'qualite_mandat' AS VOCABULAIRE
, CAST(Q AS VARCHAR) AS VALEUR
            FROM unnest(enum_range(CAST(NULL AS qualite_mandat))) AS VOCABULAIRES(Q)
            WHERE libelle_qualite(Q, NULL) IS NULL OR libelle_qualite(Q, 'mme') IS NULL
  UNION ALL
  SELECT
'procedure_parlementaire' AS VOCABULAIRE
, CAST(P AS VARCHAR) AS VALEUR
            FROM unnest(enum_range(CAST(NULL AS procedure_parlementaire))) AS VOCABULAIRES(P)
            WHERE libelle_procedure(P) IS NULL
  UNION ALL
  SELECT
'motif_denouement' AS VOCABULAIRE
, CAST(M AS VARCHAR) AS VALEUR
            FROM unnest(enum_range(CAST(NULL AS motif_denouement))) AS VOCABULAIRES(M)
            WHERE categorie_du_motif(M) IS NULL;

-- Synthèse : une ligne par contrôle, nb = nombre de lignes en anomalie.
CREATE MACRO controles() AS TABLE
            SELECT
'periodes_qui_se_chevauchent' AS CONTROLE
, TRUE AS BLOQUANT
, count(1) AS NB
FROM periodes_qui_se_chevauchent()
  UNION ALL
  SELECT
'identifiants_hors_format' AS CONTROLE
, TRUE AS BLOQUANT
, count(1) AS NB
FROM identifiants_hors_format()
  UNION ALL
  SELECT
'liens_cible_incoherente' AS CONTROLE
, TRUE AS BLOQUANT
, count(1) AS NB
FROM liens_cible_incoherente()
  UNION ALL
  SELECT
'filiations_hors_navette' AS CONTROLE
, TRUE AS BLOQUANT
, count(1) AS NB
FROM filiations_hors_navette()
  UNION ALL
  SELECT
'vocabulaires_incomplets' AS CONTROLE
, TRUE AS BLOQUANT
, count(1) AS NB
FROM vocabulaires_incomplets()
  UNION ALL
  SELECT
'textes_hors_periode' AS CONTROLE
, TRUE AS BLOQUANT
, count(1) AS NB
FROM textes_hors_periode()
  UNION ALL
  SELECT
'scrutins_hors_periode' AS CONTROLE
, TRUE AS BLOQUANT
, count(1) AS NB
FROM scrutins_hors_periode()
  UNION ALL
  SELECT
'amendements_organe_incoherent' AS CONTROLE
, TRUE AS BLOQUANT
, count(1) AS NB
FROM amendements_organe_incoherent()
  UNION ALL
  SELECT
'seances_hors_hemicycle' AS CONTROLE
, TRUE AS BLOQUANT
, count(1) AS NB
FROM seances_hors_hemicycle()
  UNION ALL
  SELECT
'scrutin_groupes_excedentaires' AS CONTROLE
, TRUE AS BLOQUANT
, count(1) AS NB
FROM scrutin_groupes_excedentaires()
  UNION ALL
  SELECT
'scrutin_amendements_autre_texte' AS CONTROLE
, TRUE AS BLOQUANT
, count(1) AS NB
FROM scrutin_amendements_autre_texte()
  UNION ALL
  SELECT
'denouements_contraires_au_scrutin' AS CONTROLE
, FALSE AS BLOQUANT
, count(1) AS NB
FROM denouements_contraires_au_scrutin()
  UNION ALL
  SELECT
'auteurs_cosignataires' AS CONTROLE
, FALSE AS BLOQUANT
, count(1) AS NB
FROM auteurs_cosignataires()
  UNION ALL
  SELECT
'mandats_qui_se_chevauchent' AS CONTROLE
, FALSE AS BLOQUANT
, count(1) AS NB
FROM mandats_qui_se_chevauchent()
  UNION ALL
  SELECT
'groupes_qui_se_chevauchent' AS CONTROLE
, FALSE AS BLOQUANT
, count(1) AS NB
FROM groupes_qui_se_chevauchent()
  UNION ALL
  SELECT
'votes_groupe_incoherent' AS CONTROLE
, FALSE AS BLOQUANT
, count(1) AS NB
FROM votes_groupe_incoherent();
