"""Lancement de l'évaluation, sur un petit corpus écrit dans tmp_path (sans réseau)."""

import json
import subprocess

import pytest

from projection.algorithms import PRODUCTION, Algorithm, Identity, all_algorithms
from projection.eval import corpus, run


def step(id_, split, finances=False):
    articles = [{"numero": "PREMIER", "lignes": ["Texte déposé."], "supprime": False}]
    sortie = [{"numero": "PREMIER", "lignes": ["Texte modifié."], "supprime": False}]
    return {
        "id": id_,
        "split": split,
        "finances": finances,
        "entree": {"ref": "B1", "articles": articles},
        "sortie": {"ref": "BTC1", "articles": sortie},
        "amendements": [],
    }


@pytest.fixture
def built(monkeypatch, tmp_path):
    """Corpus : D1 (dev), D2 (dev, budgétaire), D3 (test), un fichier par split."""
    corpora = {split: tmp_path / f"{split}.jsonl" for split in corpus.SPLITS}
    steps = [step("D1", "dev"), step("D2", "dev", True), step("D3", "test")]
    for split, path in corpora.items():
        path.write_text("".join(json.dumps(s) + "\n" for s in steps if s["split"] == split))
    (tmp_path / "manifest.json").write_text(json.dumps({"nom": "corpus", "version": "abcdef0123"}))
    monkeypatch.setattr(corpus, "CORPORA", corpora)
    monkeypatch.setattr(corpus, "MANIFEST", tmp_path / "manifest.json")
    return tmp_path


def test_load_steps(built):
    assert [s["id"] for s in run.load_steps("dev")] == ["D1"]
    assert [s["id"] for s in run.load_steps("test")] == ["D3"]


class Deleting(Algorithm):
    """Défini hors du paquet algorithms : pas lancé par défaut."""

    name = "deleting"

    def predict(self, entree, amendements):
        return []


class Other(Algorithm):
    name = "other"

    def predict(self, entree, amendements):
        return entree


def test_select(monkeypatch):
    assert [p.name for p in run.select([])] == [a.name for a in all_algorithms()]
    assert [p.name for p in run.select(["identity", "identity"])] == ["identity"]
    with pytest.raises(SystemExit, match="Unknown algorithms"):
        run.select(["deleting"])
    # Seuls les algorithmes nommés tournent : identity n'est plus ajouté d'office.
    monkeypatch.setattr(run, "all_algorithms", lambda: [Identity(), Other()])
    monkeypatch.setattr(run, "misplaced", lambda algorithm: False)
    assert [p.name for p in run.select(["other"])] == ["other"]
    assert [p.name for p in run.select([])] == ["identity", "other"]


def test_select_refuses_single_file(monkeypatch):
    """Un algorithme défini dans un fichier seul (ici, ce fichier de test) est refusé."""
    monkeypatch.setattr(run, "all_algorithms", lambda: [Identity(), Deleting()])
    assert not run.misplaced(Identity()) and run.misplaced(Deleting())
    with pytest.raises(SystemExit, match=r"not in their own folder: \['deleting'\]"):
        run.select(["deleting"])


def test_production_exists():
    assert PRODUCTION in [algorithm.name for algorithm in all_algorithms()]


def test_main(built, capsys):
    run.main(["--json", str(built / "results.json")])
    out = capsys.readouterr().out
    assert "Corpus abcdef01" in out and "1 steps" in out
    assert "identity (prod)" in out
    results = json.loads((built / "results.json").read_text())
    assert "identity" in results
    assert results["identity"]["changed"]["scores"]["identical"]["identical"]["mean"] == 0.0


def test_main_jsonl(built):
    run.main(["identity", "--jsonl", str(built / "scores.jsonl")])
    rows = [json.loads(line) for line in (built / "scores.jsonl").read_text().splitlines()]
    changed = next(row for row in rows if row["subset"] == "changed")
    assert changed["corpus"] == "corpus" and changed["version"] == "abcdef01"
    assert changed["split"] == "dev" and changed["algorithm"] == "identity"
    assert changed["identical"] == 0.0 and "words_f1" in changed
    assert {row["subset"] for row in rows} == {"changed", "all", "unchanged"}


def test_missing_corpus(built):
    (built / "test.jsonl").unlink()
    with pytest.raises(SystemExit, match="download --split test"):
        run.load_steps("test")


