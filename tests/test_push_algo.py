"""push_algo dans un vrai repo git jetable, avec un distant local ; ni évaluation, ni GitHub."""

import shutil
import subprocess
from pathlib import Path

import pytest

from scripts import push_algo

ROOT = Path(__file__).resolve().parents[1]
ALGO = Path("projection/algorithms/regex_v1/__init__.py")
SHARED = Path("projection/algorithms/base.py")


def git(*args):
    done = subprocess.run(["git", *args], capture_output=True, encoding="utf-8", check=True)
    return done.stdout.strip()


@pytest.fixture
def evaluated(tmp_path, monkeypatch):
    """Repo sur une branche de travail, avec une modif de regex_v1 ; renvoie les algos évalués."""
    config = {
        "user.name": "test",
        "user.email": "test@example.org",
        "commit.gpgsign": "false",
        "core.hooksPath": "/dev/null",
        "init.defaultBranch": "main",
    }
    monkeypatch.setenv("GIT_CONFIG_COUNT", str(len(config)))
    for i, (key, value) in enumerate(config.items()):
        monkeypatch.setenv(f"GIT_CONFIG_KEY_{i}", key)
        monkeypatch.setenv(f"GIT_CONFIG_VALUE_{i}", value)
    # Un hook git qui lance pytest définit ces variables : elles viseraient le vrai repo
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        monkeypatch.delenv(name, raising=False)

    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.chdir(repo)
    git("init", "--bare", str(tmp_path / "remote.git"))
    git("init")
    git("remote", "add", "origin", str(tmp_path / "remote.git"))
    for path in (ALGO, SHARED):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x = 1\n", encoding="utf-8")
    git("add", ".")
    git("commit", "-m", "base")
    git("switch", "-c", "epic-3/essai")
    ALGO.write_text("x = 2\n", encoding="utf-8")

    calls = []
    monkeypatch.setattr(push_algo.evaluation, "main", calls.append)
    monkeypatch.setattr(push_algo, "has_open_pr", lambda branch: False)
    return calls


def test_commits_and_pushes_the_folder(evaluated, capsys):
    Path("notes.txt").write_text("hors du dossier\n", encoding="utf-8")
    git("add", "notes.txt")
    ALGO.with_name("brouillon.md").write_text("non suivi\n", encoding="utf-8")
    ALGO.with_name("données.json").write_text("{}\n", encoding="utf-8")
    git("add", str(ALGO.with_name("données.json")))

    push_algo.main(["regex_v1", "gère l'alinéa"])

    assert evaluated == [["regex_v1"]]
    assert git("log", "-1", "--format=%s", "origin/epic-3/essai") == "regex_v1 : gère l'alinéa"
    committed = git("show", "--name-only", "--format=", "-z", "HEAD").split("\0")
    assert set(committed) - {""} == {str(ALGO), str(ALGO.with_name("données.json"))}
    assert git("diff", "--cached", "--name-only") == "notes.txt"  # resté tel quel
    out = capsys.readouterr().out
    assert "brouillon.md" in out
    assert "gh pr create --draft" in out


@pytest.mark.parametrize(
    ("prepare", "arguments", "error"),
    [
        (lambda: None, ["regex_v1", " "], "cannot be empty"),
        (lambda: None, ["inconnu", "essai"], "inconnu"),
        (lambda: git("switch", "main"), ["regex_v1", "essai"], "Switch to a branch"),
        (lambda: git("switch", "--detach"), ["regex_v1", "essai"], "Switch to a branch"),
        (lambda: SHARED.write_text("x = 3\n"), ["regex_v1", "essai"], "base.py"),
        (lambda: git("restore", "."), ["regex_v1", "essai"], "Nothing to commit"),
    ],
)
def test_refuses_before_evaluating(evaluated, prepare, arguments, error):
    prepare()
    before = git("rev-parse", "HEAD")
    with pytest.raises(SystemExit, match=error):
        push_algo.main(arguments)
    assert evaluated == []
    assert git("rev-parse", "HEAD") == before


def test_failed_evaluation_commits_nothing(evaluated, monkeypatch):
    def crash(argv):
        raise ValueError("boum")

    before = git("rev-parse", "HEAD")
    monkeypatch.setattr(push_algo.evaluation, "main", crash)
    with pytest.raises(ValueError, match="boum"):
        push_algo.main(["regex_v1", "essai"])
    assert git("rev-parse", "HEAD") == before


def test_failed_push_keeps_the_commit(evaluated):
    git("remote", "set-url", "origin", "absent")
    with pytest.raises(SystemExit, match="push failed"):
        push_algo.main(["regex_v1", "essai"])
    assert git("log", "-1", "--format=%s") == "regex_v1 : essai"


@pytest.mark.skipif(shutil.which("make") is None, reason="GNU Make indisponible")
def test_make_passes_the_message_untouched(tmp_path):
    # Un faux uv affiche ses arguments, un par ligne
    fake = tmp_path / "uv"
    fake.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n', encoding="utf-8")
    fake.chmod(0o755)
    message = 'gère l\'alinéa « 2 » ; "mots" `id`'
    command = ["make", "-f", str(ROOT / "Makefile"), "push-algo", f"UV={fake}"]
    done = subprocess.run(
        [*command, "algo=regex_v1", f"m={message}"],
        capture_output=True,
        encoding="utf-8",
        check=True,
    )
    assert done.stdout.splitlines()[-2:] == ["regex_v1", message]
