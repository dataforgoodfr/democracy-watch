import pandas as pd
from duckdb import DuckDBPyConnection
from pandas import DataFrame


class DataCollectorDuckDb:
    """
    Class that collect the data from a duckdb dump.
    It generates queries and collect into a list[dict] for indexing
    """

    def __init__(self, conn: DuckDBPyConnection):
        """
        Arguments:
            conn: DuckDB connector to the DuckLake

        Returns:
            None
        """
        self.conn = conn

    def query_dossiers(self) -> str:
        """
        Génère une query SQL pour récupérer les dossiers depuis la base DuckDB.

        Arguments:
            None

        Returns:
            str
        """
        query = """
        SELECT
            uid,
            legislature,
            procedure,
            titre,
            statut,
            denouement,
            derniere_decision,
            commission_saisie_au_fond_libelle,
            etape_libelle,
            expose_des_motifs,
            date_depot,
            date_dernier_acte,
            date_prochain_acte,
            date_promulgation,
            source
        FROM lake.dw_canutes.dossiers;
        """

        return query

    def query_articles(self) -> str:
        """
        Génère une query SQL pour récupérer les articles depuis la base DuckDB.

        Arguments:
            None

        Returns:
            str
        """
        query = """
        SELECT
            document_uid,
            item_id,
            libelle,
            supprime,
            contenu
        FROM lake.dw_canutes.articles;
        """

        return query

    def query_amendements(self) -> str:
        """
        Génère une query SQL pour récupérer les amendements depuis la base DuckDB.

        Arguments:
            None

        Returns:
            str
        """
        query = """
        SELECT
            a.uid,
            a.numero,
            a.dossier_uid,
            a.texte_uid,
            a.organe_examen_uid,
            a.parent_uid,
            a.article_vise,
            a.type_auteur,
            a.groupe_uid,
            a.statut,
            a.denouement,
            a.motif_denouement,
            a.dispositif,
            a.expose_sommaire,
            a.date_depot,
            a.date_denouement,
            p.nom as auteur_nom,
            p.prenom as auteur_prenom,
            a.source
            FROM lake.dw_canutes.amendements AS a
        LEFT JOIN lake.dw_canutes.personnes AS p
        ON a.auteur_uid = p.uid;
        """

        return query

    def collect_dossiers(self) -> list[dict]:
        """
        Fonction qui récupère depuis la base de donnée la table des dossiers
        et traite les nan en ''

        Arguments:
            None

        Returns:
            list[dict]
        """
        query = self.query_dossiers()
        data = self.conn.execute(query).fetchdf()
        date_cols = [
            "date_depot",
            "date_dernier_acte",
            "date_prochain_acte",
            "date_promulgation",
        ]
        data = DataCollectorDuckDb.datetime_transformer(data, date_cols)
        data = data.astype(object).where(pd.notna(data), None)

        return data.to_dict("records")

    def collect_articles(self) -> list[dict]:
        """
        Fonction qui récupère depuis la base de donnée la table des articles
        et traite les nan en ''

        Arguments:
            None

        Returns:
            list[dict]
        """
        query = self.query_articles()
        data = self.conn.execute(query).fetchdf()
        data["id"] = range(len(data))
        data = data.astype(object).where(pd.notna(data), None)

        return data.to_dict("records")

    def collect_amendements(self) -> list[dict]:
        """
        Fonction qui récupère depuis la base de donnée la table des amendements
        et traite les nan en ''

        Arguments:
            None

        Returns:
            list[dict]
        """
        query = self.query_amendements()
        data = self.conn.execute(query).fetchdf()
        date_cols = ["date_depot", "date_denouement"]
        data = DataCollectorDuckDb.datetime_transformer(data, date_cols)
        data = data.astype(object).where(pd.notna(data), None)

        return data.to_dict("records")

    @staticmethod
    def datetime_transformer(df: DataFrame, cols_name: list[str]) -> DataFrame:
        for col in cols_name:
            s = pd.to_datetime(df[col], errors="coerce", utc=True)
            df[col] = s.dt.strftime("%Y-%m-%dT%H:%M:%SZ").where(s.notna(), None)
        return df


if __name__ == "__main__":
    # uv run --with "duckdb==2.0.1" python -m backend.search.data_collector
    # uv run --with "duckdb==2.0.1" python -m pipeline.commit.ducklake.lake
    from dotenv import load_dotenv

    from pipeline.commit.ducklake.lake import connect

    load_dotenv()

    conn = connect()
    data_collector = DataCollectorDuckDb(conn)
    res = data_collector.collect_dossiers()
    print(res[0])
