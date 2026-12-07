import os
from enum import Enum

import meilisearch
from dotenv import load_dotenv

from backend.search.data_collector import DataCollectorDuckDb

load_dotenv()


class TaskSelection(Enum):
    INDEX = "index"
    SEARCH = "search"


class MeilisearchApiKeySelection(Enum):
    INDEX = "ADMIN_KEY"
    SEARCH = "MEILISEARCH_URL"


task = TaskSelection.INDEX


class MeilisearchManager:
    def __init__(self, task: TaskSelection, data_collector: DataCollectorDuckDb):
        self.data_collector = data_collector
        if task == TaskSelection.INDEX:
            self.client = meilisearch.Client(
                os.environ.get("MEILISEARCH_URL", ""),
                os.environ.get(MeilisearchApiKeySelection.INDEX.value),
            )
        else:
            self.client = meilisearch.Client(
                os.environ.get("MEILISEARCH_URL", ""),
                os.environ.get(MeilisearchApiKeySelection.SEARCH.value),
            )

    def get_status(self):
        """
        Function that describe the stauts of the loaded client Meilisearch.
        Arguments:
            None

        Returns:
            (json): Status of the client

        """
        return self.client.get_all_stats()

    def create_index_dossiers(self, index_name: str):
        data = self.data_collector.collect_dossiers()
        info = self.client.index(index_name).add_documents(data, skip_creation=True)

    def create_index_articles(self, index_name: str):
        data = self.data_collector.collect_articles()
        info = self.client.index(index_name).add_documents(data, skip_creation=True)

    def create_index_amendements(self, index_name: str):
        data = self.data_collector.collect_amendements()
        info = self.client.index(index_name).add_documents(data, skip_creation=True)


if __name__ == "__main__":
    from backend.search.data_collector import DataCollectorDuckDb
    DB_PATH = "/home/mathieu/data_for_good/dfg-lab/dw/data/clair_dw_model_zstd.duckdb"
    db_collector = DataCollectorDuckDb(db_path=DB_PATH)
    task = TaskSelection.INDEX
    manager = MeilisearchManager(task, db_collector)
    print(manager.get_status())
