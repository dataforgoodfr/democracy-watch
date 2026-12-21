"""Hiérarchie législative (dossier > texte > article > amendement) sur la base synthétique."""

import pytest

API = "/api/v0"
DOSSIER = {
    "code_dossier": "DLR5L17N1",
    "title": "Projet de loi de finances pour 2026",
    "short_title": "PLF 2026",
}
TEXTE = {"code_texte": "PRJLANR5L17B0001", "nature": "projet", "number": 1}


async def items(client, path):
    response = await client.get(API + path)
    assert response.status_code == 200, response.json()
    return response.json()["items"]


async def test_dossiers_most_recent_first_with_loi(client, database):
    dossiers = await items(client, "/dossiers")
    assert [dossier["code_dossier"] for dossier in dossiers] == ["DLR5L17N1", "DLR5L17N2"]
    assert dossiers[0]["procedure_label"] == "Loi de finances de l'année"
    assert dossiers[0]["loi"] is None
    assert dossiers[1]["outcome"] == "promulgue"
    assert dossiers[1]["loi"] == {
        "number": "2025-12",
        "title": "Loi relative aux essais",
        "published_on": "2025-03-05",
        "legifrance_url": "https://www.legifrance.gouv.fr/jorf/id/TEST",
    }


async def test_dossier_progress_fields(client, database):
    first, second = await items(client, "/dossiers")
    assert {
        key: first[key]
        for key in ("stage_code", "stage_label", "last_decision", "last_act_on", "next_act_on")
    } == {
        "stage_code": "AN1",
        "stage_label": "1re lecture",
        "last_decision": "adopté",
        "last_act_on": "2025-11-02",
        "next_act_on": "2025-12-01",
    }
    assert first["commission_fond"] == {
        "code_organe": "PO4",
        "organe_type": "COMPER",
        "name": "Commission des finances",
        "short_name": "CION_FIN",
    }
    assert second["commission_fond"] is second["stage_code"] is None


async def test_article_alineas(client, database):
    first = (await client.get(API + "/articles/PRJLANR5L17B0001-10")).json()
    assert first["alineas"] == ["Premier alinéa.", "Second alinéa."]
    assert (await client.get(API + "/articles/PRJLANR5L17B0001-20")).json()["alineas"] is None


async def test_textes_parent_is_optional(client, database):
    assert len(await items(client, "/textes")) == 3
    textes = await items(client, "/textes?code_dossier=DLR5L17N1")
    assert [texte["code_texte"] for texte in textes] == ["PRJLANR5L17B0001", "PRJLANR5L17BTC0002"]
    assert textes[0]["dossier"] == DOSSIER
    assert (textes[0]["term"], textes[0]["ordre_textes"]) == (17, 1)
    assert await items(client, "/textes?code_dossier=inconnu") == []


async def test_articles_need_dossier_and_accept_texte(client, database):
    assert (await client.get(API + "/articles")).status_code == 422
    articles = await items(client, "/articles?code_dossier=DLR5L17N1")
    assert [article["code_article"] for article in articles] == [
        "PRJLANR5L17B0001-10",
        "PRJLANR5L17B0001-15",
        "PRJLANR5L17B0001-20",
        "PRJLANR5L17BTC0002-10",
    ]
    placeholder = articles[1]
    assert placeholder["is_placeholder"] and placeholder["number"] is None
    assert placeholder["texte"] == TEXTE and placeholder["dossier"] == DOSSIER
    filtered = await items(client, "/articles?code_dossier=DLR5L17N1&code_texte=PRJLANR5L17BTC0002")
    assert [article["code_article"] for article in filtered] == ["PRJLANR5L17BTC0002-10"]
    # Texte d'un autre dossier : collection vide.
    assert await items(client, "/articles?code_dossier=DLR5L17N2&code_texte=PRJLANR5L17B0001") == []


async def test_amendements_need_dossier_and_texte(client, database):
    for query in ("", "?code_dossier=DLR5L17N1", "?code_texte=PRJLANR5L17B0001"):
        assert (await client.get(API + "/amendements" + query)).status_code == 422
    base = "/amendements?code_dossier=DLR5L17N1&code_texte=PRJLANR5L17B0001"
    amendements = await items(client, base)
    assert [item["number"] for item in amendements] == ["1", "2", "3"]
    first, _, sub = amendements
    assert first["dossier"] == DOSSIER and first["texte"] == TEXTE
    assert first["article"] == {
        "code_article": "PRJLANR5L17B0001-10",
        "number": "PREMIER",
        "label": "Article premier",
    }
    assert first["author"] == {
        "code_personne": "marie-dupont",
        "first_name": "Marie",
        "last_name": "Dupont",
    }
    assert first["groupe"] == {
        "code_organe": "PO2",
        "name": "Groupe Alpha",
        "short_name": "ALPHA",
        "color": "#112233",
    }
    assert first["examining_organe"]["code_organe"] == "PO1"
    assert (first["status"], first["outcome"]) == ("traite", "rejete")
    assert sub["code_amendement_parent"] == first["code_amendement"]
    assert sub["article"] is sub["author"] is sub["groupe"] is None
    targeted = await items(client, base + "&code_article=PRJLANR5L17B0001-15")
    assert [item["number"] for item in targeted] == ["2"]
    assert await items(client, base.replace("DLR5L17N1", "DLR5L17N2")) == []


async def test_pagination_has_more(client, database):
    response = await client.get(API + "/textes?limit=2&offset=0")
    page = response.json()
    assert (len(page["items"]), page["has_more"]) == (2, True)
    page = (await client.get(API + "/textes?limit=2&offset=2")).json()
    assert (len(page["items"]), page["has_more"]) == (1, False)


@pytest.mark.parametrize(
    ("path", "code"),
    [
        ("/dossiers/DLR5L17N2", ("code_dossier", "DLR5L17N2")),
        ("/textes/PRJLANR5L17BTC0002", ("code_texte", "PRJLANR5L17BTC0002")),
        ("/articles/PRJLANR5L17B0001-20", ("code_article", "PRJLANR5L17B0001-20")),
        (
            "/amendements/AMANR5L17PO1B0001P0D1N000002",
            ("code_amendement", "AMANR5L17PO1B0001P0D1N000002"),
        ),
    ],
)
async def test_get_one(client, database, path, code):
    response = await client.get(API + path)
    assert response.status_code == 200
    field, value = code
    assert response.json()[field] == value
    missing = await client.get(API + path.rsplit("/", 1)[0] + "/inconnu")
    assert missing.status_code == 404
    assert missing.headers["content-type"] == "application/problem+json"


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        # Codes qui existent, avec des enfants.
        ("/articles?code_dossier=DLR5L17N1", 4),
        ("/amendements?code_dossier=DLR5L17N1&code_texte=PRJLANR5L17B0001", 3),
        # Codes qui existent, sans aucun enfant : liste vide, pas une erreur.
        ("/articles?code_dossier=DLR5L17N2", 0),
        ("/amendements?code_dossier=DLR5L17N2&code_texte=PIONANR5L17B0003", 0),
        # Codes inconnus : aussi une liste vide (le filtre ne distingue pas les deux cas).
        ("/articles?code_dossier=INCONNU", 0),
        ("/amendements?code_dossier=INCONNU&code_texte=INCONNU", 0),
    ],
)
async def test_lists_empty_for_known_parent_without_children_or_unknown_parent(
    client, database, path, expected
):
    response = await client.get(API + path)
    assert response.status_code == 200
    page = response.json()
    assert (len(page["items"]), page["has_more"]) == (expected, False)
