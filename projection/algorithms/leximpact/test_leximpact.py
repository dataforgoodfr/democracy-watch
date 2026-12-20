"""La classe Leximpact, sans Node : ce qui lui manque pour tourner (unavailable), et predict avec
un faux pont."""

import subprocess
from types import SimpleNamespace

from projection.algorithms.leximpact import Leximpact


def test_unavailable(monkeypatch, tmp_path):
    algorithm = Leximpact()
    monkeypatch.delenv("LEXIMPACT_LEGI_UI_DIR", raising=False)
    assert "LEXIMPACT_LEGI_UI_DIR" in algorithm.unavailable()
    monkeypatch.setenv("LEXIMPACT_LEGI_UI_DIR", str(tmp_path))
    assert "npm install" in algorithm.unavailable()
    (tmp_path / "node_modules").mkdir()
    versions = iter(["garbage\n", "v12.22.9\n", "v26.13.1\n"])
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: SimpleNamespace(stdout=next(versions)))
    assert "cannot run" in algorithm.unavailable()
    assert "Node >= 26" in algorithm.unavailable()
    assert algorithm.unavailable() is None


def make_algorithm(send_amendement):
    """Un Leximpact dont le pont est remplacé par une fausse fonction : predict ne lance pas
    Node."""
    algorithm = Leximpact()
    algorithm.bridge = SimpleNamespace(send_amendement=send_amendement)
    return algorithm


def test_predict_applies_selected_amendements():
    """Seuls les amendements adoptés sont appliqués, dans l'ordre d'examen."""
    entree = [{"numero": "1", "lignes": ["A."], "supprime": False}]
    sent = []

    def send_amendement(html, input_):
        sent.append(input_["amendmentId"])
        return {"status": "projected", "html": f"<p>{input_['amendmentId']}.</p>"}

    amendements = [
        {"uid": "SECOND", "article_vise": "ART. 1", "sort": "Adopté", "tri_amendement": "b"},
        {"uid": "REJETE", "article_vise": "ART. 1", "sort": "Rejeté", "tri_amendement": "a"},
        {"uid": "PREMIER", "article_vise": "ART. 1", "sort": "Adopté", "tri_amendement": "a"},
    ]
    articles = make_algorithm(send_amendement).predict(entree, amendements)
    assert sent == ["PREMIER", "SECOND"]
    assert articles == [{"numero": "1", "lignes": ["SECOND."], "supprime": False}]


def test_predict_ignores_subamendments():
    """Les sous-amendements ne sont pas appliqués : seul le parent est envoyé à leximpact, dans
    sa rédaction d'origine."""
    entree = [{"numero": "1", "lignes": ["A."], "supprime": False}]
    sent = []

    def send_amendement(html, input_):
        sent.append((input_["amendmentId"], input_["dispositifHtml"]))
        return {"status": "projected", "html": "<p>B.</p>"}

    parent = {
        "uid": "AM1",
        "article_vise": "ART. 1",
        "sort": "Adopté",
        "dispositif": "<p>Rédiger ainsi :</p><p>« B. »</p>",
    }
    sous = {"uid": "SOUS", "article_vise": "ART. 1", "sort": "Adopté", "parent_uid": "AM1"}
    make_algorithm(send_amendement).predict(entree, [parent, sous])
    assert sent == [("AM1", "<p>Rédiger ainsi :</p><p>« B. »</p>")]
