"""push_algo dans un vrai repo git jetable, avec un distant local ; ni évaluation, ni GitHub."""

import json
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
    git("push", "origin", "main")
    git("switch", "-c", "epic-3/essai")
    ALGO.write_text("x = 2\n", encoding="utf-8")

    calls = []

    def evaluate(argv):
        """Écrit les scores comme le fait run.py ; le premier essai vaut 0.1, puis 0.2…"""
        algorithm, option, path = argv
        calls.append(algorithm)
        assert option == "--jsonl"
        value = len(calls) / 10
        scores = {"identical": value, "presence": 0.9, "words_f1": 0.8}
        rows = [
            {"subset": "all", "version": "2aea42ae", **dict.fromkeys(scores, 0.0)},
            {"subset": "changed", "version": "2aea42ae", **scores},
        ]
        Path(path).write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")

    monkeypatch.setattr(push_algo.evaluation, "main", evaluate)
    monkeypatch.setattr(push_algo, "has_open_pr", lambda branch: False)
    return calls


def test_commits_and_pushes_the_folder(evaluated, capsys):
    Path("notes.txt").write_text("hors du dossier\n", encoding="utf-8")
    git("add", "notes.txt")
    ALGO.with_name("brouillon.md").write_text("non suivi\n", encoding="utf-8")
    ALGO.with_name("données.json").write_text("{}\n", encoding="utf-8")
    git("add", str(ALGO.with_name("données.json")))

    push_algo.main(["regex_v1", "gère l'alinéa"])

    assert evaluated == ["regex_v1"]
    assert git("log", "-1", "--format=%s", "origin/epic-3/essai") == "regex_v1 : gère l'alinéa"
    score = "corpus=2aea42ae identical=0.1000 presence=0.9000 words_f1=0.8000"
    assert git("log", "-1", "--format=%b") == f"Score-dev: {score}"
    committed = git("show", "--name-only", "--format=", "-z", "HEAD").split("\0")
    assert set(committed) - {""} == {str(ALGO), str(ALGO.with_name("données.json"))}
    assert git("diff", "--cached", "--name-only") == "notes.txt"  # resté tel quel
    out = capsys.readouterr().out
    assert "brouillon.md" in out
    assert "gh pr create --draft" in out


def test_shows_every_version_of_the_branch(evaluated, capsys):
    push_algo.main(["regex_v1", "premier"])
    assert "vs previous" not in capsys.readouterr().out

    ALGO.write_text("x = 3\n", encoding="utf-8")
    git("commit", "-am", "commit à la main")
    SHARED.write_text("x = 3\n", encoding="utf-8")
    git("commit", "-am", "autre fichier")
    ALGO.write_text("x = 4\n", encoding="utf-8")
    push_algo.main(["regex_v1", "second"])

    table = capsys.readouterr().out.split("Versions of regex_v1")[1].splitlines()
    rows = [line.split() for line in table[2:6]]
    assert rows[0][1:] == ["0.1000", "0.9000", "0.8000", "premier"]
    assert rows[1][1:] == ["-", "-", "-", "commit", "à", "la", "main"]
    assert rows[2][1:] == ["0.2000", "0.9000", "0.8000", "second"]
    assert rows[3] == ["vs", "previous", "+0.1000", "+0.0000", "+0.0000"]


def test_no_gap_between_two_corpora(evaluated, capsys):
    old = "Score-dev: corpus=ancien identical=0.5 presence=0.5 words_f1=0.5"
    git("commit", "-am", "regex_v1 : avant", "-m", old)
    ALGO.write_text("x = 3\n", encoding="utf-8")
    push_algo.main(["regex_v1", "après"])
    out = capsys.readouterr().out
    assert "avant" in out
    assert "vs previous" not in out


@pytest.mark.parametrize(
    ("prepare", "arguments", "error"),
    [
        (lambda: None, ["regex_v1", " "], "cannot be empty"),
        (lambda: None, ["inconnu", "essai"], "inconnu"),
        (lambda: git("switch", "main"), ["regex_v1", "essai"], "Switch to a branch"),
        (lambda: git("switch", "--detach"), ["regex_v1", "essai"], "Switch to a branch"),
        (lambda: SHARED.write_text("x = 3\n"), ["regex_v1", "essai"], "base.py"),
        (lambda: git("restore", "."), ["regex_v1", "essai"], "Nothing to commit"),
        (lambda: ALGO.with_name("aide.py").touch(), ["regex_v1", "essai"], "aide.py"),
        (
            lambda: git("update-ref", "-d", "refs/remotes/origin/main"),
            ["regex_v1", "essai"],
            "git fetch",
        ),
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


def test_failed_commit_pushes_nothing(evaluated, monkeypatch, tmp_path):
    hook = tmp_path / "hooks" / "pre-commit"
    hook.parent.mkdir()
    hook.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    hook.chmod(0o755)
    monkeypatch.setenv("GIT_CONFIG_VALUE_3", str(hook.parent))  # core.hooksPath
    with pytest.raises(SystemExit, match="Commit failed"):
        push_algo.main(["regex_v1", "essai"])
    assert git("ls-remote", "origin", "epic-3/essai") == ""


@pytest.mark.parametrize(
    "trailer", ["", "corpus=x", "identical=1", "corpus=x identical=? presence=1 words_f1=1"]
)
def test_unreadable_score(trailer):
    assert push_algo.read_score(trailer) is None


@pytest.mark.parametrize(
    ("command", "expected"),
    [("echo '[{}]'", True), ("echo '[]'", False), ("exit 1", False), (None, False)],
)
def test_has_open_pr(monkeypatch, tmp_path, command, expected):
    """Un faux gh, ou aucun."""
    if command:
        (tmp_path / "gh").write_text(f"#!/bin/sh\n{command}\n", encoding="utf-8")
        (tmp_path / "gh").chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    assert push_algo.has_open_pr("epic-3/essai") is expected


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
    message = '-gère l\'alinéa « 2 » ; "mots" `id`'
    command = ["make", "-f", str(ROOT / "Makefile"), "push-algo", f"UV={fake}"]
    done = subprocess.run(
        [*command, "algo=regex_v1", f"m={message}"],
        capture_output=True,
        encoding="utf-8",
        check=True,
    )
    assert done.stdout.splitlines()[-3:] == ["--", "regex_v1", message]
