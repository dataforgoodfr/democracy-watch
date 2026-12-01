from pathlib import Path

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
