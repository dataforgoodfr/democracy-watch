"""Compilation des blocs `NN_*.sql` d'un dossier en un seul fichier SQL.

Partagé par run.py et les tests : tous exécutent le fichier compilé, jamais les blocs
un par un. Le fichier est produit par `scripts/compile_model.sh` dans `pipeline/build/`
(ignoré par git), dans un sous-dossier temporaire propre à chaque appel.
"""

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

PIPELINE = Path(__file__).resolve().parent
COMPILER = PIPELINE / "scripts" / "compile_model.sh"
BUILD = PIPELINE / "build"
BLOCK_NAME = re.compile(r"^[0-9]{2}_[a-z0-9_]+\.sql$")


def blocks(directory: Path, recursive: bool = False) -> list[Path]:
    """Fichiers `NN_nom.sql` d'un dossier, triés ; tout autre `.sql` est une erreur.

    Exceptions : `stub.sql` (adaptateur d'un dossier sans bloc, exécuté par run.py)
    et les fichiers `._*` de macOS.
    """
    found = directory.rglob("*.sql") if recursive else directory.glob("*.sql")
    files = [p for p in found if p.name != "stub.sql" and not p.name.startswith("._")]
    if bad := sorted(p.name for p in files if not BLOCK_NAME.match(p.name)):
        raise ValueError(f"nom(s) de bloc invalide(s) dans {directory} (NN_nom.sql) : {bad}")
    return sorted(files)


def compiled_sql(blocks_dir: Path, out_dir: Path | None = None) -> Path:
    """Compile les blocs `NN_*.sql` de `blocks_dir` ; renvoie le fichier compilé.

    Les blocs sont copiés d'abord dans un dossier de travail. Sans `out_dir`,
    le résultat va dans un sous-dossier neuf de `pipeline/build/`, à supprimer par
    l'appelant (`shutil.rmtree(path.parent)`).
    """
    files = blocks(Path(blocks_dir))
    if not files:
        raise FileNotFoundError(f"aucun bloc NN_*.sql dans {blocks_dir}")
    if out_dir is None:
        BUILD.mkdir(exist_ok=True)
        out_dir = Path(tempfile.mkdtemp(prefix="run_", dir=BUILD))
    out_dir = Path(out_dir)
    stem = f"{Path(blocks_dir).parent.name}_{Path(blocks_dir).name}"
    work = out_dir / f"{stem}_blocks"
    work.mkdir(parents=True, exist_ok=True)
    for path in files:
        shutil.copy(path, work / path.name)
    out = out_dir / f"{stem}.sql"
    result = subprocess.run(
        ["sh", str(COMPILER), str(work), str(out)], capture_output=True, text=True
    )
    if result.returncode != 0:
        raise RuntimeError(f"compilation de {blocks_dir} : {result.stderr.strip()}")
    return out
