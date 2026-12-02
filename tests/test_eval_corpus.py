"""Corpus sur Hugging Face, sans réseau : l'API Hugging Face est remplacée par monkeypatch."""

import hashlib
import json
import subprocess

import pytest
from huggingface_hub.errors import RevisionNotFoundError

from projection.eval import corpus
from scripts import eval_corpus

BODY = b'{"id": "D1"}\n'
SHA = hashlib.sha256(BODY).hexdigest()


@pytest.fixture
def files(monkeypatch, tmp_path):
    """Manifeste qui pointe vers BODY, corpus et cache redirigés dans tmp_path."""
    (tmp_path / "manifest.json").write_text(json.dumps({"sha256": SHA}))
    monkeypatch.setattr(corpus, "MANIFEST", tmp_path / "manifest.json")
    monkeypatch.setattr(corpus, "CORPUS", tmp_path / "donnees" / "corpus.jsonl")
    return tmp_path


def test_download(files, monkeypatch):
    calls = []

    def fake_download(repo, filename, repo_type, revision):
        calls.append((repo, filename, revision))
        (files / "hf.jsonl").write_bytes(BODY)
        return str(files / "hf.jsonl")

    monkeypatch.setattr(eval_corpus, "hf_hub_download", fake_download)
    eval_corpus.download()
    assert calls == [(eval_corpus.REPO, "corpus.jsonl", f"sha256-{SHA}")]
    assert corpus.CORPUS.read_bytes() == BODY


def test_download_unpublished_version(files, monkeypatch):
    def missing(*args, **kwargs):
        # Construite sans réponse HTTP : seul son type compte ici.
        raise RevisionNotFoundError.__new__(RevisionNotFoundError)

    monkeypatch.setattr(eval_corpus, "hf_hub_download", missing)
    with pytest.raises(SystemExit, match="not published"):
        eval_corpus.download()


def test_download_refuses_another_corpus(files, monkeypatch):
    (files / "hf.jsonl").write_bytes(b"autre\n")
    monkeypatch.setattr(eval_corpus, "hf_hub_download", lambda *a, **k: str(files / "hf.jsonl"))
    with pytest.raises(SystemExit, match="does not match"):
        eval_corpus.download()


class MissingDataset:
    """HfApi d'un jeu de données inexistant : toute écriture fait échouer le test."""

    def repo_exists(self, repo, **kwargs):
        return False

    def __getattr__(self, name):
        raise AssertionError(f"publish ne doit rien écrire, appel à {name}")


def test_publish_never_creates_the_dataset(files, monkeypatch):
    corpus.CORPUS.parent.mkdir()
    corpus.CORPUS.write_bytes(BODY)
    monkeypatch.setattr(eval_corpus, "HfApi", MissingDataset)
    with pytest.raises(SystemExit, match="create it first"):
        eval_corpus.publish()


def test_publish_refuses_a_stale_manifest(files):
    corpus.CORPUS.parent.mkdir()
    corpus.CORPUS.write_bytes(b"autre\n")
    with pytest.raises(SystemExit, match="rebuild"):
        eval_corpus.publish()


class Account:
    """HfApi d'un compte connecté, avec un rôle donné dans l'organisation du dépôt."""

    role = "write"

    def whoami(self):
        return {"orgs": [{"name": eval_corpus.REPO.split("/")[0], "roleInOrg": self.role}]}

    def repo_exists(self, repo, **kwargs):
        return True


@pytest.mark.parametrize(
    ("git", "role", "message"),
    [
        ({"branch": "feature"}, "write", "from main"),
        ({"branch": "main", "status": " M README.md"}, "write", "from main"),
        ({"branch": "main", "auth": "fails"}, "write", "gh is missing"),
        ({"branch": "main"}, "read", "cannot write"),
    ],
)
def test_update_checks_prerequisites_before_building(git, role, message, monkeypatch):
    """Un prérequis manquant arrête update avant de reconstruire quoi que ce soit."""

    def fake_run(*command):
        if git.get(command[1]) == "fails":
            raise subprocess.CalledProcessError(1, command)
        return git.get(command[1], "")

    monkeypatch.setattr(eval_corpus, "run", fake_run)
    monkeypatch.setattr(eval_corpus, "HfApi", type("Api", (Account,), {"role": role}))
    monkeypatch.setattr(corpus, "main", lambda: pytest.fail("ne doit pas reconstruire"))
    with pytest.raises(SystemExit, match=message):
        eval_corpus.update()
