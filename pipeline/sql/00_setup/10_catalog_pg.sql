-- =====================================================================
-- Une fois, à l'installation. À lancer avec psql, sur l'instance Postgres
-- de l'application, par l'utilisateur Postgres qui exécute le pipeline.
-- Crée la base du catalogue DuckLake, séparée de la base de l'application.
-- Pas de rôle écrivain créé : l'écrivain est l'utilisateur courant.
-- =====================================================================

CREATE DATABASE DW_LAKE;
