import marimo

__generated_with = "0.26.0"
app = marimo.App()


@app.cell
def _():
    import marimo as mo
    import duckdb

    return duckdb, mo


@app.cell
def _(duckdb, mo):
    # Chemin relatif au dossier du notebook, quel que soit le dossier de lancement
    db_path = mo.notebook_dir() / "../data/clair_dw_model_zstd.duckdb"
    conn = duckdb.connect(str(db_path), read_only=True)
    return (conn,)


@app.cell
def _(conn, mo):
    mo.sql(
        """
        SHOW ALL TABLES
        """,
        engine=conn,
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Dossiers
    **Data model DW**
    """)


@app.cell
def _(conn, dossiers, mo):
    _df = mo.sql(
        f"""
        SELECT count(*) from dossiers ;
        """,
        engine=conn
    )


@app.cell
def _(conn, mo):
    _df = mo.sql(
        f"""
        SELECT table_name, estimated_size AS lignes_estimees, column_count AS colonnes
        FROM duckdb_tables()
        WHERE table_name = 'dossiers'
        ORDER BY estimated_size DESC
        """,
        engine=conn
    )


@app.cell
def _(conn, dossiers, mo):
    _df = mo.sql(
        f"""
        SELECT * FROM dossiers LIMIT 10 ;
        """,
        engine=conn
    )


@app.cell
def _(conn, dossiers, mo):
    _df = mo.sql(
        f"""
        DESCRIBE dossiers ;
        """,
        engine=conn
    )


@app.cell
def _(conn, dossiers, mo):
    _df = mo.sql(
        f"""
        SELECT 
            column_name, 
            null_percentage, 
            (null_percentage/100 * count)::INT AS c_null, 
            ((1 - null_percentage/100) * count)::INT AS c_non_null,
            count AS total
        FROM (SUMMARIZE dossiers) 
        GROUP BY ALL
        ORDER BY null_percentage DESC

        """,
        engine=conn
    )


@app.cell
def _(conn, dossiers, mo):
    _df = mo.sql(
        f"""
        SUMMARIZE dossiers
        """,
        engine=conn
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## id
    approx_unique > distinct count id ?  => peut-être façon d'estimer
    """)


@app.cell
def _(conn, dossiers, mo):
    _df = mo.sql(
        f"""
        SELECT COUNT(DISTINCT id) FROM dossiers
        """,
        engine=conn
    )


@app.cell
def _(conn, dossiers, mo):
    _df = mo.sql(
        f"""
        SELECT d.id FROM dossiers d LIMIT 5;
        """,
        engine=conn
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## uid
    Sont bien uniques.

    ID du dossier ?
    """)


@app.cell
def _(conn, dossiers, mo):
    _df = mo.sql(
        f"""
        SELECT COUNT(DISTINCT id) FROM dossiers
        """,
        engine=conn
    )


@app.cell
def _(conn, dossiers, mo):
    _df = mo.sql(
        f"""
        SELECT 
        	dossiers.uid, 
        	COUNT(*) AS nb
        FROM dossiers
        GROUP BY ALL
        ORDER BY nb DESC;
        """,
        engine=conn
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## procedure
    26 procédures différentes
    """)


@app.cell
def _(conn, dossiers, mo):
    _df = mo.sql(
        f"""
        SELECT 
            d.procedure, 
            COUNT(*) AS nb 
        FROM dossiers d 
        GROUP BY d.procedure 
        ORDER BY nb DESC;
        """,
        engine=conn
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## titre
    doublons de titres ? -> 19 448 uniques dans le SUMMARIZE

    => 1123 titres en plus d'1 exemplaire
    """)


@app.cell
def _(conn, dossiers, mo):
    _df = mo.sql(
        f"""
        SELECT 
        	d.titre, 
        	COUNT(*) AS nb
        FROM dossiers d
        GROUP BY d.titre
        HAVING nb > 1
        ORDER BY nb DESC;
        """,
        engine=conn
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## titre_court
    221 vides

    Même étude sur les doublons.

    1187 doublons
    => peut paraître plus cohérent car sortes de "catégories" mais "elections et referendums", "Élections et référendums" et "Elections et référendums" ainsi que "parlement" et "Parlement" sensibles à la casse

    à normaliser ? ou au moins supprimer majuscules et accents ?
    """)


