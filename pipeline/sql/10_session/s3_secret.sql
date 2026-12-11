-- Secret S3 temporaire (jamais écrit sur disque), inclus seulement si S3_ACCESS_KEY_ID est définie.
INSTALL HTTPFS;
LOAD HTTPFS;
CREATE TEMPORARY SECRET DW_S3 (
  TYPE S3
  , KEY_ID getvariable('dw_s3_key_id')
  , SECRET getvariable('dw_s3_secret')
  , REGION coalesce(getvariable('dw_s3_region'), 'us-east-1')
  , ENDPOINT coalesce(getvariable('dw_s3_endpoint'), 's3.amazonaws.com')
  , URL_STYLE coalesce(
    getvariable('dw_s3_url_style')
    , CASE WHEN getvariable('dw_s3_endpoint') IS NULL THEN 'vhost' ELSE 'path' END
  )
);
