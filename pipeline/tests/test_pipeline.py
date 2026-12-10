"""Tests du squelette de pipeline : catalogue DuckDB en fichier et Parquet locaux uniquement."""

from pathlib import Path

import pytest

PIPELINE = Path(__file__).resolve().parents[1]


def test_blocks_sorted_and_stub_ignored(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(PIPELINE))
    import run

    for name in ("10_a.sql", "02_b.sql", "stub.sql", "._01_x.sql"):
        (tmp_path / name).touch()
    assert [p.name for p in run.blocks(tmp_path)] == ["02_b.sql", "10_a.sql"]


@pytest.mark.parametrize("name", ["1_a.sql", "03_Bad.sql", "brouillon.sql", ".sql"])
def test_blocks_reject_bad_names(tmp_path, monkeypatch, name):
    monkeypatch.syspath_prepend(str(PIPELINE))
    import run

    (tmp_path / name).touch()
    with pytest.raises(ValueError, match="invalide"):
        run.blocks(tmp_path)


def test_compile_error_shows_script_message(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(PIPELINE))
    import compile as compiler

    for name in ("10_a.sql", "10_b.sql"):
        (tmp_path / name).touch()
    with pytest.raises(RuntimeError, match="préfixes de blocs en double : 10"):
        compiler.compiled_sql(tmp_path, tmp_path / "out")
