import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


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
