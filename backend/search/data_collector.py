from pathlib import Path

import duckdb
import pandas as pd


class DataCollectorDuckDb:
    """
    Class that collect the data from a duckdb dump.
    It generates queries and collect into a list[dict] for indexing
    """

    def __init__(self, db_path: Path):
        """
        Arguments:
            db_path: Path du dumb .duckdb

        Returns:
            None
        """
        self.conn = duckdb.connect(str(db_path), read_only=True)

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
            procedure,
            CAST(statut AS VARCHAR) AS statut,
            CAST(denouement AS VARCHAR) AS denouement,
            strftime(date_depot, '%Y-%m-%d')AS date_depot,
            strftime(date_denouement, '%Y-%m-%d')AS date_denouement
        FROM dossiers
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
            id,
            libelle,
            contenu
        FROM articles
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
            uid,
            CAST(statut AS VARCHAR) AS statut,
            CAST(denouement AS VARCHAR) AS denouement,
            dispositif,
            expose_sommaire,
            strftime(date_depot, '%Y-%m-%d')AS date_depot,
            strftime(date_denouement, '%Y-%m-%d')AS date_denouement
        FROM amendements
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
        df = data.where(pd.notna(data), "")

        return df.to_dict("records")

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
        df = data.where(pd.notna(data), "")

        return df.to_dict("records")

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
        df = data.where(pd.notna(data), "")

        return df.to_dict("records")


if __name__ == "__main__":
    db_path = "./clair_dw_model_zstd.duckdb"
    data_collector = DataCollectorDuckDb(db_path=db_path)
    dossiers = data_collector.collect_dossiers()
    print(dossiers[0])
