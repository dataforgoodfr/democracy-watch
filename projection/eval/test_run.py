"""Lancement de l'évaluation, sur un petit corpus écrit dans tmp_path (sans réseau)."""

import json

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


@pytest.fixture(autouse=True)
def no_leximpact(monkeypatch):
    """leximpact non configuré, comme en CI : il est sauté."""
    monkeypatch.delenv("LEXIMPACT_LEGI_UI_DIR", raising=False)


class Unavailable(Other):
    name = "unavailable"

    def unavailable(self):
        return "missing tool"


def test_select_skips_unavailable(monkeypatch, capsys):
    monkeypatch.setattr(run, "all_algorithms", lambda: [Identity(), Unavailable()])
    monkeypatch.setattr(run, "misplaced", lambda algorithm: False)
    assert [p.name for p in run.select([])] == ["identity"]
    assert "Skipped unavailable: missing tool." in capsys.readouterr().err
    with pytest.raises(SystemExit, match="unavailable cannot run: missing tool"):
        run.select(["unavailable"])


def test_select(monkeypatch):
    # Tous les algorithmes, sauf leximpact : il n'est pas configuré (fixture no_leximpact).
    expected = [a.name for a in all_algorithms() if a.name != "leximpact"]
    assert [p.name for p in run.select([])] == expected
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
