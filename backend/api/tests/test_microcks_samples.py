import json
from unittest.mock import Mock

from backend.api.app.articles.schemas import Article
from backend.api.scripts import export_microcks_samples as export

ARTICLE = {
    "code_article": "T1-10",
    "number": "PREMIER",
    "label": "Article premier",
    "texte": {"code_texte": "T1", "nature": "projet", "number": 1},
    "dossier": {"code_dossier": "D1", "title": "Dossier", "short_title": None},
    "ordre_articles": 10,
    "is_placeholder": False,
    "is_deleted": False,
    "content": "Texte",
    "alineas": None,
}


def operations(path):
    return json.loads(path.read_text().split("operations: ", 1)[1])


def test_collection_pages_and_default_page():
    rows = [
        Article.model_validate({**ARTICLE, "code_article": f"A{index}"}) for index in range(130)
    ]
    calls = []

    def list_items(db, *, code_dossier, limit, offset):
        calls.append((code_dossier, limit, offset))
        return rows[offset : offset + limit]

    samples, everything = export.collection(
        Mock(), "/api/v0/articles", "D1", list_items, {"code_dossier": "D1"}
    )
    assert calls == [("D1", 101, 0), ("D1", 101, 100)]
    assert everything == rows
    assert [(item["name"], item["parameters"]) for item in samples] == [
        ("D1-offset-0", {"code_dossier": "D1", "limit": 100, "offset": 0}),
        ("D1-offset-100", {"code_dossier": "D1", "limit": 100, "offset": 100}),
        ("D1", {"code_dossier": "D1"}),
    ]
    first, second, default = (item["response"] for item in samples)
    assert (len(first["items"]), first["has_more"]) == (100, True)
    assert (len(second["items"]), second["has_more"]) == (30, False)
    assert (len(default["items"]), default["limit"], default["has_more"]) == (20, 20, True)


def test_write_examples_chunks_and_escapes(tmp_path, monkeypatch):
    monkeypatch.setattr(export, "MAX_FILE_CHARS", 300)
    (tmp_path / "examples-99.yaml").write_text("ancien")
    samples = [
        export.sample(
            "/api/v0/articles/{code_article}", f"A{index}", {"code_article": f"A{index}"}, ARTICLE
        )
        for index in range(3)
    ]
    samples[0]["response"] = {**ARTICLE, "content": "a\x8db c é"}
    export.write_examples(samples, tmp_path)
    files = sorted(tmp_path.glob("examples-*.yaml"))
    assert [file.name for file in files] == [f"examples-0{index}.yaml" for index in range(3)]
    text = files[0].read_text()
    assert text.startswith("apiVersion: mocks.microcks.io/v1alpha1\nkind: APIExamples\n")
    assert '"name": "democracy_watch_API", "version": "0.1.0"' in text
    assert "\x8d" not in text and " " not in text and "é" in text
    example = operations(files[0])["GET /api/v0/articles/{code_article}"]["A0"]
    assert example["request"] == {"parameters": {"code_article": "A0"}}
    assert example["response"]["status"] == "200"
    assert example["response"]["body"]["content"] == "a\x8db c é"


def test_collect_walks_the_hierarchy(seeded_database):
    cursor = seeded_database.cursor()
    cursor.execute("USE memory.clair")
    samples = export.collect(cursor, ["DLR5L17N1"])
    names = {(item["path"], item["name"]) for item in samples}
    assert ("/api/v0/dossiers/{code_dossier}", "DLR5L17N1") in names
    assert ("/api/v0/textes/{code_texte}", "PRJLANR5L17BTC0002") in names
    assert ("/api/v0/articles/{code_article}", "PRJLANR5L17B0001-15") in names
    assert ("/api/v0/amendements", "PRJLANR5L17B0001") in names
    assert ("/api/v0/amendements", "PRJLANR5L17B0001-15") in names
    assert ("/api/v0/amendements/{code_amendement}", "AMANR5L17PO1B0001P0D1N000002") in names
    by_article = next(
        item
        for item in samples
        if (item["path"], item["name"]) == ("/api/v0/amendements", "PRJLANR5L17B0001-15")
    )
    assert by_article["parameters"] == {
        "code_dossier": "DLR5L17N1",
        "code_texte": "PRJLANR5L17B0001",
        "code_article": "PRJLANR5L17B0001-15",
    }
    assert [item["number"] for item in by_article["response"]["items"]] == ["2"]
