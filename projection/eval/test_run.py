"""Lancement de l'évaluation, sur un petit corpus écrit dans tmp_path (sans réseau)."""

import json

import pytest

from projection.algorithms import Algorithm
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
    (tmp_path / "manifest.json").write_text(json.dumps({"version": "abcdef0123"}))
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


def test_select():
    assert [p.name for p in run.select([])] == ["identity"]
    assert [p.name for p in run.select(["identity", "identity"])] == ["identity"]
    with pytest.raises(SystemExit, match="Unknown algorithms"):
        run.select(["deleting"])


def test_main(built, capsys):
    run.main(["--json", str(built / "results.json")])
    out = capsys.readouterr().out
    assert "Corpus abcdef01" in out and "1 steps" in out
    results = json.loads((built / "results.json").read_text())
    assert list(results) == ["identity"]
    assert results["identity"]["changed"]["scores"]["identical"]["identical"]["mean"] == 0.0


def test_missing_corpus(built):
    (built / "test.jsonl").unlink()
    with pytest.raises(SystemExit, match="download --split test"):
        run.load_steps("test")
