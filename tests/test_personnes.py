"""Tests de pipeline/sql/adapters/tricoteuses/personnes.sql.

Base DuckDB en mémoire avec un faux schéma assemblee (données inventées),
puis le modèle, puis l'adaptateur.
"""

import json
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).parent.parent
ADAPTERS = ROOT / "pipeline" / "sql" / "adapters" / "tricoteuses"

# Le modèle n'est pas encore dans git : en attendant, copie locale dans data/, sinon on saute.
MODEL_CANDIDATES = [
    ROOT / "pipeline" / "sql" / "model" / "DATA_MODEL_LOT1.sql",
    ROOT / "data" / "DATA_MODEL_LOT1.sql",
]
MODEL = next((p for p in MODEL_CANDIDATES if p.exists()), None)

pytestmark = pytest.mark.skipif(MODEL is None, reason="DATA_MODEL_LOT1.sql introuvable")


def acteur(uid, slug, civ, prenom, nom, naissance=None, hatvp=None):
    """Une personne au format JSON de canutes. naissance = (date, ville, département)."""
    data = {
        "uid": uid,
        "etatCivil": {
            "ident": {"civ": civ, "nom": nom, "prenom": prenom},
            "infoNaissance": {},
        },
        "profession": {"libelleCourant": "Profession de test"},
    }
    if naissance:
        date, ville, departement = naissance
        data["etatCivil"]["infoNaissance"] = {
            "dateNais": date,
            "villeNais": ville,
            "depNais": departement,
        }
    if hatvp:
        data["uriHatvp"] = f"https://www.hatvp.fr/pages_nominatives/{hatvp}"
    return uid, slug, json.dumps(data)


ACTEURS = [
    acteur(
        "PA11",
        "alice-test",
        "Mme",
        "Alice",
        "Test",
        ("1970-03-01T00:00:00+01:00", "Lyon", "Rhône"),
        "test-alice-11",
    ),
    acteur(
        "PA12", "bob-exemple", "M.", "Bob", "Exemple", ("1980-05-02T00:00:00+02:00", "Bamako", None)
    ),
    # homonymes : même slug
    acteur("PA21", "jean-double", "M.", "Jean", "Double"),
    acteur("PA22", "jean-double", "M.", "Jean", "Double"),
]


def new_base(*adapters):
    """Base en mémoire avec les fausses sources, le modèle, puis les adaptateurs donnés."""
    con = duckdb.connect()
    con.execute("CREATE SCHEMA assemblee")
    con.execute("CREATE TABLE assemblee.organes (uid VARCHAR, data VARCHAR)")
    con.execute("CREATE TABLE assemblee.acteurs (uid VARCHAR, slug VARCHAR, data VARCHAR)")
    con.executemany("INSERT INTO assemblee.acteurs VALUES (?, ?, ?)", ACTEURS)
    assert MODEL is not None  # pour ty, le skipif le garantit déjà
    con.execute(MODEL.read_text(encoding="utf-8"))
    for name in adapters:
        con.execute((ADAPTERS / name).read_text(encoding="utf-8"))
    return con


# Chargé une fois pour tout le fichier : les tests ne font que lire.
@pytest.fixture(scope="module")
def con():
    con = new_base("personnes.sql")
    yield con
    con.close()


def rows(con, sql):
    return con.execute(sql).fetchall()


def test_person_fields_are_cleaned(con):
    person = rows(
        con,
        "SELECT civilite, date_naissance::VARCHAR, lieu_naissance, profession "
        "FROM personnes WHERE slug = 'alice-test'",
    )
    assert person == [("mme", "1970-03-01", "Lyon (Rhône)", "Profession de test")]
    # sans département, on garde juste la ville
    assert rows(
        con, "SELECT civilite, lieu_naissance FROM personnes WHERE slug = 'bob-exemple'"
    ) == [("m", "Bamako")]


def test_homonyms_get_a_unique_slug(con):
    slugs = [
        s for (s,) in rows(con, "SELECT slug FROM personnes WHERE nom = 'Double' ORDER BY slug")
    ]
    assert slugs == ["jean-double-21", "jean-double-22"]


def test_person_found_from_assemblee_uid(con):
    # ce que fera la #60 pour retrouver un auteur
    found = rows(
        con,
        "SELECT p.prenom FROM personne_identifiants i JOIN personnes p ON p.id = i.personne_id "
        "WHERE i.source = 'assemblee' AND i.valeur = 'PA12'",
    )
    assert found == [("Bob",)]


def test_hatvp_identifier(con):
    hatvp = rows(con, "SELECT valeur FROM personne_identifiants WHERE source = 'hatvp'")
    assert hatvp == [("test-alice-11",)]


def test_import_is_closed(con):
    # 4 personnes + 5 identifiants (4 AN + 1 HATVP)
    assert rows(con, "SELECT statut, nb_lignes_ecrites FROM imports") == [("termine", 9)]
    assert rows(con, "SELECT count(*) FROM personnes WHERE import_id IS NULL") == [(0,)]


def test_runs_after_organes_in_the_same_session():
    # Dans le pipeline les deux fichiers tournent l'un après l'autre : chacun a son lot d'import.
    con = new_base("organes.sql", "personnes.sql")
    assert rows(con, "SELECT jeu_de_donnees, statut FROM imports ORDER BY id") == [
        ("canutes_organes", "termine"),
        ("canutes_personnes", "termine"),
    ]
    con.close()
