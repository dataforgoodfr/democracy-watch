
import duckdb
from pathlib import Path

from backend.search.model import DossierData, ArticleData, AmendementsData
from backend.search.constants import DOSSIERS_COLS, ARTICLES_COLS, AMENDEMENTS_COLS, DOSSIERS_TABLE


class DataCollectorDuckDb:
    def __init__(self, db_path: Path):
        self.conn = duckdb.connect(str(db_path), read_only=True)

    def collect_dossiers(self) -> list[DossierData]:
        dossier_cols = ", ".join(DOSSIERS_COLS)
        query = f"SELECT {dossier_cols} FROM {DOSSIERS_TABLE}"
        self.conn.sql(query)

    def collect_articles(self) -> list[ArticleData]:
        pass

    def collect_amendements(self) -> list[AmendementsData]:
        pass

    def collect_daa(self) -> list[list[DossierData],
                                  list[ArticleData],
                                  list[AmendementsData]]:
        pass


if __name__ == "__main__":
    pass

