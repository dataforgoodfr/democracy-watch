"""Teste le formatage après commit dans un dépôt jetable, avec de faux formateurs."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/hooks/post_commit.py"


@pytest.fixture
def repo(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    bin_dir = tmp_path / "bin"
    root.mkdir()
    bin_dir.mkdir()
    # Chaque faux formateur ajoute une ligne aux fichiers reçus, une seule fois.
    for name in ("ruff", "sqruff"):
        tool = bin_dir / name
        tool.write_text(
            f'#!/bin/sh\nfor f; do [ -f "$f" ] && ! grep -q {name} "$f" && echo {name} >> "$f"; '
            "done\nexit 0\n"
        )
        tool.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{who}_NAME", "test")
        monkeypatch.setenv(f"GIT_{who}_EMAIL", "test@example.org")
    monkeypatch.chdir(root)
    git("init", "-q", "-b", "work")
    return root


def git(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout


def commit(*names: str) -> None:
    for name in names:
        path = Path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x\n")
    git("add", "-A")
    git("commit", "-q", "-m", "test")


def hook() -> str:
    return subprocess.run(
        [sys.executable, SCRIPT], check=True, capture_output=True, text=True
    ).stdout


def test_formats_last_commit_without_committing(repo):
    sql = "pipeline/sql/20_model/q.sql"
    legacy = [f"pipeline/sql/{d}/q.sql" for d in ("adapters", "checks", "model")]
    commit("a b.py", sql, *legacy, "autre.sql", "frontend/app.ts")
    head = git("rev-parse", "HEAD")
    output = hook()
    assert git("rev-parse", "HEAD") == head
    assert git("diff", "--name-only").splitlines() == ["a b.py", sql]
    assert (
        "git commit -m 'style: reformate les fichiers du dernier commit' -- "
        f"'a b.py' {sql}" in output
    )
    assert "prettier ignoré" in output


def test_silent_when_nothing_changes(repo):
    commit("notes.txt")
    assert hook() == ""


@pytest.mark.parametrize("state", ["merge", "rebase"])
def test_skips_merge_and_rebase(repo, state):
    commit("a.py")
    if state == "merge":
        git("checkout", "-q", "-b", "autre")
        commit("b.py")
        git("checkout", "-q", "work")
        git("merge", "-q", "--no-ff", "autre")
    else:
        Path(".git/rebase-merge").mkdir()
    assert hook() == ""
    assert git("status", "--porcelain") == ""
