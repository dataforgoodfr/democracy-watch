"""Construction du corpus depuis Tricoteuses, sans réseau.

L'adaptateur est remplacé par monkeypatch.
"""

import dataclasses
import hashlib
import json
from collections import Counter

import pytest

from projection.datasources import tricoteuses
from projection.eval import corpus

ARTICLES = (tricoteuses.Article("PREMIER", ("Le premier alinéa.",)),)


FOND = "PO1"  # la commission saisie au fond
LECTURE = tricoteuses.PremiereLecture(
    "DL1", depose="B1", commission="BTC1", adopte="BTA1", commission_fond=FOND
)


def amendement(uid, sort, organe=FOND):
    return tricoteuses.Amendement(
        uid=uid,
        numero=uid,
        texte_ref="B1",
        article_vise="ART. PREMIER",
        alinea=None,
        dispositif="<p>Rédiger.</p>",
        parent_uid=None,
        tri_amendement="a",
        date_sort=None,
        sort=sort,
        auteur="M. Untel",
        numero_ordre=1,
        organe=organe,
    )


@pytest.fixture
def api(monkeypatch, tmp_path):
    """Remplace `read_text` et `text_amendements` de l'adaptateur Tricoteuses (aucun accès réseau).

    Références fictives : B1 (texte déposé) et BTC1 (texte de commission) renvoient `ARTICLES`
    et un amendement adopté construit par `amendement()` ; BTA1 (texte adopté) lève
    TextNotFound. Le cache disque de `corpus` est redirigé vers `tmp_path`. Renvoie le nombre
    d'appels à `read_text` par référence, pour vérifier le cache.
    """
    monkeypatch.setattr(corpus, "CACHE", tmp_path)
    calls = Counter()

    def read_text(ref):
        calls[ref] += 1
        if ref == "BTA1":
            raise tricoteuses.TextNotFound(ref)
        return tricoteuses.Text(ref, f"Texte {ref}", ARTICLES)

    monkeypatch.setattr(tricoteuses, "read_text", read_text)
    monkeypatch.setattr(
        tricoteuses,
        "text_amendements",
        lambda ref: {
            "B1": [amendement("AM1", "Adopté")],
            "BTC1": [amendement("AM2", "Adopté")],
        }.get(ref, []),
    )
    return calls


def test_dossier_steps(api):
    excluded = Counter()
    steps = corpus.dossier_steps(LECTURE, excluded)
    assert [e["id"] for e in steps] == ["DL1:commission"]
    assert excluded == {"texte de sortie introuvable": 1}
    step = steps[0]
    assert step["titre"] == "Texte B1" and step["sortie"]["ref"] == "BTC1"
    assert "auteur" not in step["amendements"][0]
    # Le format se relit en objets de l'adaptateur (celui que run.py lira).
    assert [tricoteuses.Amendement(**a, auteur=None).uid for a in step["amendements"]] == ["AM1"]
    assert [tricoteuses.Article(**a).numero for a in step["entree"]["articles"]] == ["PREMIER"]


def test_commission_keeps_lead_committee_only(api, monkeypatch):
    """À l'étape commission, les amendements d'une commission saisie pour avis sont écartés ;
    en séance, tous sont gardés."""
    deposited = {
        "B1": [
            amendement("AM1", "Adopté"),
            amendement("AV1", "Adopté", organe="PO2"),
            amendement("SANS", "Adopté", organe=None),
        ],
        "BTC1": [amendement("AM2", "Adopté", organe="PO9")],
    }
    monkeypatch.setattr(tricoteuses, "text_amendements", lambda ref: deposited.get(ref, []))
    excluded = Counter()
    lecture = dataclasses.replace(LECTURE, adopte="BTC1")  # séance : sortie lisible
    steps = {s["etape"]: s for s in corpus.dossier_steps(lecture, excluded)}
    assert [a["uid"] for a in steps["commission"]["amendements"]] == ["AM1"]
    assert [a["uid"] for a in steps["seance"]["amendements"]] == ["AM2"]
    assert excluded == {"amendements hors commission au fond": 2}


