from pathlib import Path
import pandas as pd
import duckdb

from backend.search.constants import (
    AMENDEMENTS_COLS,
    AMENDEMENTS_TABLE,
    ARTICLES_COLS,
    ARTICLES_TABLE,
    DOSSIERS_COLS,
    DOSSIERS_TABLE,
)


class DataCollectorDuckDb:
    def __init__(self, db_path: Path):
        self.conn = duckdb.connect(str(db_path), read_only=True)

    def query_dossiers(self):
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


    def query_articles(self):
        query = """
        SELECT
            id,
            libelle,
            contenu
        FROM articles
        """

        return query

    def query_amendements(self):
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
        cols = ", ".join(DOSSIERS_COLS)
        query = self.query_dossiers()
        # query = f"SELECT {cols} FROM {DOSSIERS_TABLE}"
        data = self.conn.execute(query).fetchdf()
        df = data.where(pd.notna(data), "")
        return df.to_dict("records")

    def collect_articles(self) -> list[dict]:
        # cols = ", ".join(ARTICLES_COLS)
        # query = f"SELECT {cols} FROM {ARTICLES_TABLE}"
        query = self.query_articles()
        data = self.conn.execute(query).fetchdf()
        df = data.where(pd.notna(data), "")
        return df.to_dict("records")

    def collect_amendements(self) -> list[dict]:
        # cols = ", ".join(AMENDEMENTS_COLS)
        # query = f"SELECT {cols} FROM {AMENDEMENTS_TABLE}"
        query = self.query_amendements()
        data = self.conn.execute(query).fetchdf()
        df = data.where(pd.notna(data), "")
        return df.to_dict("records")

    def collect_daa(self) -> list[list[dict], list[dict], list[dict]]:
        pass


if __name__ == "__main__":
    pass
