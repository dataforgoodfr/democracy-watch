"""Tests du squelette de pipeline : catalogue DuckDB en fichier et Parquet locaux uniquement."""

import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

PIPELINE = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    ("paths", "expected"),
    [
        (["pipeline/sql/30_adapters/clair/lot1.sql"], "clair"),
        (["pipeline/sql/30_adapters/tricoteuses/textes.sql"], "canutes"),
        (["pipeline/sql/40_checks/common/20_dossiers.sql"], "canutes clair"),
        (["pipeline/sql/50_commit/20_public/export.sql"], "canutes clair"),
        (["pipeline/sql/20_model/legal/dw_legal_lot1.sql"], "canutes clair"),
        (["pipeline/run.py"], "canutes clair"),
        (["pipeline/README.md", "pipeline/tests/test_pipeline.py", "backend/a.py"], ""),
    ],
)
def test_changed_sources(paths, expected):
    result = subprocess.run(
        [sys.executable, PIPELINE / "changed_sources.py"],
        input="\n".join(paths) + "\n",
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip() == expected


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


@pytest.mark.parametrize(("failing", "code"), [("clair", 0), ("canutes", 1), ("diff", 1)])
def test_ci_ne_tolere_que_l_echec_de_clair(tmp_path, failing, code):
    """Exécute l'étape de ci-pipeline.yml avec de faux `uv` et `git`."""
    workflow = Path(__file__).resolve().parents[2] / ".github/workflows/ci-pipeline.yml"
    step = textwrap.dedent(workflow.read_text().split("        run: |\n")[1])
    fakes = {
        # `changed_sources.py` rend les deux sources ; `run.py` échoue pour `$FAILING`.
        "uv": 'case "$*" in *changed_sources*) echo canutes clair;; '
        '*run.py*) eval last=\\${$#}; echo "run $last"; [ "$last" != "$FAILING" ];; esac',
        "git": '[ "$1" = cat-file ] || [ "$FAILING" != diff ]',
    }
    for name, body in fakes.items():
        (tmp_path / name).write_text(f"#!/bin/sh\n{body}\n")
        (tmp_path / name).chmod(0o755)
    env = {
        "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}",
        "RUNNER_TEMP": str(tmp_path),
        "BASE": "base",
        "FAILING": failing,
    }
    result = subprocess.run(
        ["bash", "-e", "-c", step], env=env, capture_output=True, text=True, check=False
    )

    assert result.returncode == code, result.stdout + result.stderr
    if failing != "diff":
        # Une source en échec n'empêche pas de rejouer les suivantes.
        assert "run canutes" in result.stdout and "run clair" in result.stdout
