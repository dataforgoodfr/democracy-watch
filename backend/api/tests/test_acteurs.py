"""Hiérarchie des acteurs (organe > groupe politique > personne) sur la base synthétique."""

import pytest

API = "/api/v0"
ALPHA = {"code_organe": "PO2", "name": "Groupe Alpha", "short_name": "ALPHA", "color": "#112233"}
BETA = {"code_organe": "PO3", "name": "Groupe Bêta", "short_name": "BETA", "color": "#445566"}


async def get(client, path):
    response = await client.get(API + path)
    assert response.status_code == 200, response.json()
    return response.json()


async def codes(client, path, field):
    return [item[field] for item in (await get(client, path))["items"]]


async def test_organe_types_are_a_separate_reference(client, database):
    types = {item["code"]: item for item in await get(client, "/organes/types")}
    assert types["GP"] == {
        "code": "GP",
        "label": "Groupe politique",
        "family": "groupe",
        "chamber": None,
    }
    assert types["ASSEMBLEE"]["chamber"] == "assemblee"


async def test_organes_filter_by_type(client, database):
    assert len(await codes(client, "/organes", "code_organe")) == 5
    assert await codes(client, "/organes?type=COMPER", "code_organe") == ["PO4", "PO5"]
    sub = await get(client, "/organes/PO5")
    assert (sub["code_organe_parent"], sub["type_label"], sub["family"]) == (
        "PO4",
        "Commission permanente",
        "commission",
    )


async def test_groupes_are_organes(client, database):
    groupe = await get(client, "/groupes_politiques/PO2")
    assert (groupe["organe_type"], groupe["chamber"], groupe["color"]) == (
        "GP",
        "assemblee",
        "#112233",
    )
    assert groupe["political_position"] == "gauche"
    assert (await client.get(API + "/groupes_politiques/PO4")).status_code == 404


async def test_groupes_parent_organe_is_optional(client, database):
    assert await codes(client, "/groupes_politiques", "code_organe") == ["PO2", "PO3"]
    # Commission : seule Marie (Alpha) y siège.
    assert await codes(client, "/groupes_politiques?code_organe=PO4", "code_organe") == ["PO2"]
    assert await codes(client, "/groupes_politiques?code_organe=PO1", "code_organe") == [
        "PO2",
        "PO3",
    ]
    assert await codes(client, "/groupes_politiques?code_organe=inconnu", "code_organe") == []


async def test_personnes_need_organe(client, database):
    assert (await client.get(API + "/personnes")).status_code == 422
    assert (await client.get(API + "/personnes?code_groupe=PO2")).status_code == 422


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("code_organe=PO1", ["marie-dupont", "jean-martin"]),
        ("code_organe=PO1&current=false", ["luc-ancien", "marie-dupont", "jean-martin"]),
        ("code_organe=PO1&code_groupe=PO2", ["marie-dupont"]),
        # Jean est passé d'Alpha à Bêta ; Luc a quitté l'AN et Alpha.
        (
            "code_organe=PO1&code_groupe=PO2&current=false",
            ["luc-ancien", "marie-dupont", "jean-martin"],
        ),
        ("code_organe=PO1&code_groupe=PO3", ["jean-martin"]),
        ("code_organe=PO4", ["marie-dupont"]),
    ],
)
async def test_personnes_membership(client, database, query, expected):
    assert await codes(client, "/personnes?" + query, "code_personne") == expected


async def test_personne_shows_current_groupe(client, database):
    jean = await get(client, "/personnes/jean-martin")
    assert jean["groupe"] == BETA
    assert (await get(client, "/personnes/marie-dupont"))["groupe"] == ALPHA
    assert (await get(client, "/personnes/luc-ancien"))["groupe"] is None
    assert (await client.get(API + "/personnes/inconnu")).status_code == 404


@pytest.mark.parametrize(
    ("code_organe", "expected"),
    [
        ("PO1", 2),  # existe, avec des membres
        ("PO5", 0),  # existe (sous-commission), sans aucun membre
        ("INCONNU", 0),  # n'existe pas : même réponse, liste vide
    ],
)
async def test_personnes_empty_organe_or_unknown_organe(client, database, code_organe, expected):
    response = await client.get(API + f"/personnes?code_organe={code_organe}")
    assert response.status_code == 200
    assert len(response.json()["items"]) == expected


async def test_personne_detail_exists_without_mandat_or_unknown(client, database):
    # Luc n'a que des mandats clos : la personne existe, sans groupe courant.
    assert (await get(client, "/personnes/luc-ancien"))["groupe"] is None
    assert (await client.get(API + "/personnes/inconnu")).status_code == 404
