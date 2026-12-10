"""Teste l’amorçage des hooks sans réseau ni modification du dépôt Git."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
MANAGERS = ["uv", "npm", "pnpm", "bun"]
INSTALLS = ["tool install prek", "install -g @j178/prek", "add -g @j178/prek"]
HOOKS = "install --hook-type pre-commit --hook-type post-commit --hook-type pre-push"


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    home = tmp_path / "home"
    home.mkdir()
    temp = tmp_path / "temp"
    temp.mkdir()
    log = tmp_path / "calls"
    for name in ("dirname", "mktemp", "rm", "cp", "chmod", "sh", "bash", "unzip"):
        source = shutil.which(name)
        assert source
        (bin_dir / name).symlink_to(source)
    for key, value in {
        "PATH": bin_dir,
        "HOME": home,
        "TMPDIR": temp,
        "LOG": log,
        "BIN_DIR": home / "tools" / "bin",
        "FAIL": "0",
    }.items():
        monkeypatch.setenv(key, str(value))
    Path(os.environ["BIN_DIR"]).mkdir(parents=True)

    def tool(name, body):
        path = bin_dir / name
        path.write_text("#!/bin/sh\nset -eu\n" + body + "\n")
        path.chmod(0o755)
        return path

    seed = tool("seed", 'printf "prek %s|%s\\n" "$*" "$PWD" >> "$LOG"')
    monkeypatch.setenv("SEED", str(seed))
    manager_body = (
        'printf "%s %s\\n" "${0##*/}" "$*" >> "$LOG"\n'
        'case "$*" in\n'
        '  "tool dir --bin"|"bin -g"|"pm bin -g") printf "%s\\n" "$BIN_DIR" ;;\n'
        '  "prefix -g") printf "%s\\n" "${BIN_DIR%/bin}" ;;\n'
        '  *) [ "$FAIL" = 0 ] || exit 9; cp "$SEED" "$BIN_DIR/prek" ;;\n'
        "esac"
    )

    def run(answer="", make=False):
        command = (
            ["/usr/bin/make", "-C", str(ROOT), "setup"]
            if make
            else ["/bin/sh", str(ROOT / "scripts/hooks/setup.sh")]
        )
        result = subprocess.run(
            command, cwd=tmp_path, input=answer, text=True, capture_output=True, timeout=10
        )
        calls = log.read_text().splitlines() if log.exists() else []
        return result, calls

    return tool, run, manager_body, temp


def test_existing_prek_and_make_target(sandbox):
    tool, run, _, _ = sandbox
    tool("prek", 'printf "prek %s|%s\\n" "$*" "$PWD" >> "$LOG"')
    tool("uv", "exit 99")
    result, calls = run(make=True)
    assert result.returncode == 0, result.stderr
    assert calls == [f"prek {HOOKS}|{ROOT}"]


@pytest.mark.parametrize("index", range(4))
@pytest.mark.parametrize("fail", [False, True])
def test_manager_priority_and_failure(sandbox, monkeypatch, index, fail):
    tool, run, body, _ = sandbox
    for name in MANAGERS[index:]:
        tool(name, body)

    monkeypatch.setenv("FAIL", "1" if fail else "0")
    result, calls = run()
    expected = INSTALLS[index] if index < 3 else INSTALLS[1]
    assert calls[0] == f"{MANAGERS[index]} {expected}"
    assert (result.returncode != 0) == fail
    assert (f"prek {HOOKS}|{ROOT}" in calls) != fail
    assert all(call.startswith((MANAGERS[index] + " ", "prek ")) for call in calls)


@pytest.mark.parametrize("answer", ["", "cancel\n", "3\n", "invalide\n"])
def test_no_manager_refusal_or_eof(sandbox, answer):
    tool, run, _, _ = sandbox
    tool("curl", 'echo "réseau inattendu" >> "$LOG"; exit 99')
    result, calls = run(answer)
    assert result.returncode != 0
    assert not calls
    assert "officiel" in result.stdout


@pytest.mark.parametrize("manager", ["uv", "bun"])
@pytest.mark.parametrize("failure", ["", "download", "installer"])
def test_official_installer(sandbox, monkeypatch, manager, failure):
    tool, run, body, temp = sandbox
    source = tool("manager-source", body)
    destination = Path.home() / (".local/bin/uv" if manager == "uv" else ".bun/bin/bun")
    destination.parent.mkdir(parents=True)
    bootstrap = tool(
        "bootstrap", "exit 8" if failure == "installer" else f'cp "{source}" "{destination}"'
    )
    monkeypatch.setenv("BIN_DIR", str(destination.parent))
    monkeypatch.setenv("BOOTSTRAP", str(bootstrap))
    tool(
        "curl",
        'printf "curl %s\\n" "$*" >> "$LOG"\n'
        + (
            "exit 7"
            if failure == "download"
            else 'while [ "$1" != -o ]; do shift; done\ncp "$BOOTSTRAP" "$2"'
        ),
    )
    result, calls = run(manager + "\n")
    url = "https://astral.sh/uv/install.sh" if manager == "uv" else "https://bun.com/install"
    assert calls, (result.stdout, result.stderr)
    assert url in calls[0]
    assert (result.returncode != 0) == bool(failure)
    assert (f"prek {HOOKS}|{ROOT}" in calls) != bool(failure)
    assert not list(temp.iterdir())
