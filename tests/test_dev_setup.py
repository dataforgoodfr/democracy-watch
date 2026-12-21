import json
import os
import pty
import shlex
import shutil
import socket
import subprocess
import sys
from pathlib import Path
from secrets import token_urlsafe
from unittest.mock import Mock

import pytest

from backend.api.app import main
from backend.api.app.core.config import Settings

ROOT = Path(__file__).resolve().parents[1]
COLLECTIONS = {
    "/api/v0/dossiers",
    "/api/v0/textes",
    "/api/v0/articles",
    "/api/v0/amendements",
    "/api/v0/organes",
    "/api/v0/groupes_politiques",
    "/api/v0/personnes",
}


def test_docker_build_excludes_local_credentials():
    patterns = set((ROOT / ".dockerignore").read_text().splitlines())
    assert {".env", ".env.*", ".git/", ".venv/", "build/"}.issubset(patterns)


def test_openapi_document_does_not_access_database_or_export_secrets(monkeypatch):
    password = token_urlsafe(32)
    monkeypatch.setenv("API_PASSWORD", password)
    monkeypatch.setenv("DATA_PATH", "s3://example.invalid/clair.duckdb")
    engine = Mock(side_effect=AssertionError("Aucun accès DB autorisé"))
    monkeypatch.setattr(main, "open_database", engine)
    app = main.create_app(Settings(_env_file=None, DATA_PATH=None, API_PASSWORD=None))
    document = app.openapi()
    assert document["openapi"].startswith("3.1.")
    assert password not in json.dumps(document)
    assert "example.invalid" not in json.dumps(document)
    engine.assert_not_called()
    for path, methods in document["paths"].items():
        if path in COLLECTIONS:
            assert methods["get"]["security"] == [{"HTTPBearer": []}]
    assert COLLECTIONS.issubset(document["paths"])


@pytest.mark.skipif(shutil.which("make") is None, reason="GNU Make indisponible")
@pytest.mark.parametrize("compose", ["docker-compose", "docker compose"])
@pytest.mark.parametrize("directory", [ROOT, ROOT / "backend" / "api"])
def test_make_docker_workflow_is_explicit_and_non_destructive(compose, directory):
    result = subprocess.run(
        [
            "make",
            "--dry-run",
            "-f",
            str(ROOT / "Makefile"),
            f"COMPOSE={compose}",
            "docker-up",
            "docker-down",
        ],
        cwd=directory,
        capture_output=True,
        text=True,
        timeout=5,
        check=True,
    )
    output = result.stdout
    prefix = f'{compose} --env-file "{ROOT}/.env" -f "{ROOT}/backend/api/docker-compose.yml"'
    assert f"{prefix} up --build -d --wait api" in output
    assert f"{prefix} down" in output
    assert "down -v" not in output
    assert "pre-commit" not in output


@pytest.mark.skipif(shutil.which("docker-compose") is None, reason="Compose indisponible")
def test_compose_build_sources_resolve_from_compose_directory(tmp_path):
    env_file = tmp_path / "empty.env"
    env_file.write_text("")
    result = subprocess.run(
        [
            "docker-compose",
            "--env-file",
            str(env_file),
            "-f",
            str(ROOT / "backend/api/docker-compose.yml"),
            "config",
            "--no-interpolate",
            "--format",
            "json",
        ],
        cwd=ROOT / "backend" / "api",
        capture_output=True,
        text=True,
        timeout=15,
        check=True,
    )
    build = json.loads(result.stdout)["services"]["api"]["build"]
    context = Path(build["context"])
    assert context == ROOT
    dockerfile = context / build["dockerfile"]
    assert dockerfile.is_file()
    for line in dockerfile.read_text().splitlines():
        if line.startswith("COPY ") and "--from=" not in line:
            for source in shlex.split(line)[1:-1]:
                assert (context / source).exists(), f"Source Docker absente : {source}"


CHECK_PORTS = ROOT / "backend" / "api" / "scripts" / "check_ports.sh"
OFFER_STOP = ROOT / "backend" / "api" / "scripts" / "offer_stop.sh"
WITH_PG_TUNNEL = ROOT / "backend" / "api" / "scripts" / "with_pg_tunnel.sh"
LISTENER = (
    "import socket, sys, time\n"
    "s = socket.socket()\n"
    "s.bind(('127.0.0.1', 0))\n"
    "s.listen()\n"
    "print(s.getsockname()[1], flush=True)\n"
    "time.sleep(30)\n"
)


@pytest.fixture
def listener():
    """Processus jetable qui écoute sur un port libre choisi par le système."""
    process = subprocess.Popen([sys.executable, "-c", LISTENER], stdout=subprocess.PIPE, text=True)
    assert process.stdout is not None
    port = int(process.stdout.readline())
    yield process, port
    process.kill()
    process.wait()


