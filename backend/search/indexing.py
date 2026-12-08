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
    SEARCH = "SEARCH_KEY"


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

    def get_status_indexing(self, task_uid: int):
        return self.client.get_task(task_uid)

    def create_index_dossiers(self, index_name: str):
        data = self.data_collector.collect_dossiers()
        info = self.client.index(index_name).add_documents(data, primary_key="uid")
        print(info)

    def create_index_articles(self, index_name: str):
        data = self.data_collector.collect_articles()
        info = self.client.index(index_name).add_documents(data, primary_key="id")
        print(info)

    def create_index_amendements(self, index_name: str, batch_size: int = 10_000):
        index = self.client.index(index_name)
        data = self.data_collector.collect_amendements()
        for start in range(0, len(data), batch_size):
            batch = data[start : start + batch_size]
            info = index.add_documents(batch)
            print(f"Batch [{start}:{start + len(batch)}] -> {info}")

    def search_index(self, index_name: str, query: str):
        results = self.client.index(index_name).search(query)
        return results["hits"]


if __name__ == "__main__":
    from backend.search.data_collector import DataCollectorDuckDb

    # DB_PATH = "/home/mathieu/dfg_2026/dfg-lab/clair_dw_model_zstd.duckdb"
    DB_PATH = "/home/mathieu/data_for_good/dfg-lab/dw/data/clair_dw_model_zstd.duckdb"
    db_collector = DataCollectorDuckDb(db_path=DB_PATH)
    task = TaskSelection.INDEX
    manager = MeilisearchManager(task, db_collector)
    # manager.create_index_amendements("amendements")
    # print(manager.get_status())
    res = manager.search_index("dossiers", "agriculture")
    print(res)