def test_commission_without_lead_committee_amendment(api, monkeypatch):
    """Une étape commission dont seuls des amendements pour avis sont adoptés est écartée, comme
    une étape dont la commission au fond est inconnue."""
    monkeypatch.setattr(
        tricoteuses, "text_amendements", lambda ref: [amendement("AV1", "Adopté", organe="PO2")]
    )
    excluded = Counter()
    assert corpus.dossier_steps(dataclasses.replace(LECTURE, adopte=None), excluded) == []
    assert excluded == {
        "amendements hors commission au fond": 1,
        "aucun amendement adopté": 1,
        "acte manquant": 1,
    }
    excluded = Counter()
    unknown = dataclasses.replace(LECTURE, adopte=None, commission_fond=None)
    assert corpus.dossier_steps(unknown, excluded) == []
    assert excluded == {"commission au fond inconnue": 1, "acte manquant": 1}


def test_missing_act_and_cache(api):
    excluded = Counter()
    assert corpus.dossier_steps(tricoteuses.PremiereLecture("DL2", depose="B1"), excluded) == []
    assert excluded == {"acte manquant": 2}
    corpus.text("B1")
    corpus.text("B1")
    assert api["B1"] == 1


def test_corpus_fields():
    expected_items = {f.name for f in dataclasses.fields(tricoteuses.Amendement)} - {"auteur"}
    assert set(corpus.FIELDS) == expected_items


def test_resolve():
    previous = [
        {"numero": "1", "lignes": ["Texte."], "supprime": False, "inchange": False},
        {"numero": "2", "lignes": [], "supprime": True, "inchange": False},
    ]
    articles = [
        {"numero": n, "lignes": [], "supprime": False, "inchange": True} for n in ("1", "2", "3")
    ]
    resolved = corpus.resolve(articles, previous)
    # « (Conforme) » après une suppression en commission : l'article reste supprimé.
    assert [(a["lignes"], a["supprime"]) for a in resolved] == [
        (["Texte."], False),
        ([], True),
        ([], False),
    ]
    assert corpus.resolve(articles, None) == articles


def test_seance_unchanged_from_depose(api, monkeypatch):
    """En séance, un article inchangé en commission puis en séance reprend le texte déposé."""
    unchanged = (tricoteuses.Article("PREMIER", (), inchange=True),)
    monkeypatch.setattr(
        tricoteuses,
        "read_text",
        lambda ref: tricoteuses.Text(ref, f"Texte {ref}", ARTICLES if ref == "B1" else unchanged),
    )
    steps = corpus.dossier_steps(LECTURE, Counter())
    assert [s["etape"] for s in steps] == ["commission", "seance"]
    for step in steps:
        assert (
            list(step["entree"]["articles"][0]["lignes"])
            == list(step["sortie"]["articles"][0]["lignes"])
            == ["Le premier alinéa."]
        )


def test_write_one_file_per_split(tmp_path):
    """Un fichier par split, chacun avec son empreinte ; les étapes exclues n'en ont pas."""
    steps = [
        {"id": "D2:seance", "split": "test", "etape": "seance", "amendements": []},
        {"id": "D1:commission", "split": "dev", "etape": "commission", "amendements": []},
        {"id": "D3:commission", "split": "exclu", "etape": "commission", "amendements": []},
    ]
    corpora = {split: tmp_path / f"{split}.jsonl" for split in corpus.SPLITS}
    corpus.write(steps, Counter(), corpora, tmp_path / "manifest.json")
    manifest = json.loads((tmp_path / "manifest.json").read_text())
    for split, path in corpora.items():
        assert [json.loads(line)["split"] for line in path.read_text().splitlines()] == [split]
        assert manifest["sha256"][split] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert manifest["par_etape_et_split"]["commission/exclu"] == 1
