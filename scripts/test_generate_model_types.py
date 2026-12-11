"""Les fichiers générés de l'API suivent le modèle SQL, sa seule source."""

import duckdb
import pytest

# Le modèle (pipeline) et l'API arrivent par d'autres branches.
pytest.importorskip("pipeline.compile")
pytest.importorskip("backend.api.app.model_types")

from scripts.generate_model_types import (  # noqa: E402
    OUTPUT,
    SCHEMA_OUTPUT,
    generate,
    render,
    render_schema,
)


def test_committed_files_match_the_sql_model():
    committed = OUTPUT.read_text(), SCHEMA_OUTPUT.read_text()
    assert committed == generate(), "fichiers périmés : lancer `make model-types`"


def test_render_maps_types_nullability_and_enums():
    with duckdb.connect() as con:
        con.execute("""
            CREATE TYPE etat AS ENUM ('a', 'bac_2');
            CREATE TABLE liens_test (id INTEGER PRIMARY KEY, etat etat NOT NULL,
              lignes VARCHAR[], vu TIMESTAMPTZ, jour DATE NOT NULL, ok BOOLEAN);
        """)
        text = render(con)
    assert "class Etat(StrEnum):" in text
    assert '    BAC_2 = "bac_2"\n' in text
    assert (
        "class LiensTestRow(BaseModel):\n"
        "    id: int\n"
        "    etat: Etat\n"
        "    lignes: list[str] | None\n"
        "    vu: datetime | None\n"
        "    jour: date\n"
        "    ok: bool | None\n"
    ) in text


def test_render_schema_keeps_defaults_but_not_sequences():
    with duckdb.connect() as con:
        con.execute("""
            CREATE SEQUENCE s;
            CREATE TABLE t (id INTEGER DEFAULT nextval('s'), ok BOOLEAN DEFAULT false);
        """)
        schema = render_schema(con)
    assert "nextval" not in schema
    with duckdb.connect() as con:
        con.execute(schema)
        con.execute("INSERT INTO t (id) VALUES (1)")
        assert con.execute("SELECT ok FROM t").fetchall() == [(False,)]


def test_render_refuses_an_unknown_type():
    with duckdb.connect() as con:
        con.execute("CREATE TABLE t (x BLOB)")
        with pytest.raises(ValueError, match="BLOB"):
            render(con)
