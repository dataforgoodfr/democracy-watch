"""Tests du squelette de pipeline : catalogue DuckDB en fichier et Parquet locaux uniquement."""

import json
import os
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import duckdb
import pytest

PIPELINE = Path(__file__).resolve().parents[1]
CLAIR_SEED = PIPELINE / "tests/fixtures/clair_pg_seed.sql"
A, B, C = "DLR5L17N1", "DLR5L17N2", "DLR5L17N0"


def query_duckdb(sql: str, setup: str = "") -> list[dict]:
    """Exécute du SQL et renvoie les lignes sous forme de dictionnaires."""
    with duckdb.connect() as con:
        if setup:
            con.execute(setup)
        cursor = con.execute(sql)
        names = [column[0] for column in cursor.description]
        return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]


class Pipeline:
    """Copie isolée du pipeline : le .env d'un développeur n'est jamais copié."""

    def __init__(self, root: Path):
        self.root = root
        self.writes = 0
        self.code = root / "pipeline"
        shutil.copytree(
            PIPELINE, self.code, ignore=shutil.ignore_patterns(".env*", ".staging", "__pycache__")
        )
        # Environnement reconstruit : aucune variable DW_*, PG* ou S3 héritée.
        self.env = {
            "PATH": os.environ["PATH"],
            "HOME": os.environ["HOME"],
            "DUCKLAKE_CATALOG": f"ducklake:{root}/catalog.ducklake",
            "DUCKLAKE_DATA_PATH": f"{root}/lake data",
            "DW_PUBLIC_PATH": f"{root}/public",
        }
        # Apostrophe volontaire : les chemins ne doivent pas casser le SQL.
        folder = root / "source d'canutes"
        folder.mkdir()
        self.env["DW_SOURCE_CANUTES_PATH"] = str(folder)
        self.lake_execute(CLAIR_SEED.read_text())
        for source in ("clair", "canutes"):
            self.write(source, [(A, "a"), (B, "b")])

    def lake_execute(self, sql: str) -> None:
        catalog = self.env["DUCKLAKE_CATALOG"].replace("'", "''")
        data = self.env["DUCKLAKE_DATA_PATH"].replace("'", "''")
        with duckdb.connect() as con:
            con.execute("INSTALL ducklake; LOAD ducklake")
            con.execute(f"ATTACH '{catalog}' AS lake (DATA_PATH '{data}')")
            con.execute(sql)

    def write(self, source: str, rows: list[tuple[str, str]]) -> None:
        """Remplace les dossiers de la source (clair : lake.clair_pg ; canutes : Parquet)."""
        if source == "clair":
            # updated_at avance à chaque écriture ; created_at reste.
            self.writes += 1
            values = ", ".join(
                f"('id-{uid}', '{uid}', '{titre}', '1', 'en_cours', TIMESTAMP '2024-01-01', "
                f"TIMESTAMP '2024-01-0{self.writes}')"
                for uid, titre in rows
            )
            self.lake_execute(
                "DELETE FROM lake.clair_pg.dossiers_legislatifs;"
                "INSERT INTO lake.clair_pg.dossiers_legislatifs "
                "(id, uid, titre, procedure_code, etat, created_at, updated_at) "
                f"VALUES {values}"
            )
            return
        folder = self.env["DW_SOURCE_CANUTES_PATH"]
        target = f"{folder}/dossiers.parquet".replace("'", "''")
        values = ", ".join(f"('{uid}', '{titre}')" for uid, titre in rows)
        query_duckdb(f"COPY (FROM (VALUES {values}) t(uid, titre)) TO '{target}' (FORMAT parquet)")

    def run(self, *args: str, **env: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, self.code / "run.py", *args],
            env=self.env | env,
            capture_output=True,
            text=True,
            timeout=120,
        )

    def query(self, sql: str) -> list[dict]:
        attach = f"LOAD ducklake; ATTACH '{self.env['DUCKLAKE_CATALOG']}' AS lake (READ_ONLY)"
        return query_duckdb(sql, attach)

    def dossiers(self, source: str) -> dict[str, dict]:
        return {
            r["CODE_DOSSIER"]: r for r in self.query(f"SELECT * FROM lake.dw_{source}.dossiers")
        }

    def snapshots(self) -> int:
        return self.query("SELECT count(*) AS n FROM lake.snapshots()")[0]["n"]

    def latest(self, source: str) -> list[dict]:
        root = self.root / "public" / source
        folder = json.loads((root / "latest.json").read_text())["folder"]
        return query_duckdb(f"FROM '{root / folder}/DOSSIERS.parquet' ORDER BY code_dossier")


@pytest.fixture
def pipeline(tmp_path):
    return Pipeline(tmp_path)