def run_script(script, *args, answer=None):
    """Lance le script sans Docker, avec un pseudo-terminal si une réponse est fournie."""
    env = {**os.environ, "DOCKER": "absent-docker"}
    if answer is None:
        return subprocess.run(
            [script, *args],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            env=env,
            timeout=15,
        )
    master, slave = pty.openpty()
    try:
        os.write(master, answer.encode() + b"\n")
        return subprocess.run(
            [script, *args], stdin=slave, capture_output=True, text=True, env=env, timeout=15
        )
    finally:
        os.close(master)
        os.close(slave)


needs_lsof = pytest.mark.skipif(shutil.which("lsof") is None, reason="lsof indisponible")


@needs_lsof
def test_check_ports_accepts_free_port(listener):
    process, port = listener
    process.kill()
    process.wait()
    assert run_script(CHECK_PORTS, str(port)).returncode == 0


@needs_lsof
@pytest.mark.parametrize("answer", [None, "n", ""])
def test_check_ports_keeps_process_without_consent(listener, answer):
    process, port = listener
    result = run_script(CHECK_PORTS, str(port), answer=answer)
    assert result.returncode == 1
    assert f"Port {port} occupé par" in result.stdout
    assert "abandon" in result.stderr
    assert process.poll() is None


@needs_lsof
@pytest.mark.parametrize("answer", ["o", "oui", "y"])
def test_check_ports_stops_process_with_consent(listener, answer):
    process, port = listener
    result = run_script(CHECK_PORTS, str(port), answer=answer)
    assert result.returncode == 0
    assert process.wait(timeout=5) is not None


@pytest.mark.skipif(shutil.which("make") is None, reason="GNU Make indisponible")
@pytest.mark.parametrize(
    ("target", "arguments"),
    [
        ("dev", "8000"),
        ("docker-up", "--ignore-project api 8000"),
    ],
)
def test_make_targets_check_ports_first(target, arguments):
    result = subprocess.run(
        ["make", "--dry-run", "-f", str(ROOT / "Makefile"), target],
        capture_output=True,
        text=True,
        timeout=5,
        check=True,
    )
    first, *_ = result.stdout.splitlines()
    assert first == f'"{CHECK_PORTS}" {arguments}'


@pytest.mark.parametrize(("answer", "stopped"), [(None, False), ("n", False), ("o", True)])
def test_offer_stop_runs_stop_command_only_with_consent(tmp_path, answer, stopped):
    marker = tmp_path / "stopped"
    result = run_script(OFFER_STOP, "touch", str(marker), answer=answer)
    assert result.returncode == 0
    assert marker.exists() is stopped


@pytest.mark.parametrize("answer", [None, "n"])
def test_offer_stop_keeps_server_attached_without_consent(answer):
    result = run_script(OFFER_STOP, "--run", sys.executable, "-c", "print('fini')", answer=answer)
    assert result.returncode == 0
    assert "fini" in result.stdout


def test_offer_stop_kills_server_with_consent():
    # Un serveur survivant garderait la sortie ouverte : subprocess.run dépasserait le délai.
    result = run_script(OFFER_STOP, "--run", sys.executable, "-c", LISTENER, answer="o")
    assert result.returncode == 0


@pytest.mark.skipif(shutil.which("make") is None, reason="GNU Make indisponible")
@pytest.mark.parametrize(
    ("target", "arguments", "suffix"),
    [
        ("dev", "--run uv", "--reload"),
        ("docker-up", "docker-compose", " stop api"),
    ],
)
def test_make_server_targets_offer_stop(target, arguments, suffix):
    result = subprocess.run(
        ["make", "--dry-run", "-f", str(ROOT / "Makefile"), target],
        capture_output=True,
        text=True,
        timeout=5,
        check=True,
    )
    *_, last = result.stdout.splitlines()
    # dev passe d'abord par with_pg_tunnel.sh (tunnel du catalogue DuckLake en local).
    assert f'"{OFFER_STOP}" {arguments}' in last
    assert last.endswith(suffix)


@pytest.mark.skipif(shutil.which("make") is None, reason="GNU Make indisponible")
@pytest.mark.parametrize(
    ("target", "command"),
    [
        ("dev", "uvicorn backend.api.app.main:app"),
        ("check-connections", "python -m backend.api.scripts.check_connections"),
    ],
)
def test_make_env_targets_load_env_file_through_uv(target, command):
    # uv résout les références $PGUSER… du .env et échoue clairement s'il manque.
    result = subprocess.run(
        ["make", "--dry-run", "-f", str(ROOT / "Makefile"), target],
        capture_output=True,
        text=True,
        timeout=5,
        check=True,
    )
    # uv casse les chemins --env-file avec espaces : le Makefile passe un chemin relatif.
    assert f"run --env-file .env {command}" in result.stdout


