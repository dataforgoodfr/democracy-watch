"""CLAIR : les `id` publiés restent les mêmes d'un chargement à l'autre."""

from test_pipeline import A, B, C, pipeline  # noqa: F401 (fixture pytest)

# Table -> requête « clé source, id » sur le lac.
KEYS = {
    "imports": "SELECT source_name || '/' || jeu_de_donnees, id FROM lake.dw_clair.imports",
    "periodes_legislatives": (
        "SELECT chambre || '/' || numero, id FROM lake.dw_clair.periodes_legislatives"
    ),
    "organes": "SELECT code_organe, id FROM lake.dw_clair.organes",
    "circonscriptions": "SELECT code, id FROM lake.dw_clair.circonscriptions",
    "personnes": "SELECT slug, id FROM lake.dw_clair.personnes",
    "dossiers": "SELECT code_dossier, id FROM lake.dw_clair.dossiers",
    "textes": "SELECT code_texte, id FROM lake.dw_clair.textes",
    "articles": """SELECT t.code_texte || '/' || coalesce(a.numero, a.libelle), a.id
        FROM lake.dw_clair.articles a JOIN lake.dw_clair.textes t ON t.id = a.texte_id""",
    "amendements": "SELECT code_amendement, id FROM lake.dw_clair.amendements",
    "mandats": """SELECT concat_ws('/', p.slug, o.code_organe, m.qualite, m.date_debut), m.id
        FROM lake.dw_clair.mandats m JOIN lake.dw_clair.personnes p ON p.id = m.personne_id
        JOIN lake.dw_clair.organes o ON o.id = m.organe_id""",
    "reunions": "SELECT code_reunion, id FROM lake.dw_clair.reunions",
    "scrutins": "SELECT code_scrutin, id FROM lake.dw_clair.scrutins",
    "interventions": "SELECT code_intervention, id FROM lake.dw_clair.interventions",
}

# Références du lac : (table, colonne, table cible, colonne cible).
REFERENCES = [
    ("textes", "dossier_id", "dossiers", "id"),
    ("textes", "periode_legislative_id", "periodes_legislatives", "id"),
    ("articles", "texte_id", "textes", "id"),
    ("amendements", "texte_id", "textes", "id"),
    ("amendements", "article_id", "articles", "id"),
    ("amendements", "parent_id", "amendements", "id"),
    ("amendements", "auteur_id", "personnes", "id"),
    ("amendements", "groupe_id", "organes", "id"),
    ("amendements", "import_id", "imports", "id"),
    ("amendement_cosignataires", "amendement_id", "amendements", "id"),
    ("mandats", "personne_id", "personnes", "id"),
    ("mandats", "circonscription_id", "circonscriptions", "id"),
    ("scrutins", "reunion_id", "reunions", "id"),
    ("scrutins", "dossier_id", "dossiers", "id"),
    ("votes", "scrutin_id", "scrutins", "id"),
    ("votes", "personne_id", "personnes", "id"),
    ("interventions", "reunion_id", "reunions", "id"),
    ("scrutin_amendements", "amendement_id", "amendements", "id"),
]

# Relations relues par les clés source : une ligne conservée garde les mêmes cibles.
RELATIONS = """
SELECT 'amendement' AS genre, a.code_amendement AS cle,
       concat_ws('/', t.code_texte, ar.libelle, par.code_amendement, p.slug, g.code_organe)
           AS cibles
FROM lake.dw_clair.amendements a
JOIN lake.dw_clair.textes t ON t.id = a.texte_id
LEFT JOIN lake.dw_clair.articles ar ON ar.id = a.article_id
LEFT JOIN lake.dw_clair.amendements par ON par.id = a.parent_id
LEFT JOIN lake.dw_clair.personnes p ON p.id = a.auteur_id
LEFT JOIN lake.dw_clair.organes g ON g.id = a.groupe_id
UNION ALL
SELECT 'vote', s.code_scrutin, p.slug FROM lake.dw_clair.votes v
JOIN lake.dw_clair.scrutins s ON s.id = v.scrutin_id
JOIN lake.dw_clair.personnes p ON p.id = v.personne_id
UNION ALL
SELECT 'intervention', i.code_intervention, concat_ws('/', r.code_reunion, p.slug, d.code_dossier)
FROM lake.dw_clair.interventions i
JOIN lake.dw_clair.reunions r ON r.id = i.reunion_id
LEFT JOIN lake.dw_clair.personnes p ON p.id = i.personne_id
LEFT JOIN lake.dw_clair.dossiers d ON d.id = i.dossier_id
"""

