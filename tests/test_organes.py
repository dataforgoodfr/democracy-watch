"""Tests de pipeline/sql/adapters/tricoteuses/organes.sql.

Base DuckDB en mémoire avec un faux schéma assemblee (données inventées),
puis le modèle, puis l'adaptateur.
"""

import json
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).parent.parent
ADAPTER = ROOT / "pipeline" / "sql" / "adapters" / "tricoteuses" / "organes.sql"

# Le modèle n'est pas encore dans git : en attendant, copie locale dans data/, sinon on saute.
MODEL_CANDIDATES = [
    ROOT / "pipeline" / "sql" / "model" / "DATA_MODEL_LOT1.sql",
    ROOT / "data" / "DATA_MODEL_LOT1.sql",
]
MODEL = next((p for p in MODEL_CANDIDATES if p.exists()), None)

pytestmark = pytest.mark.skipif(MODEL is None, reason="DATA_MODEL_LOT1.sql introuvable")


def organe(uid, code_type, libelle, abrege=None, **extra):
    """Un organe au format JSON de canutes."""
    data = {
        "uid": uid,
        "codeType": code_type,
        "libelle": libelle,
        "libelleAbrege": abrege or libelle,
        "viMoDe": {"dateDebut": "2024-07-18T00:00:00+02:00", "dateFin": None},
        **extra,
    }
    return uid, json.dumps(data)


ORGANES = [
    organe("PO1001", "GP", "Groupe de test", "GDT", couleurAssociee="#123ABC"),
    organe("PO1002", "COMPER", "Commission des tests", "Tests"),
    organe("PO1003", "COMSENAT", "Commission du Sénat de test"),
    organe("PO1004", "MINISTERE", "Ministère des tests"),
    organe("PO1005", "GROUPESENAT", "Groupe sénatorial de test"),
    organe("PO1006", "CIRCONSCRIPTION", "1re circonscription de test"),
]


# Chargé une fois pour tout le fichier : les tests ne font que lire.
@pytest.fixture(scope="module")
def con():
    con = duckdb.connect()
    con.execute("CREATE SCHEMA assemblee")
    con.execute("CREATE TABLE assemblee.organes (uid VARCHAR, data VARCHAR)")
    con.executemany("INSERT INTO assemblee.organes VALUES (?, ?)", ORGANES)
    assert MODEL is not None  # pour ty, le skipif le garantit déjà
    con.execute(MODEL.read_text(encoding="utf-8"))
    con.execute(ADAPTER.read_text(encoding="utf-8"))
    yield con
    con.close()


def rows(con, sql):
    return con.execute(sql).fetchall()


def test_circonscriptions_are_left_out(con):
    uids = [uid for (uid,) in rows(con, "SELECT uid FROM organes ORDER BY uid")]
    assert "PO1006" not in uids
    assert len(uids) == 5


def test_chamber_comes_from_the_type(con):
    chambers = dict(rows(con, "SELECT uid, chambre FROM organes"))
    assert chambers["PO1001"] == "assemblee"  # groupe de l'AN
    assert chambers["PO1003"] == "senat"  # type propre au Sénat
    assert chambers["PO1004"] is None  # un ministère n'est dans aucune chambre


def test_short_name_is_kept_even_when_equal_to_name(con):
    names = dict(rows(con, "SELECT uid, nom_court FROM organes"))
    assert names["PO1002"] == "Tests"
    assert names["PO1004"] == "Ministère des tests"  # pas de NULL, comme chez Régis


def test_political_groups_only_take_groups(con):
    groups = rows(
        con,
        "SELECT o.uid, g.type, g.couleur FROM groupes_politiques g "
        "JOIN organes o ON o.id = g.organe_id ORDER BY o.uid",
    )
    assert groups == [("PO1001", "GP", "#123ABC"), ("PO1005", "GROUPESENAT", None)]


def test_import_is_closed(con):
    # 5 organes + 2 groupes
    assert rows(con, "SELECT statut, nb_lignes_ecrites FROM imports") == [("termine", 7)]
    assert rows(con, "SELECT count(*) FROM organes WHERE import_id IS NULL") == [(0,)]
