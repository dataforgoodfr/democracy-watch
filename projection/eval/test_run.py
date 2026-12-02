"""Lancement de l'évaluation, sur un petit corpus écrit dans tmp_path (sans réseau)."""

import importlib
import json

import pytest

from projection.algorithms import Algorithm, Identity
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


@pytest.mark.parametrize("argv", [["--publish"], ["identity", "--publish", "--split", "test"]])
def test_publish_needs_named_algorithms_on_dev(built, argv):
    """Rien n'est évalué ni publié sans algorithme nommé, ni sur test."""
    with pytest.raises(SystemExit, match="named algorithms only"):
        run.main(argv)


# Résultats de tous les algorithmes (evaluate_all) et leaderboard.
STEPS = {"dev": [step("D1", "dev")], "test": [step("D2", "test")]}


def test_fingerprint():
    assert run.fingerprint(Identity()) == run.fingerprint(Identity())
    assert run.fingerprint(Identity()) != run.fingerprint(Deleting())


def test_evaluate_all_runs_every_algorithm_the_first_time():
    computed, predictions = run.evaluate_all(None, [Identity()], STEPS, "c1", "v1")
    entry = computed["algorithms"]["identity"]
    assert entry["commit"] == "c1" and set(entry["scores"]) == {"dev", "test"}
    assert entry["scores"]["dev"]["changed"]["articles"] == 1
    assert predictions["identity", "dev"] == [
        {"id": "D1", "articles": STEPS["dev"][0]["entree"]["articles"]}
    ]


def test_evaluate_all_copies_unchanged_algorithms():
    """Même code et même corpus : recopié tel quel, rien n'est relancé."""
    previous, _ = run.evaluate_all(None, [Identity(), Deleting()], STEPS, "c1", "v1")
    previous["algorithms"]["deleting"]["fingerprint"] = "ancien code"
    computed, predictions = run.evaluate_all(previous, [Identity(), Deleting()], STEPS, "c2", "v1")
    assert computed["algorithms"]["identity"] == previous["algorithms"]["identity"]
    assert computed["algorithms"]["identity"]["commit"] == "c1"
    assert computed["algorithms"]["deleting"]["commit"] == "c2"
    assert set(predictions) == {("deleting", "dev"), ("deleting", "test")}


def test_evaluate_all_reruns_everything_on_a_new_corpus():
    previous, _ = run.evaluate_all(None, [Identity()], STEPS, "c1", "v1")
    computed, predictions = run.evaluate_all(previous, [Identity()], STEPS, "c2", "v2")
    assert computed["corpus"] == "v2" and computed["algorithms"]["identity"]["commit"] == "c2"
    assert ("identity", "dev") in predictions


def test_evaluate_all_drops_removed_algorithms():
    previous, _ = run.evaluate_all(None, [Identity(), Deleting()], STEPS, "c1", "v1")
    computed, _ = run.evaluate_all(previous, [Identity()], STEPS, "c2", "v1")
    assert list(computed["algorithms"]) == ["identity"]


def test_leaderboard():
    computed, _ = run.evaluate_all(None, [Identity()], STEPS, "c0ffee123", "abcdef0123")
    rows = run.leaderboard(computed, "corpus_x")
    assert [(r["algorithm"], r["split"]) for r in rows] == [
        ("identity", "dev"),
        ("identity", "test"),
    ]
    assert rows[0] == {
        "corpus": "corpus_x",
        "version": "abcdef01",
        "algorithm": "identity",
        "split": "dev",
        "commit": "c0ffee1",
        "articles": 1,
        "identical": 0.0,
        "presence": 1.0,
        "words_f1": rows[0]["words_f1"],
    }
    assert 0 < rows[0]["words_f1"] < 1


ALGO = """from projection.algorithms import Algorithm


class MonAlgo(Algorithm):
    name = "mon_algo"

    def predict(self, entree, amendements):
        return entree
"""


def test_fingerprint_covers_the_algorithm_folder(monkeypatch, tmp_path):
    """Algorithme en dossier : tous ses fichiers comptent, données comprises ; pas ses voisins."""
    algorithms = tmp_path / "algos_tmp"
    (algorithms / "mon_algo" / "donnees").mkdir(parents=True)
    (algorithms / "mon_algo" / "__init__.py").write_text(ALGO)
    (algorithms / "mon_algo" / "parseur.py").write_text("REGLE = 1\n")
    (algorithms / "mon_algo" / "donnees" / "grammaire.json").write_text("[]")
    (algorithms / "voisin.py").write_text("")
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setattr(run, "ALGORITHMS", algorithms.resolve())
    algorithm = importlib.import_module("algos_tmp.mon_algo").MonAlgo()

    found = run.algorithm_files(algorithm)
    assert [p.relative_to(algorithms.resolve()).as_posix() for p in found] == [
        "mon_algo/__init__.py",
        "mon_algo/donnees/grammaire.json",
        "mon_algo/parseur.py",
    ]
    before = run.fingerprint(algorithm)
    (algorithms / "mon_algo" / "donnees" / "grammaire.json").write_text("[1]")
    after = run.fingerprint(algorithm)
    assert after != before
    (algorithms / "voisin.py").write_text("X = 1\n")
    assert run.fingerprint(algorithm) == after


def test_single_file_algorithm():
    assert [p.name for p in run.algorithm_files(Identity())] == ["identity.py"]
