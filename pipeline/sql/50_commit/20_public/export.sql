-- Export public, après le COMMIT : un dossier par chargement, puis le pointeur latest.json.
-- run.py remplace le marqueur source (entre accolades) et le marqueur table_exports par un
-- COPY Parquet par table publiée (modèle table.sql.tmpl) ; dw_tables liste ces tables.
SET VARIABLE PUBLIC_ROOT = RTRIM(getvariable('dw_public_path'), '/') || '/{source}/';
SET VARIABLE RUN_FOLDER = 'lots/' || getvariable('dw_run_id') || '/';

{table_exports}

-- Manifeste de la version, conservé après purge du lot (maintenance).
COPY (
  SELECT
    getvariable('dw_run_id') AS run_id  -- clé JSON -- noqa: CP02
    , now() AS published_at  -- clé JSON -- noqa: CP02
    , (SELECT max(SNAPSHOT_ID) AS ID_MAX FROM LAKE.SNAPSHOTS()) AS snapshot_id  -- clé JSON -- noqa: CP02
    , list_transform(
      getvariable('dw_tables')
      , LAMBDA T : getvariable('run_folder') || T || '.parquet') AS files)  -- clé JSON -- noqa: CP02
  TO (getvariable('public_root') || 'manifests/' || getvariable('dw_run_id') || '.json')
  (FORMAT JSON);  -- mot-clé de COPY -- noqa: RF04

COPY (
  SELECT
    getvariable('dw_run_id') AS run_id  -- clé JSON -- noqa: CP02
    , getvariable('run_folder') AS folder)  -- clé JSON -- noqa: CP02
  TO (getvariable('public_root') || 'latest.json') (FORMAT JSON);