# Deuxième version des sources : lignes ajoutées (avant les autres), retirées, ordre inversé.
CHANGES = """
INSERT INTO lake.clair_pg.commissions (organe_ref, chambre, type, nom, created_at, updated_at)
VALUES ('PO10', 'assemblee', 'permanente', 'Commission nouvelle',
        TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01');
INSERT INTO lake.clair_pg.circonscriptions
VALUES ('c0', 'legislative', '01', 1, 'Ain 1', TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01');
INSERT INTO lake.clair_pg.parlementaires (id, slug, chambre, nom, prenom, sexe, source_id,
                                          created_at, updated_at)
VALUES ('p0', 'anne-nouvelle', 'assemblee', 'Nouvelle', 'Anne', 'F', 'PA0',
        TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01');
DELETE FROM lake.clair_pg.parlementaires WHERE id = 'p3';
INSERT INTO lake.clair_pg.mandats (source_uid, parlementaire_id, organe_ref, type_organe, qualite,
                                   date_debut, created_at, updated_at)
VALUES ('PM0', 'p0', 'PO10', 'COMPER', 'Membre', TIMESTAMP '2024-07-20',
        TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01');
INSERT INTO lake.clair_pg.textes_articles (id, texte_ref, chambre, dossier_id, numero, ordre,
                                           libelle, contenu, created_at, updated_at)
VALUES ('a0', 'PIONANR5L17B0009', 'assemblee', 'id-DLR5L17N0', '1', 1, 'Article 1', 'Zéro.',
        TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01');
INSERT INTO lake.clair_pg.amendements (id, uid, chambre, texte_ref, dossier_id, numero,
    article_vise, sort, date_depot, parlementaire_id, created_at, updated_at)
VALUES ('m0', 'AMANR5L17PO10B0009P0D1N000000', 'assemblee', 'PIONANR5L17B0009', 'id-DLR5L17N0',
        '0', 'APRÈS ART. 1', 'Adopté', TIMESTAMP '2024-10-01', 'p0',
        TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01');
INSERT INTO lake.clair_pg.reunions
VALUES ('r0', 'RUANR5L17S2025IDS0', 'commission', 'confirme', TIMESTAMP '2024-10-02', NULL, NULL,
        'PO10', TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01');
INSERT INTO lake.clair_pg.scrutins (id, numero, date, titre, type_vote, nature_vote, sort,
    nombre_votants, nombre_pour, nombre_contre, nombre_abstention, chambre, session, seance_ref,
    source_data, created_at, updated_at)
VALUES ('s0', 4, TIMESTAMP '2024-10-02', 'Scrutin nouveau', 'ordinaire', 'ensemble', 'adopte',
        1, 1, 0, 0, 'assemblee', '17', 'RUANR5L17S2025IDS0', '{"uid":"VTANR5L17V4"}',
        TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01');
DELETE FROM lake.clair_pg.scrutins WHERE id = 's1';
INSERT INTO lake.clair_pg.interventions (id, reunion_id, chambre, date, type, contenu,
    parlementaire_id, ordre, orateur_nom, source_uid, created_at, updated_at)
VALUES ('i0', 'r0', 'assemblee', TIMESTAMP '2024-10-02', 'intervention', 'Salut.', 'p0', 1,
        'Nouvelle', 'ITV0', TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01');
"""

REORDERED = (
    "commissions", "groupes_politiques", "circonscriptions", "parlementaires", "mandats",
    "mandats_parlementaires", "textes_articles", "amendements", "reunions", "scrutins",
    "interventions",
)  # fmt: skip


