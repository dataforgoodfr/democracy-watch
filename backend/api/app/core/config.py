from typing import Any

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic_settings.sources import ENV_FILE_SENTINEL, DotenvType


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", env_ignore_empty=True
    )

    def __init__(self, _env_file: DotenvType | None = ENV_FILE_SENTINEL, **values: Any) -> None:
        # Paramètre réel de BaseSettings, invisible des contrôleurs qui synthétisent
        # __init__ depuis les champs : ré-exposé ici pour Settings(_env_file=None).
        super().__init__(_env_file=_env_file, **values)

    PROJECT_NAME: str = "democracy_watch_API"
    VERSION: str = "0.1.0"
    # Mode fichier (dev, tests) : base DuckDB au modèle de la pipeline,
    # chemin local ou URL s3://. Prioritaire sur le lac.
    DATA_PATH: str | None = None
    # Mode lac : catalogue DuckLake (Postgres) et Parquet des données.
    DUCKLAKE_DATA_PATH: str | None = None
    # Surcharge de la chaîne ATTACH du catalogue ; les DUCKLAKE_PG_* sont alors ignorées.
    DUCKLAKE_CATALOG: str = "ducklake:postgres:"
    DUCKLAKE_PG_HOST: str = "localhost"
    DUCKLAKE_PG_PORT: int = 5432
    DUCKLAKE_PG_DATABASE: str = "ducklake_catalog"
    DUCKLAKE_PG_USER: str | None = None
    DUCKLAKE_PG_PASSWORD: SecretStr | None = None
    # Délai maximal (secondes) de connexion au catalogue, pour échouer vite si le tunnel est coupé.
    DUCKLAKE_PG_CONNECT_TIMEOUT: int = 5
    # Accès S3 : sans clé, le bucket est lu anonymement.
    S3_ENDPOINT: str | None = None
    S3_REGION: str | None = None
    S3_ACCESS_KEY_ID: str | None = None
    S3_SECRET_ACCESS_KEY: SecretStr | None = Field(
        default=None,
        # Second nom : celui du Secret `s3` du namespace.
        validation_alias=AliasChoices("S3_SECRET_ACCESS_KEY", "S3_ACCESS_SECRET_KEY"),
    )
    # Cache des réponses en mémoire : durée de vie en secondes (0 = désactivé) et taille.
    CACHE_TTL_SECONDS: float = 60.0
    CACHE_MAX_ENTRIES: int = 1000
    API_PASSWORD: SecretStr | None = None
