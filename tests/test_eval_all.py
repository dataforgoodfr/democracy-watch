"""Publication de la référence de main, sans réseau : Hugging Face est remplacé par monkeypatch."""

import json

import pytest
from huggingface_hub.errors import EntryNotFoundError

from projection.algorithms import Identity
from projection.eval import corpus, run
from scripts import eval_all


@pytest.fixture
def built(monkeypatch, tmp_path):
    """Un corpus d'une étape par split, et son manifeste, dans tmp_path."""
    articles = [{"numero": "1", "lignes": ["Texte."], "supprime": False}]
    corpora = {}
    for split in corpus.SPLITS:
        step = {
            "id": f"D-{split}",
            "finances": False,
            "entree": {"ref": "B1", "articles": articles},
            "sortie": {"ref": "BTC1", "articles": articles},
            "amendements": [],
        }
        corpora[split] = tmp_path / f"{split}.jsonl"
        corpora[split].write_text(json.dumps(step) + "\n")
    monkeypatch.setattr(corpus, "CORPORA", corpora)
    (tmp_path / "manifest.json").write_text(json.dumps({"nom": "corpus_x", "version": "v1"}))
    monkeypatch.setattr(corpus, "MANIFEST", tmp_path / "manifest.json")


class RecordingApi:
    """HfApi d'un jeu de données existant, qui garde le contenu des fichiers envoyés."""

    sent: dict = {}

    def repo_exists(self, repo, **kwargs):
        return True

    def create_commit(self, repo, operations, **kwargs):
        RecordingApi.sent = {op.path_in_repo: op.path_or_fileobj for op in operations}


def published(monkeypatch, previous_path=None):
    def download(repo, filename, repo_type):
        if previous_path is None:
            raise EntryNotFoundError("pas de référence")
        return str(previous_path)

    monkeypatch.setattr(eval_all, "hf_hub_download", download)
    monkeypatch.setattr(eval_all, "HfApi", RecordingApi)
    eval_all.publish("c0ffee123")
    return RecordingApi.sent


def test_first_publication(built, monkeypatch):
    sent = published(monkeypatch)
    fingerprint = json.loads(sent["resultats/v1/scores/main.json"])["algorithms"]["identity"][
        "fingerprint"
    ]
    assert sorted(sent) == [
        "leaderboard/corpus_x.jsonl",
        f"resultats/v1/predictions/identity/{fingerprint}/dev.jsonl",
        f"resultats/v1/predictions/identity/{fingerprint}/test.jsonl",
        "resultats/v1/scores/c0ffee123.json",
        "resultats/v1/scores/main.json",
    ]
    assert sent["resultats/v1/scores/c0ffee123.json"] == sent["resultats/v1/scores/main.json"]
    rows = [json.loads(line) for line in sent["leaderboard/corpus_x.jsonl"].splitlines()]
    assert [(r["algorithm"], r["split"]) for r in rows] == [
        ("identity", "dev"),
        ("identity", "test"),
    ]
    # Entrée et sortie identiques : aucun article modifié, donc pas de score.
    assert rows[0]["articles"] == 0 and rows[0]["words_f1"] is None


def test_unchanged_algorithms_are_not_republished(built, monkeypatch, tmp_path):
    """Avec la référence précédente du même code, seuls les scores et le leaderboard changent."""
    first = published(monkeypatch)
    (tmp_path / "main.json").write_bytes(first["resultats/v1/scores/main.json"])
    sent = published(monkeypatch, tmp_path / "main.json")
    assert not any("/predictions/" in path for path in sent)
    scores = json.loads(sent["resultats/v1/scores/c0ffee123.json"])
    assert scores["algorithms"] == json.loads(first["resultats/v1/scores/main.json"])["algorithms"]


@pytest.mark.parametrize(("status", "commit"), [("", "abc1234"), (" M run.py", "abc1234-dirty")])
def test_submit(built, monkeypatch, status, commit):
    """Une ligne de scores dev par algorithme, rangée par empreinte de son code."""
    answers = {"rev-parse": "abc1234", "status": status, "branch": "ma-branche"}
    monkeypatch.setattr(eval_all, "git", lambda command, *args: answers[command])
    monkeypatch.setattr(eval_all, "HfApi", RecordingApi)
    algorithm = Identity()
    steps = run.load_steps("dev")
    eval_all.submit([algorithm], {"identity": run.evaluate(algorithm, steps)})
    fingerprint = run.fingerprint(algorithm)
    [(path, content)] = RecordingApi.sent.items()
    assert path == f"soumissions/corpus_x/identity/{fingerprint}.jsonl"
    [row] = map(json.loads, content.splitlines())
    assert row["split"] == "dev" and row["commit"] == commit and row["branch"] == "ma-branche"
    assert row["fingerprint"] == fingerprint[:12]