def test_make_dev_opens_pg_tunnel_around_server():
    result = subprocess.run(
        ["make", "--dry-run", "-f", str(ROOT / "Makefile"), "dev"],
        capture_output=True,
        text=True,
        timeout=5,
        check=True,
    )
    assert f'"{WITH_PG_TUNNEL}" "{OFFER_STOP}" --run' in result.stdout


@pytest.mark.skipif(shutil.which("make") is None, reason="GNU Make indisponible")
def test_make_help_lists_every_phony_target_once():
    makefile = (ROOT / "Makefile").read_text()
    declaration = makefile.split(".PHONY:", 1)[1].split("\n\n", 1)[0]
    phony = declaration.replace("\\", " ").split()
    result = subprocess.run(
        ["make", "-f", str(ROOT / "Makefile"), "help"],
        capture_output=True,
        text=True,
        timeout=5,
        check=True,
    )
    listed = [line.split()[0] for line in result.stdout.splitlines() if line.startswith("  ")]
    assert sorted(listed) == sorted(phony)


def test_pg_tunnel_restarts_kubectl_when_it_dies(tmp_path):
    # Copie du script dans une arborescence factice : il lit le .env deux niveaux plus haut.
    scripts = tmp_path / "backend" / "api" / "scripts"
    scripts.mkdir(parents=True)
    script = scripts / "with_pg_tunnel.sh"
    shutil.copy(WITH_PG_TUNNEL, script)
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    (tmp_path / ".env").write_text(
        f"DATA_PATH=\nDUCKLAKE_PG_HOST=localhost\nDUCKLAKE_PG_PORT={port}\n"
    )
    calls = tmp_path / "calls"
    fake = tmp_path / "bin"
    fake.mkdir()
    # Premier appel : meurt aussitôt ; les suivants écoutent sur le port comme le vrai tunnel.
    (fake / "kubectl").write_text(
        f"#!/bin/sh\necho x >> '{calls}'\n"
        f"[ \"$(wc -l < '{calls}')\" -eq 1 ] && exit 1\n"
        f"exec '{sys.executable}' -c \"import socket,time;s=socket.socket();"
        f"s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);s.bind(('127.0.0.1',{port}));"
        f's.listen();time.sleep(30)"\n'
    )
    (fake / "kubectl").chmod(0o755)
    env = {**os.environ, "PATH": f"{fake}:{os.environ['PATH']}"}
    # La commande voit le tunnel relancé (nc -z) ; le script le ferme ensuite.
    result = subprocess.run(
        [script, "sh", "-c", f"nc -z 127.0.0.1 {port} && echo tunnel-ok"],
        capture_output=True,
        text=True,
        env=env,
        timeout=15,
    )
    assert "tunnel-ok" in result.stdout
    assert len(calls.read_text().splitlines()) == 2


def _pg_tunnel_setup(tmp_path):
    """Copie le script dans une arborescence factice avec un .env local ; renvoie le script."""
    scripts = tmp_path / "backend" / "api" / "scripts"
    scripts.mkdir(parents=True)
    script = scripts / "with_pg_tunnel.sh"
    shutil.copy(WITH_PG_TUNNEL, script)
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    (tmp_path / ".env").write_text(
        f"DATA_PATH=\nDUCKLAKE_PG_HOST=localhost\nDUCKLAKE_PG_PORT={port}\n"
    )
    return script


def test_pg_tunnel_gives_up_when_kubectl_keeps_failing(tmp_path):
    script = _pg_tunnel_setup(tmp_path)
    calls = tmp_path / "calls"
    fake = tmp_path / "bin"
    fake.mkdir()
    # kubectl meurt aussitôt à chaque appel (pas connecté, service absent...).
    (fake / "kubectl").write_text(
        f"#!/bin/sh\necho x >> '{calls}'\necho 'error: You must be logged in' >&2\nexit 1\n"
    )
    (fake / "kubectl").chmod(0o755)
    env = {**os.environ, "PATH": f"{fake}:{os.environ['PATH']}"}
    result = subprocess.run(
        [script, "sh", "-c", "echo commande-lancee"],
        capture_output=True,
        text=True,
        env=env,
        timeout=20,
    )
    # La commande tourne quand même ; kubectl n'est plus relancé après 5 échecs rapides.
    assert "commande-lancee" in result.stdout
    assert len(calls.read_text().splitlines()) == 5
    assert result.stderr.count("échoue en boucle") == 1
    assert "You must be logged in" in result.stderr


def test_pg_tunnel_reports_missing_kubectl(tmp_path):
    script = _pg_tunnel_setup(tmp_path)
    minimal_path = "/usr/bin:/bin"
    if shutil.which("kubectl", path=minimal_path):
        pytest.skip("kubectl présent dans le PATH minimal")
    env = {**os.environ, "PATH": minimal_path}
    result = subprocess.run(
        [script, "sh", "-c", "echo commande-lancee"],
        capture_output=True,
        text=True,
        env=env,
        timeout=10,
    )
    assert "commande-lancee" in result.stdout
    assert "kubectl introuvable" in result.stderr
