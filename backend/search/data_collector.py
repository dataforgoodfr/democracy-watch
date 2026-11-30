
import duckdb
from pathlib import Path


class DataCollectorDuckDb:
    def __init__(self, db_path: Path):
        self.conn = duckdb.connect(str(db_path), read_only=True)

    def collect_dossiers(self):
        pass

    def collect_articles(self):
        pass

    def collect_amendements(self):
        pass

    def collect_daa(self):
        pass


if __name__ == "__main__":
    pass

