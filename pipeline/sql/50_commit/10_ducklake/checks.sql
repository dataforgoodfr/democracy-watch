-- Publication des contrôles du chargement (non bloquants). {source} est remplacé par run.py.
-- La casse minuscule de la table publiée et de ses colonnes est lue à l'export (noqa).
CREATE SCHEMA IF NOT EXISTS LAKE.dw_{source};  -- nom publié -- noqa: CP02
CREATE TABLE IF NOT EXISTS LAKE.dw_{source}.checks (  -- nom publié -- noqa: CP02
  run_id VARCHAR NOT NULL  -- nom publié -- noqa: CP02
  , check_name VARCHAR NOT NULL  -- nom publié -- noqa: CP02
  , anomaly_count BIGINT NOT NULL  -- nom publié -- noqa: CP02
  , checked_at TIMESTAMPTZ NOT NULL);  -- nom publié -- noqa: CP02

INSERT INTO LAKE.dw_{source}.CHECKS  -- nom publié -- noqa: CP02
SELECT
  getvariable('dw_run_id') AS RUN_ID
  , CHECK_NAME
  , ANOMALY_COUNT
  , now() AS CHECKED_AT
FROM STAGING.{source}.CHECKS;
