#!/bin/sh
# _extract_data_models_from_pg.sh — génère les modèles SQLAlchemy d'une base Postgres (sqlacodegen).
#
# Usage, depuis n'importe où : sh backend/api/scripts/_extract_data_models_from_pg.sh
# Lit DATABASE_URL dans le fichier ENV_FILE (défaut : .env à la racine), sans l'afficher.
# Écrit un fichier par générateur dans build/pg_scan/ (ignoré par git) ; rien n'est versionné.
set -eu

CDPATH= cd "$(dirname "$0")/../../.."
env_file=${ENV_FILE:-.env}
out=build/pg_scan
mkdir -p "$out"
for generator in declarative dataclasses sqlmodels tables; do
    # Pilote psycopg (dépendance du projet) quel que soit le pilote de DATABASE_URL.
    uv run --env-file "$env_file" --group pg-scan sh -c \
        'url=${DATABASE_URL:?DATABASE_URL manquante}; exec sqlacodegen --generator "$1" "postgresql+psycopg://${url#*://}" --outfile "$2"' \
        sh "$generator" "$out/$generator.py"
    echo "$generator : $out/$generator.py"
done
