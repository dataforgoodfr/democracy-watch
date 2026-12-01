import duckdb
from pathlib import Path

from backend.search.constants import DOSSIERS_COLS, ARTICLES_COLS, AMENDEMENTS_COLS, \
    DOSSIERS_TABLE, ARTICLES_TABLE, AMENDEMENTS_TABLE


class DataCollectorDuckDb:
    def __init__(self, db_path: Path):
        self.conn = duckdb.connect(str(db_path), read_only=True)

    def collect_dossiers(self) -> list[dict]:
        cols = ", ".join(DOSSIERS_COLS)
        query = f"SELECT {cols} FROM {DOSSIERS_TABLE}"
        data = self.conn.execute(query).fetchdf().to_dict("records")
        return data

    def collect_articles(self) -> list[dict]:
        cols = ", ".join(ARTICLES_COLS)
        query = f"SELECT {cols} FROM {ARTICLES_TABLE}"
        data = self.conn.execute(query).fetchdf().to_dict("records")
        return data

    def collect_amendements(self) -> list[dict]:
        cols = ", ".join(AMENDEMENTS_COLS)
        query = f"SELECT {cols} FROM {AMENDEMENTS_TABLE}"
        data = self.conn.execute(query).fetchdf().to_dict("records")
        return data

    def collect_daa(self) -> list[list[dict], list[dict], list[dict]]:
        pass


if __name__ == "__main__":
    pass

