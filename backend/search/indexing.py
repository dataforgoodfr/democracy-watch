import os

from enum import Enum
import meilisearch
from dotenv import load_dotenv

from backend.search.model import DossierData, ArticleData, AmendementsData


load_dotenv()


class TaskSelection(Enum):
    INDEX = "index"
    SEARCH = "search"


class MeilisearchApiKeySelection(Enum):
    INDEX = "ADMIN_KEY"
    SEARCH = "MEILISEARCH_URL"


task = TaskSelection.INDEX

class MeilisearchManager:
    def __init__(self, task: TaskSelection):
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

    def create_index_dossiers(self, data: list[DossierData]):
        pass

    def create_index_articles(self, data: list[ArticleData]):
        pass

    def create_index_amendements(self, data: list[AmendementsData]):
        pass


if __name__ == "__main__":
    task = TaskSelection.INDEX
    manager = MeilisearchManager(task)
    print(manager.get_status())