def test_changed_algorithms(tmp_path):
    available = ["identity", "regex_v0", "engine"]
    # Modification ou ajout d'un algorithme (avec son import dans __init__.py)
    assert run.changed_algorithms(
        [
            "projection/algorithms/engine/reading.py",
            "projection/algorithms/engine/test_engine.py",
            "projection/algorithms/__init__.py",
        ],
        available,
        algorithms_dir=tmp_path,
    ) == ["engine"]
    # Changement seul de PRODUCTION dans __init__.py
    assert run.changed_algorithms(
        ["projection/algorithms/__init__.py"],
        available,
        production="regex_v0",
        algorithms_dir=tmp_path,
    ) == ["regex_v0"]
    # Suppression d'un algorithme : __init__.py change aussi, la prod est relancée
    assert run.changed_algorithms(
        ["projection/algorithms/old_algo/__init__.py", "projection/algorithms/__init__.py"],
        available,
        algorithms_dir=tmp_path,
    ) == ["identity"]
    # Nouvel algorithme sur disque mais oublié dans __init__.py : renvoyé pour que select échoue
    unregistered = tmp_path / "forgotten"
    unregistered.mkdir()
    (unregistered / "__init__.py").write_text("# oublié\n", encoding="utf-8")
    assert run.changed_algorithms(
        ["projection/algorithms/forgotten/__init__.py"],
        available,
        algorithms_dir=tmp_path,
    ) == ["forgotten"]
    # Code partagé : relance tout
    for shared in [
        "projection/algorithms/base.py",
        "projection/eval/metrics/words.py",
        "projection/datasources/tricoteuses.py",
        "scripts/eval_corpus.py",
        ".github/workflows/eval.yml",
    ]:
        assert run.changed_algorithms([shared], available, algorithms_dir=tmp_path) == available
    # Docs, tests et visionneuse : rien à relancer
    assert (
        run.changed_algorithms(
            [
                "docs/systeme-eval.md",
                "projection/eval/test_run.py",
                "projection/tools/viewer/app.py",
                "backend/api/app/api.py",
            ],
            available,
            algorithms_dir=tmp_path,
        )
        == []
    )


def test_main_changed(built, monkeypatch, capsys):
    monkeypatch.setattr(
        run, "git_changed_files", lambda ref: ["projection/algorithms/identity/__init__.py"]
    )
    run.main(["--changed", "origin/main", "--jsonl", str(built / "scores.jsonl")])
    rows = [json.loads(line) for line in (built / "scores.jsonl").read_text().splitlines()]
    assert {row["algorithm"] for row in rows} == {"identity"}

    # Aucun algorithme touché : fichiers vides, pas d'erreur
    monkeypatch.setattr(run, "git_changed_files", lambda ref: ["docs/systeme-eval.md"])
    run.main(
        [
            "--changed",
            "origin/main",
            "--json",
            str(built / "empty.json"),
            "--jsonl",
            str(built / "empty.jsonl"),
        ]
    )
    assert "No algorithm affected" in capsys.readouterr().out
    assert (built / "empty.json").read_text() == "{}\n"
    assert (built / "empty.jsonl").read_text() == ""

    with pytest.raises(SystemExit, match="not both"):
        run.main(["identity", "--changed", "origin/main"])


def test_changed_algorithms_importers(tmp_path):
    sources = {
        "v0": "",
        "v1": "from projection.algorithms.v0 import clean",
        "v2": "from projection.algorithms.v1 import parts",
        "v01": "",
    }
    for name, source in sources.items():
        (tmp_path / name).mkdir()
        (tmp_path / name / "__init__.py").write_text(source, encoding="utf-8")
    # Un import dans un test ne change pas les scores
    (tmp_path / "v01" / "test_v01.py").write_text(sources["v1"], encoding="utf-8")

    def changed(name):
        path = f"projection/algorithms/{name}/__init__.py"
        return run.changed_algorithms([path], list(sources), algorithms_dir=tmp_path)

    assert changed("v0") == ["v0", "v1", "v2"]
    assert changed("v1") == ["v1", "v2"]
    assert changed("v01") == ["v01"]


def test_git_changed_files(tmp_path, monkeypatch):
    def git(*args):
        identity = ["-c", "user.name=test", "-c", "user.email=test@example.org"]
        hooks = ["-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false"]
        subprocess.run(["git", *identity, *hooks, *args], check=True, capture_output=True)

    monkeypatch.chdir(tmp_path)
    git("init")
    (tmp_path / "avant.py").write_text("x = 1\n" * 20, encoding="utf-8")
    git("add", ".")
    git("commit", "-m", "base")
    git("tag", "base")
    git("mv", "avant.py", "après.py")
    git("commit", "-m", "déplace")

    assert set(run.git_changed_files("base")) == {"avant.py", "après.py"}
