"""Vérifie l'accès aux données DuckDB configurées, en lecture seule.

Données : ouverture de DATA_PATH ou du lac en lecture seule puis
décompte des dossiers du provider par défaut. N'affiche ni clé ni secret.
Usage : `make check-connections` ; code de sortie 1 si une vérification échoue.
"""

import asyncio
import sys

import duckdb

from backend.api.app.core.config import Settings
from backend.api.app.core.database import DEFAULT_PROVIDER, FALLBACK_PROVIDER
from backend.api.app.providers import open_database


def check_data(config: Settings) -> str:
    """Ouvre les données en lecture seule et compte les dossiers (défaut, sinon CLAIR)."""
    connection = open_database(config)
    try:
        count = 0
        for provider in (DEFAULT_PROVIDER, FALLBACK_PROVIDER):
            row = connection.execute(f"SELECT count(*) FROM memory.{provider}.dossiers").fetchone()
            count = row[0] if row else 0
            if count:
                break
    finally:
        connection.close()
    source = config.DATA_PATH or config.DUCKLAKE_DATA_PATH
    return f"{source} (DuckDB {duckdb.__version__}, {count} dossiers)"


async def run(config: Settings) -> int:
    """Lance chaque vérification et affiche son résultat ; renvoie le code de sortie."""
    failed = False
    checks = (("Données", lambda config: asyncio.to_thread(check_data, config)),)
    for name, check in checks:
        # Chaque échec est rapporté sans interrompre les autres vérifications.
        try:
            print(f"{name} : OK, {await check(config)}")
        except Exception as error:
            failed = True
            print(f"{name} : ÉCHEC, {type(error).__name__} : {error}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(run(Settings())))
