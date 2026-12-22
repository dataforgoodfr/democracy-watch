"""Teste l’installation du frontend avec de faux npm/node, sans réseau ni vrai npm."""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CI = "--prefix frontend ci --ignore-scripts"
PREPARE = "--prefix frontend exec -- nuxt prepare"
CHROMIUM = "--prefix frontend exec -- playwright install chromium"


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "calls"
    for name in ("dirname", "sed", "sh"):
        source = shutil.which(name)
        assert source
        (bin_dir / name).symlink_to(source)
    monkeypatch.setenv("PATH", str(bin_dir))
    monkeypatch.setenv("LOG", str(log))
    monkeypatch.delenv("DW_INSTALL_CHROMIUM", raising=False)

    def tool(name, body):
        path = bin_dir / name
        path.write_text("#!/bin/sh\nset -eu\n" + body + "\n")
        path.chmod(0o755)

    def npm():
        tool("npm", 'printf "npm %s\\n" "$*" >> "$LOG"')

    def node(version="v26.1.0"):
        tool("node", f'echo "{version}"')

    def run(*args, answer=""):
        result = subprocess.run(
            ["/bin/sh", str(ROOT / "scripts/frontend_install.sh"), *args],
            input=answer,
            text=True,
            capture_output=True,
            timeout=10,
        )
        calls = log.read_text().splitlines() if log.exists() else []
        return result, calls

    return tool, npm, node, run


def test_no_npm(sandbox):
    _, _, node, run = sandbox
    node()
    result, calls = run()
    assert result.returncode == 0
    assert not calls
    assert "Node 26+" in result.stdout


@pytest.mark.parametrize("name", ["bun", "pnpm"])
def test_only_bun_or_pnpm(sandbox, name):
    tool, _, _, run = sandbox
    tool(name, 'echo "installeur inattendu" >> "$LOG"')
    result, calls = run()
    assert result.returncode == 0
    assert not calls
    assert "Node 26+" in result.stdout
    assert "pas pris en charge" in result.stdout


def test_old_node_warns_but_installs(sandbox):
    _, npm, node, run = sandbox
    npm()
    node("v24.0.0")
    result, calls = run("--no")
    assert result.returncode == 0
    assert "Node 26+" in result.stderr
    assert calls == [f"npm {CI}", f"npm {PREPARE}"]


@pytest.mark.parametrize(
    ("args", "answer", "env", "downloaded"),
    [
        ((), "o\n", None, True),
        ((), "n\n", None, False),
        ((), "", None, False),  # pas de terminal ni de réponse
        (("--yes",), "", None, True),
        (("--no",), "o\n", None, False),
        ((), "", "1", True),
        ((), "o\n", "0", False),
    ],
)
def test_chromium_choice(sandbox, monkeypatch, args, answer, env, downloaded):
    _, npm, node, run = sandbox
    npm()
    node()
    if env:
        monkeypatch.setenv("DW_INSTALL_CHROMIUM", env)
    result, calls = run(*args, answer=answer)
    assert result.returncode == 0, result.stderr
    assert calls[:2] == [f"npm {CI}", f"npm {PREPARE}"]
    assert (f"npm {CHROMIUM}" in calls) == downloaded
    assert len(calls) == (3 if downloaded else 2)


def test_unknown_option(sandbox):
    _, npm, node, run = sandbox
    npm()
    node()
    result, calls = run("--bizarre")
    assert result.returncode == 2
    assert not calls