@app.cell
def _(conn, dossiers, mo):
    _df = mo.sql(
        f"""
        SELECT 
        	d.titre_court, 
        	COUNT(*) AS nb
        FROM dossiers d
        GROUP BY d.titre_court
        HAVING nb > 1
        ORDER BY nb DESC;
        """,
        engine=conn
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## statut
    """)


@app.cell
def _(conn, dossiers, mo):
    _df = mo.sql(
        f"""
        SELECT 
            d.statut, 
            COUNT(*) AS nb 
        FROM dossiers d 
        GROUP BY d.statut 
        ORDER BY nb DESC;
        """,
        engine=conn
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## denouement

    11 000 sans dénouement ?

    31 dossiers avec date_denouement sans denouement renseigné et dont le statut est toujours en cours

    Plusieurs dossiers sans date de depot, exemple : DLR5L15N35833
    """)


@app.cell
def _(conn, dossiers, mo):
    _df = mo.sql(
        f"""
        SELECT 
            d.denouement, 
            COUNT(*) AS nb 
        FROM dossiers d 
        GROUP BY d.denouement 
        ORDER BY nb DESC;
        """,
        engine=conn
    )


@app.cell
def _(conn, dossiers, mo):
    _df = mo.sql(
        f"""
        SELECT 
        *
        FROM dossiers d
        WHERE d.denouement is null AND d.date_denouement is not null
        ORDER BY d.date_denouement ASC
        """,
        engine=conn
    )


@app.cell
def _(conn, dossiers, mo):
    _df = mo.sql(
        f"""
        SELECT *
        FROM dossiers d
        WHERE d.denouement is null AND d.date_denouement is null
        ORDER BY d.date_denouement ASC
        """,
        engine=conn
    )


@app.cell
def _(conn, dossiers, mo):
    _df = mo.sql(
        f"""
        SELECT 
        	d.procedure,
            count(*)
        FROM dossiers d
        WHERE d.denouement is null AND d.date_denouement is null AND d.date_depot is null
        GROUP BY d.procedure
        """,
        engine=conn
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## date_depot

    Dossiers déposés du **28/10/1986** au **19/10/2026**
    """)


@app.cell
def _(conn, dossiers, mo):
    _df = mo.sql(
        f"""
        SELECT MIN(d.date_depot) FROM dossiers d;
        """,
        engine=conn
    )


@app.cell
def _(conn, dossiers, mo):
    _df = mo.sql(
        f"""
        SELECT MAX(d.date_depot) FROM dossiers d;
        """,
        engine=conn
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## date_denouement
    """)


@app.cell
def _(conn, dossiers, mo):
    _df = mo.sql(
        f"""
        SELECT MIN(d.date_denouement) FROM dossiers d;
        """,
        engine=conn
    )


@app.cell
def _(conn, dossiers, mo):
    _df = mo.sql(
        f"""
        SELECT MAX(d.date_denouement) FROM dossiers d;
        """,
        engine=conn
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## loi_numero

    17432 dossiers sans numero de loi

    Chaque numéro de loi renseigné est présent une ou deux fois.
    Exemple pour '2017-1206' qui est dans un dossier législatif (DLR5L15N35837) et projet de loi au Sénat (SENAT-pjl16-643)
    """)


@app.cell
def _(conn, dossiers, mo):
    _df = mo.sql(
        f"""
        SELECT 
            d.loi_numero, 
            COUNT(*) AS nb,
            -- ARRAY_AGG(expression [ORDER BY sorting_expression])
            -- DTE
        FROM dossiers d 
        GROUP BY d.loi_numero -- ARRAY AGG
        ORDER BY nb DESC;
        """,
        engine=conn
    )


@app.cell
def _(conn, dossiers, mo):
    _df = mo.sql(
        f"""
        SELECT * FROM dossiers d WHERE d.loi_numero = '2017-1206';
        """,
        engine=conn
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## loi_titre
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## loi_date_jo
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## url_legifrance
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## created_at
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## updated_at
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## import_id
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## source_hash
    """)


@app.cell
def _():
    return


if __name__ == "__main__":
    app.run()
