"""Comment Python parle à leximpact : un processus Node gardé ouvert, une ligne JSON par requête.

build.mjs bundle bridge.mjs avec les sources d'un clone de leximpact-legi-ui (rien n'est recopié) ;
bridge.mjs lit {html, input} sur stdin et répond {status, html, reason} sur stdout.
"""

import atexit
import hashlib
import json
import os
import subprocess
from pathlib import Path

BRIDGE_DIR = Path(__file__).parent  # là où sont bridge.mjs et build.mjs
BUILD_DIR = BRIDGE_DIR / ".build"  # les bundles construits, hors git
MIN_NODE_MAJOR_VERSION = 26
# Le statut de la réponse du pont quand leximpact a appliqué l'amendement.
PROJECTED = "projected"


def get_leximpact_dir() -> Path | None:
    """Le clone de leximpact-legi-ui (LEXIMPACT_LEGI_UI_DIR), ou None s'il n'est pas configuré."""
    leximpact_dir = os.environ.get("LEXIMPACT_LEGI_UI_DIR")
    if not leximpact_dir:
        return None
    return Path(leximpact_dir)


def get_node_path() -> str:
    """Le binaire node à lancer : LEXIMPACT_NODE, sinon celui du PATH."""
    node_path = os.environ.get("LEXIMPACT_NODE")
    if not node_path:
        return "node"
    return node_path


def check_node() -> str | None:
    """Pourquoi Node ne convient pas, ou None s'il convient."""
    node_path = get_node_path()
    try:
        version = subprocess.run(
            [node_path, "--version"], capture_output=True, text=True, check=True
        ).stdout.strip()
        major_version = int(version.lstrip("v").split(".")[0])
    except OSError, subprocess.CalledProcessError, ValueError:
        return f"cannot run {node_path} (set LEXIMPACT_NODE to a Node >= {MIN_NODE_MAJOR_VERSION})"
    if major_version < MIN_NODE_MAJOR_VERSION:
        return (
            f"{node_path} is {version}, Node >= {MIN_NODE_MAJOR_VERSION} is needed "
            "(set LEXIMPACT_NODE)"
        )
    return None


def check_leximpact_setup() -> str | None:
    """Pourquoi l'algorithme leximpact ne peut pas tourner ici, ou None s'il le peut : le clone
    de leximpact-legi-ui, ses dépendances (npm install) et Node."""
    leximpact_dir = get_leximpact_dir()
    if leximpact_dir is None:
        return "LEXIMPACT_LEGI_UI_DIR is not set (path to a leximpact-legi-ui clone)"
    if not (leximpact_dir / "node_modules").is_dir():
        return f"no node_modules in {leximpact_dir}: run `npm install` there"
    return check_node()


class Bridge:
    """Le processus Node qui fait tourner bridge.mjs, gardé ouvert pendant toute l'évaluation."""

    def __init__(self, bundle: Path):
        self.process = subprocess.Popen(
            [get_node_path(), str(bundle)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        atexit.register(self.close)

    def send_amendement(self, html: str, tisseuse_input: dict) -> dict:
        """Envoie un amendement (entrée de parseAmendment) et l'article qu'il vise (HTML) à
        leximpact, et renvoie sa réponse {status, html, reason}."""
        stdin = self.process.stdin
        stdout = self.process.stdout
        assert stdin is not None and stdout is not None  # ouverts par subprocess.PIPE
        request = {"html": html, "input": tisseuse_input}
        stdin.write(json.dumps(request, ensure_ascii=False) + "\n")
        stdin.flush()
        answer_line = stdout.readline()
        if not answer_line:
            raise RuntimeError("The leximpact bridge stopped (see its error above).")
        return json.loads(answer_line)

    def close(self) -> None:
        """Ferme stdin : bridge.mjs sort de sa boucle et Node s'arrête."""
        if self.process.poll() is None and self.process.stdin is not None:
            self.process.stdin.close()
            self.process.wait(timeout=10)


def make_bundle_name(leximpact_dir: Path) -> str:
    """Le nom du bundle : il change avec le commit de leximpact et avec notre code du pont, ce qui
    force un nouveau build."""
    commit = subprocess.run(
        ["git", "-C", str(leximpact_dir), "rev-parse", "--short", "HEAD"],
        capture_output=True,
        text=True,
    ).stdout.strip()
    if not commit:
        commit = "local"  # pas un dépôt git
    bridge_code = b""
    for file_name in ("bridge.mjs", "build.mjs"):
        bridge_code += (BRIDGE_DIR / file_name).read_bytes()
    bridge_code_hash = hashlib.sha256(bridge_code).hexdigest()[:8]
    return f"bridge-{commit}-{bridge_code_hash}.mjs"


def start_bridge(leximpact_dir: Path) -> Bridge:
    """Construit le bundle s'il n'existe pas encore, puis lance le pont."""
    bundle = BUILD_DIR / make_bundle_name(leximpact_dir)
    if not bundle.exists():
        BUILD_DIR.mkdir(exist_ok=True)
        build_script = BRIDGE_DIR / "build.mjs"
        build_command = [get_node_path(), str(build_script), str(leximpact_dir), str(bundle)]
        subprocess.run(build_command, check=True)
    return Bridge(bundle)