def ids(chain) -> dict[str, dict]:
    result = {}
    for table, sql in KEYS.items():
        rows = chain.query(f"SELECT k, i FROM ({sql}) t(k, i)")
        result[table] = {r["k"]: r["i"] for r in rows}
        # Clé source et id uniques.
        assert len(result[table]) == len(rows) == len(set(result[table].values())), table
    return result


def relations(chain) -> dict[tuple, str]:
    return {(r["genre"], r["cle"]): r["cibles"] for r in chain.query(RELATIONS)}


def assert_no_orphan(chain) -> None:
    for table, column, target, key in REFERENCES:
        orphans = chain.query(
            f"SELECT {column} FROM lake.dw_clair.{table} WHERE {column} IS NOT NULL "
            f"AND {column} NOT IN (SELECT {key} FROM lake.dw_clair.{target})"
        )
        assert not orphans, f"{table}.{column}"


def load(chain, *args: str) -> None:
    result = chain.run(*args, "clair")
    assert result.returncode == 0, result.stderr


def test_ids_stay_stable_across_loads(pipeline):  # noqa: F811
    load(pipeline)
    before, links = ids(pipeline), relations(pipeline)
    assert all(len(rows) >= 2 for rows in before.values()), before
    assert_no_orphan(pipeline)

    pipeline.lake_execute(CHANGES)
    for table in REORDERED:
        pipeline.lake_execute(
            f"CREATE TEMP TABLE copie AS FROM lake.clair_pg.{table};"
            f"DELETE FROM lake.clair_pg.{table};"
            f"INSERT INTO lake.clair_pg.{table} SELECT * FROM copie ORDER BY ALL DESC"
        )
    pipeline.write("clair", [(C, "ajouté"), (B, "b"), (A, "a")])
    load(pipeline)
    after = ids(pipeline)
    for table, rows in after.items():
        for key, value in rows.items():
            if key in before[table]:
                assert value == before[table][key], (table, key)
            else:
                assert value > max(before[table].values()), (table, key)
    assert "anne-nouvelle" in after["personnes"] and "rose-exemple" not in after["personnes"]
    assert "VTANR5L17V4" in after["scrutins"] and "VTANR5L17V1" not in after["scrutins"]
    assert_no_orphan(pipeline)
    new_links = relations(pipeline)
    kept = links.keys() & new_links.keys()
    assert {k[0] for k in kept} == {"amendement", "vote", "intervention"}
    # L'auteur et le groupe retirés (p3) sont attendus ; tout le reste est inchangé.
    for key in kept:
        assert new_links[key] == links[key].replace("/rose-exemple", ""), key

    # Mêmes id en remplacement complet ; sans publication, le lac est seulement lu.
    load(pipeline, "--full-refresh")
    assert ids(pipeline) == after
    snapshots = pipeline.snapshots()
    load(pipeline, "--no-publish")
    assert pipeline.snapshots() == snapshots


def test_merge_updates_published_text(pipeline):  # noqa: F811
    """Un texte déposé avant un texte publié décale son rang, y compris en fusion."""
    ranks = (
        "SELECT code_texte AS uid, ordre_dossier AS rang FROM lake.dw_clair.textes "
        "WHERE code_texte LIKE 'PIONANR%'"
    )
    load(pipeline)
    assert pipeline.query(ranks) == [{"uid": "PIONANR5L17B0002", "rang": 1}]

    pipeline.lake_execute(
        "INSERT INTO lake.clair_pg.textes_articles (id, texte_ref, chambre, dossier_id, numero,"
        " ordre, libelle, contenu, created_at, updated_at) VALUES ('a0', 'PIONANR5L17B0001',"
        f" 'assemblee', 'id-{B}', '1', 1, 'Article 1', 'Zéro.',"
        " TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01')"
    )
    load(pipeline)
    assert {r["uid"]: r["rang"] for r in pipeline.query(ranks)} == {
        "PIONANR5L17B0001": 1,
        "PIONANR5L17B0002": 2,
    }