def test_first_then_second_load(pipeline):
    first = pipeline.run("clair")
    assert first.returncode == 0, first.stderr
    before = pipeline.dossiers("clair")
    # L'adaptateur CLAIR ne garantit pas la stabilité des id : seuls les uid sont comparés.
    assert sorted(r["ID"] for r in before.values()) == [1, 2]
    assert [r["CODE_DOSSIER"] for r in pipeline.latest("clair")] == [A, B]

    pipeline.write("clair", [(B, "modifié"), (C, "ajouté")])
    snapshots = pipeline.snapshots()
    second = pipeline.run("clair")
    assert second.returncode == 0, second.stderr
    after = pipeline.dossiers("clair")
    assert set(after) == {B, C}
    assert after[B]["TITRE"] == "modifié"
    assert after[B]["CREATED_AT"] == before[B]["CREATED_AT"]
    assert after[B]["UPDATED_AT"] > before[B]["UPDATED_AT"]
    assert [r["CODE_DOSSIER"] for r in pipeline.latest("clair")] == [C, B] if C < B else [B, C]
    assert pipeline.snapshots() == snapshots + 1
    # Seul le dernier lot reste ; un manifeste par version publiée.
    public = pipeline.root / "public/clair"
    latest = json.loads((public / "latest.json").read_text())
    assert [p.name for p in (public / "lots").iterdir()] == [latest["run_id"]]
    manifests = sorted((public / "manifests").glob("*.json"))
    assert len(manifests) == 2
    assert f"{latest['folder']}DOSSIERS.parquet" in json.loads(manifests[-1].read_text())["files"]
    assert not list((pipeline.code / ".staging").glob("*.duckdb*"))


def test_check_anomaly_is_saved_and_not_blocking(pipeline):
    pipeline.write("clair", [(A, "même"), (B, "même")])
    result = pipeline.run("clair")
    assert result.returncode == 0, result.stderr
    assert "AVERTISSEMENT clair : dossiers_titre_en_double = 1" in result.stdout
    rows = pipeline.query("SELECT check_name, anomaly_count FROM lake.dw_clair.checks")
    assert {"check_name": "dossiers_titre_en_double", "anomaly_count": 1} in rows
    assert set(pipeline.dossiers("clair")) == {A, B}


def test_source_selection(pipeline):
    result = pipeline.run("canutes")
    assert result.returncode == 0, result.stderr
    assert (pipeline.root / "public/canutes/latest.json").exists()
    assert not (pipeline.root / "public/clair").exists()

    unknown = pipeline.run("inconnue")
    assert unknown.returncode != 0
    assert "source inconnue : inconnue" in unknown.stderr


def test_no_publish(pipeline):
    pipeline.write("clair", [(A, "même"), (B, "même")])
    snapshots = pipeline.snapshots()
    result = pipeline.run("--no-publish")
    assert result.returncode == 0, result.stderr
    assert "AVERTISSEMENT clair" in result.stdout
    # Le lac est lu (clair_pg) mais jamais écrit.
    assert pipeline.snapshots() == snapshots
    assert not (pipeline.root / "public").exists()


def test_no_publish_without_lake_names_the_missing_variable(pipeline):
    del pipeline.env["DUCKLAKE_CATALOG"]
    result = pipeline.run("--no-publish", "clair")
    assert result.returncode == 1
    assert "DUCKLAKE_PG_HOST manquante" in result.stderr


def test_failing_source_does_not_stop_the_others(pipeline):
    # « canutes » passe en premier : son échec ne doit pas empêcher « clair ».
    pipeline.write("canutes", [(A, "a"), (A, "doublon")])
    result = pipeline.run()
    assert result.returncode == 1
    assert "échec : canutes" in result.stderr
    assert list((pipeline.code / ".staging").glob("canutes_*.duckdb"))
    assert not (pipeline.root / "public/canutes").exists()
    assert len(pipeline.latest("clair")) == 2


def test_environment_wins_over_env_file(pipeline):
    (pipeline.code / ".env").write_text(
        f"DW_PUBLIC_PATH='{pipeline.root}/from file'\nDUCKLAKE_CATALOG=/nowhere\n"
    )
    # Variable absente de l'environnement : lue dans le .env. Présente : l'environnement gagne.
    del pipeline.env["DW_PUBLIC_PATH"]
    result = pipeline.run("clair")
    assert result.returncode == 0, result.stderr
    assert (pipeline.root / "from file/clair/latest.json").exists()


def test_prune_keeps_latest_and_newer_lots(pipeline):
    assert pipeline.run("clair").returncode == 0
    lots = pipeline.root / "public/clair/lots"
    latest = next(lots.iterdir()).name
    for name in ("20000101T000000Z-1-1", "29990101T000000Z-1-1", "manuel"):
        (lots / name).mkdir()
        (lots / name / "DOSSIERS.parquet").touch()
    prune = [sys.executable, pipeline.code / "prune.py", "clair"]
    for options, removed in ((["--dry-run"], set()), ([], {"20000101T000000Z-1-1"})):
        before = {p.name for p in lots.iterdir()}
        subprocess.run(prune + options, env=pipeline.env, check=True)
        assert {p.name for p in lots.iterdir()} == before - removed
    assert latest in {p.name for p in lots.iterdir()}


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
