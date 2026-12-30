"""Inspection et projection en texte brut depuis la ligne de commande."""

import subprocess
import sys


def cli(*args: str, stdin: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "projection.algorithms.amendix", *args], input=stdin, capture_output=True, text=True,
    )


def test_parse_repairs_by_default() -> None:
    text = "Rédiger ainsi cet article :\nUn.\n"
    assert cli("repair", stdin=text).stdout == "Rédiger ainsi cet article :\n« Un. »\n"
    assert 'Replace Paragraphs ["Un."]' in cli("parse", stdin=text).stdout
    strict = cli("parse", "--strict", stdin=text)
    assert strict.returncode == 1
    assert strict.stdout == ""
    assert "line 2" in strict.stderr


def test_bind_and_resolve_a_repeated_instruction() -> None:
    text = "I. – Supprimer l'alinéa 1.\nII. – Procéder à la même suppression à l'alinéa 2."
    assert "edit (2–2)\n  Delete\n    Par (Single 2)" in cli("bind", text).stdout
    targets = cli("resolve", "Un.\nDeux.", text)
    assert targets.returncode == 0
    assert targets.stdout.splitlines() == ["edit (1–1) [0:3] 'Un.'", "edit (2–2) [4:9] 'Deux.'"]


def test_project_preserves_literal_markup() -> None:
    result = cli("project", "Texte initial.", "Rédiger ainsi l'alinéa 1 : « <sup>er</sup> &nbsp; et <x>. »")
    assert result.returncode == 0
    assert result.stdout == "<sup>er</sup> &nbsp; et <x>."


def test_diff_and_trace_are_separate() -> None:
    result = cli("project", "--diff", "--trace", "Le ciel est bleu.",
                 stdin="À l'alinéa 1, substituer au mot : « bleu » le mot : « vert ».")
    assert result.returncode == 0
    assert result.stdout == "Le ciel est [-1:bleu][+1:vert].\n"
    assert "Le ciel est vert." in result.stderr


def test_project_reports_all_failures_and_keeps_successful_edits() -> None:
    result = cli("project", "Un.\nDeux.", "???", "Supprimer l'alinéa 3.", "Supprimer l'alinéa 2.")
    assert result.returncode == 1
    assert result.stdout == "Un."
    assert "Amendement 1" in result.stderr and "parse:" in result.stderr
    assert "Amendement 2" in result.stderr and "resolve:" in result.stderr
