"""Génère les types et le schéma de l'API (backend/api/app) à partir du modèle SQL compilé.

Le modèle SQL (pipeline/sql/20_model/legal) est la seule source des types : le
catalogue DuckDB donne les ENUM, les tables, les colonnes, leur type et leur
nullabilité. Usage : make model-types
"""

import shutil
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
MODEL_BLOCKS = ROOT / "pipeline/sql/20_model/legal"
OUTPUT = ROOT / "backend/api/app/model_types.py"
SCHEMA_OUTPUT = ROOT / "backend/api/app/model_schema.sql"

PYTHON_TYPES = {
    "BOOLEAN": "bool",
    "SMALLINT": "int",
    "INTEGER": "int",
    "BIGINT": "int",
    "VARCHAR": "str",
    "DATE": "date",
    "TIMESTAMP WITH TIME ZONE": "datetime",
}

HEADER = '''\
"""Types du modèle de données : un StrEnum par ENUM, un type par table.

FICHIER GÉNÉRÉ depuis pipeline/sql/20_model/legal : ne pas le modifier à la main.
Modifier le SQL, puis lancer `make model-types`.
"""

from datetime import date, datetime
from enum import StrEnum

from pydantic import BaseModel
'''


def class_name(sql_name: str) -> str:
    return "".join(part.capitalize() for part in sql_name.split("_"))


def render_enum(name: str, labels: list[str]) -> str:
    members = []
    for label in labels:
        member = label.upper()
        if not member.isidentifier():
            raise ValueError(f"valeur d'ENUM sans nom Python : {name} = {label!r}")
        # Faux positif de detect-secrets sur « secretaire » (qualité de mandat).
        pragma = "  # pragma: allowlist secret" if "secret" in label else ""
        members.append(f'    {member} = "{label}"{pragma}\n')
    return f"class {class_name(name)}(StrEnum):\n" + "".join(members)


def python_type(sql_type: str, enums: dict[str, str]) -> str:
    if sql_type.endswith("[]"):
        return f"list[{python_type(sql_type.removesuffix('[]'), enums)}]"
    found = enums.get(sql_type) or PYTHON_TYPES.get(sql_type)
    if found is None:
        raise ValueError(f"type SQL sans équivalent Python : {sql_type}")
    return found


def render(con: duckdb.DuckDBPyConnection) -> str:
    """Module Python des types de la base courante de `con` (schéma main)."""
    enum_rows = con.execute(
        "SELECT type_name, labels FROM duckdb_types() "
        "WHERE database_name = current_database() AND logical_type = 'ENUM' "
        "AND labels IS NOT NULL ORDER BY type_name"
    ).fetchall()
    # Le catalogue décrit une colonne ENUM par ses valeurs, pas par le nom du type.
    enums: dict[str, str] = {}
    for name, _ in enum_rows:
        sql_type = con.execute(f"SELECT typeof(NULL::{name})").fetchall()[0][0]
        if sql_type in enums:
            raise ValueError(f"deux ENUM aux mêmes valeurs : {enums[sql_type]}, {name}")
        enums[sql_type] = class_name(name)

    blocks = [render_enum(name, labels) for name, labels in enum_rows]
    columns = con.execute(
        "SELECT table_name, column_name, data_type, is_nullable FROM duckdb_columns() "
        "WHERE database_name = current_database() AND schema_name = 'main' AND NOT internal "
        "AND table_name IN (SELECT table_name FROM duckdb_tables() "
        "                   WHERE database_name = current_database()) "
        "ORDER BY table_name, column_index"
    ).fetchall()
    tables: dict[str, list[str]] = {}
    for table, column, sql_type, nullable in columns:
        annotation = python_type(sql_type, enums) + (" | None" if nullable else "")
        tables.setdefault(table, []).append(f"    {column.lower()}: {annotation}\n")
    blocks += [
        f"class {class_name(table)}Row(BaseModel):\n" + "".join(fields)
        for table, fields in tables.items()
    ]
    return HEADER + "".join(f"\n\n{block}" for block in blocks)


def render_schema(con: duckdb.DuckDBPyConnection) -> str:
    """DDL rejoué par l'API : ENUM, macros scalaires et tables, sans contraintes ni séquences."""
    # `oid` suit l'ordre de création : une macro peut en appeler une plus ancienne.
    enum_rows = con.execute(
        "SELECT type_name, labels FROM duckdb_types() "
        "WHERE database_name = current_database() AND logical_type = 'ENUM' "
        "AND labels IS NOT NULL ORDER BY type_oid"
    ).fetchall()
    statements, enums = [], {}
    for name, labels in enum_rows:
        values = ", ".join("'" + label.replace("'", "''") + "'" for label in labels)
        statements.append(f"CREATE TYPE {name} AS ENUM ({values});")
        enums[con.execute(f"SELECT typeof(NULL::{name})").fetchall()[0][0]] = name
    macros = con.execute(
        "SELECT function_name, parameters, macro_definition FROM duckdb_functions() "
        "WHERE database_name = current_database() AND function_type = 'macro' "
        "ORDER BY function_oid"
    ).fetchall()
    statements += [
        f"CREATE MACRO {name}({', '.join(parameters)}) AS {definition};"
        for name, parameters, definition in macros
    ]
    columns = con.execute(
        "SELECT table_name, column_name, data_type, column_default FROM duckdb_columns() "
        "WHERE database_name = current_database() AND schema_name = 'main' AND NOT internal "
        "AND table_name IN (SELECT table_name FROM duckdb_tables() "
        "                   WHERE database_name = current_database()) "
        "ORDER BY table_name, column_index"
    ).fetchall()
    tables: dict[str, list[str]] = {}
    for table, column, sql_type, default in columns:
        field = f'    "{column.lower()}" {enums.get(sql_type, sql_type)}'
        # Les séquences ne sont pas reprises : leurs `nextval` non plus.
        if default and not default.startswith("nextval("):
            field += f" DEFAULT {default}"
        tables.setdefault(table, []).append(field)
    statements += [
        f"CREATE TABLE {table.lower()} (\n" + ",\n".join(fields) + "\n);"
        for table, fields in tables.items()
    ]
    header = "-- FICHIER GÉNÉRÉ depuis pipeline/sql/20_model/legal : `make model-types`.\n"
    return header + "\n".join(statements) + "\n"


def generate() -> tuple[str, str]:
    """Compile le modèle, le charge en mémoire et rend le module et le DDL."""
    # Import tardif : le modèle (pipeline/) arrive par une autre branche.
    from pipeline.compile import compiled_sql

    compiled = compiled_sql(MODEL_BLOCKS)
    try:
        with duckdb.connect() as con:
            con.execute(compiled.read_text())
            return render(con), render_schema(con)
    finally:
        shutil.rmtree(compiled.parent, ignore_errors=True)


if __name__ == "__main__":
    module, schema = generate()
    OUTPUT.write_text(module)
    SCHEMA_OUTPUT.write_text(schema)