def changed_tables(chain, since: int) -> dict[str, int]:
    """Lignes insérées, modifiées ou supprimées par table du lac après le snapshot `since`."""
    last = chain.query("SELECT max(snapshot_id) AS n FROM lake.snapshots()")[0]["n"]
    if last == since:
        return {}
    changed = {}
    for row in chain.query(
        "SELECT table_name AS t FROM duckdb_tables() "
        "WHERE database_name = 'lake' AND schema_name = 'dw_clair'"
    ):
        sql = (
            f"SELECT count(*) AS n FROM ducklake_table_changes('lake', 'dw_clair', '{row['t']}', "
            f"{since + 1}, {last})"
        )
        if count := chain.query(sql)[0]["n"]:
            changed[row["t"].lower()] = count
    return changed


def last_snapshot(chain) -> int:
    return chain.query("SELECT max(snapshot_id) AS n FROM lake.snapshots()")[0]["n"]


def test_unchanged_reload_rewrites_nothing(pipeline):  # noqa: F811
    load(pipeline)
    for table in REORDERED:
        pipeline.lake_execute(
            f"CREATE TEMP TABLE copie AS FROM lake.clair_pg.{table};"
            f"DELETE FROM lake.clair_pg.{table};"
            f"INSERT INTO lake.clair_pg.{table} SELECT * FROM copie ORDER BY ALL DESC"
        )
    since = last_snapshot(pipeline)
    load(pipeline)
    # `imports` et `checks` décrivent le chargement lui-même : ils changent à chaque fois.
    assert set(changed_tables(pipeline, since)) <= {"imports", "checks"}


def test_merge_publishes_bounded_mandate(pipeline):  # noqa: F811
    """Un nouveau groupe ferme le mandat précédent, dont la ligne source ne change pas."""
    insert = (
        "INSERT INTO lake.clair_pg.mandats (source_uid, parlementaire_id, organe_ref, type_organe,"
        " qualite, date_debut, created_at, updated_at) VALUES ('{uid}', 'p2', '{organe}', 'GP',"
        " 'Membre', TIMESTAMP '{start}', TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01')"
    )
    ends = (
        "SELECT m.date_fin::VARCHAR AS fin FROM lake.dw_clair.mandats m "
        "JOIN lake.dw_clair.organes o ON o.id = m.organe_id "
        "WHERE o.code_organe = 'PO21' AND m.date_debut = DATE '2024-07-20'"
    )
    pipeline.lake_execute(insert.format(uid="GP1", organe="PO21", start="2024-07-20"))
    load(pipeline)
    assert pipeline.query(ends) == [{"fin": None}]

    pipeline.lake_execute(insert.format(uid="GP2", organe="PO22", start="2025-01-01"))
    load(pipeline)
    assert pipeline.query(ends) == [{"fin": "2024-12-31"}]


def test_merge_publishes_closed_legislature_outcome(pipeline):  # noqa: F811
    """La clôture de la législature change le sort d'un amendement resté ouvert."""
    outcome = (
        "SELECT statut AS statut, motif_denouement AS motif FROM lake.dw_clair.amendements "
        "WHERE code_amendement = 'AMANR5L17PO11B0002P0D1N000002'"
    )
    pipeline.lake_execute(
        "UPDATE lake.clair_pg.amendements SET sort = 'A discuter' WHERE id = 'm2'"
    )
    load(pipeline)
    assert pipeline.query(outcome) == [{"statut": "a_discuter", "motif": None}]

    pipeline.lake_execute(
        "UPDATE lake.clair_pg.commissions SET date_fin = TIMESTAMP '2025-06-01' "
        "WHERE organe_ref = 'PO1'"
    )
    load(pipeline)
    assert pipeline.query(outcome) == [{"statut": "traite", "motif": "non_examine"}]


def test_merge_publishes_scrutin_counts(pipeline):  # noqa: F811
    counts = (
        "SELECT nb_pour AS pour, nb_contre AS contre FROM lake.dw_clair.scrutins "
        "WHERE code_scrutin = 'VTANR5L17V2'"
    )
    load(pipeline)
    pipeline.lake_execute(
        "UPDATE lake.clair_pg.scrutins SET nombre_pour = 0, nombre_contre = 1 WHERE id = 's2'"
    )
    load(pipeline)
    assert pipeline.query(counts) == [{"pour": 0, "contre": 1}]
