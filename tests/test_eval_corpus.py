"""Corpus sur Hugging Face, sans réseau : l'API Hugging Face est remplacée par monkeypatch."""

import hashlib
import json
import subprocess

import pytest
from huggingface_hub.errors import RevisionNotFoundError

from projection.eval import corpus
from scripts import eval_corpus

BODIES = {"dev": b'{"id": "D1"}\n', "test": b'{"id": "D2"}\n'}
SHAS = {split: hashlib.sha256(body).hexdigest() for split, body in BODIES.items()}
MANIFEST = {"nom": "corpus_x", "date": "2026-12-01", "version": "abcdef0123", "sha256": SHAS}


@pytest.fixture
def files(monkeypatch, tmp_path):
    """Manifeste qui pointe vers BODIES, fichiers du corpus redirigés dans tmp_path."""
    (tmp_path / "manifest.json").write_text(json.dumps(MANIFEST))
    monkeypatch.setattr(corpus, "MANIFEST", tmp_path / "manifest.json")
    corpora = {split: tmp_path / "donnees" / f"{split}.jsonl" for split in corpus.SPLITS}
    monkeypatch.setattr(corpus, "CORPORA", corpora)
    return tmp_path


@pytest.mark.parametrize("split", corpus.SPLITS)
def test_download(files, monkeypatch, split):
    """Seul le split demandé est téléchargé, dans la version du manifeste."""
    calls = []

    def fake_download(repo, filename, repo_type, revision):
        calls.append((repo, filename, revision))
        (files / "hf.jsonl").write_bytes(BODIES[filename.split("/")[1].removesuffix(".jsonl")])
        return str(files / "hf.jsonl")

    monkeypatch.setattr(eval_corpus, "hf_hub_download", fake_download)
    eval_corpus.main(["download", "--split", split])
    assert calls == [(eval_corpus.REPO, f"corpus_x/{split}.jsonl", "corpus_x-2026-12-01-abcdef01")]
    assert [p.name for p in (files / "donnees").iterdir()] == [f"{split}.jsonl"]
    assert corpus.CORPORA[split].read_bytes() == BODIES[split]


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


def write_built(files, bodies):
    (files / "donnees").mkdir()
    for split, body in bodies.items():
        corpus.CORPORA[split].write_bytes(body)


def test_publish_never_creates_the_dataset(files, monkeypatch):
    write_built(files, BODIES)
    monkeypatch.setattr(eval_corpus, "HfApi", MissingDataset)
    with pytest.raises(SystemExit, match="create it first"):
        eval_corpus.publish()


class RecordingApi:
    """HfApi d'un jeu de données existant, qui note les fichiers envoyés et l'étiquette."""

    sent: dict = {}

    def repo_exists(self, repo, **kwargs):
        return True

    def create_commit(self, repo, operations, **kwargs):
        RecordingApi.sent["files"] = sorted(op.path_in_repo for op in operations)
        return type("Commit", (), {"oid": "c0ffee"})()

    def create_tag(self, repo, tag, revision, **kwargs):
        RecordingApi.sent["tag"] = (tag, revision)


def test_publish_in_the_corpus_folder(files, monkeypatch):
    """Les fichiers vont dans le dossier du corpus, la version a une étiquette lisible."""
    write_built(files, BODIES)
    monkeypatch.setattr(eval_corpus, "HfApi", RecordingApi)
    eval_corpus.publish()
    assert RecordingApi.sent == {
        "files": ["corpus_x/dev.jsonl", "corpus_x/manifest.json", "corpus_x/test.jsonl"],
        "tag": ("corpus_x-2026-12-01-abcdef01", "c0ffee"),
    }


def test_publish_refuses_a_stale_manifest(files):
    write_built(files, {**BODIES, "test": b"autre\n"})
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
