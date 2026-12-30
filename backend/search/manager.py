import os
from enum import Enum
from typing import Any

import meilisearch
from meilisearch.models.task import Task, TaskInfo
from tqdm import tqdm

from backend.search.constants import INDEX_CONFIGS
from backend.search.data_collector import DataCollectorDuckDb


class TaskSelection(Enum):
    INDEX = "index"
    SEARCH = "search"


class MeilisearchApiKeySelection(Enum):
    INDEX = "MEILISEARCH_INDEX_KEY"
    SEARCH = "MEILISEARCH_SEARCH_KEY"


task = TaskSelection.INDEX


class MeilisearchManager:
    """
    Classe qui gère l'indexation et la recherche sur Meilisearch.
    L'indexation se fait avec un data collector fourni en entrée de la classe.
    """

    def __init__(self, task: TaskSelection, data_collector: DataCollectorDuckDb):
        """
        On charge le client en fonction de la tâche que l'on souhaite faire.
        L'indexation va prendre la clé spécifique à l'indexation/search dans le .env

        Arguments:
            task: Tâche que l'on souhaite effectuer parmi deux choix
                - TaskSelection.INDEX
                - TaskSelection.SEARCH

            data_collector: Classe du data collector pour récupérer les données

        Returns:
            None
        """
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

    def get_status(self) -> dict[str, Any]:
        """
        Fonction qui décrit l'état de notre indexation et stockage Meilisearch.

        Arguments:
            None

        Returns:
            json: Status du client Meilisearch

        """
        return self.client.get_all_stats()

    def get_status_task(self, task_uid: int) -> Task:
        """
        Retourne l'état d'une tâche lancée avec un uid.

        Arguments:
            task_uid: Id de la tâche lancée

        Returns:
            Classe qui donne les informations sur le status de la tâche.

        """
        return self.client.get_task(task_uid)

    def get_all_indexes(self) -> list[str]:
        """
        Get the list of all indexes in the meilisearch.

        Arguments:
            None

        Returns:
            list: List of indexes
        """
        return [idx.uid for idx in self.client.get_indexes()["results"]]

    def ensure_indexes(self):
        """
        Permet de vérifier et de créer des index s'ils n'existent pas avec le nom et la primary
        key configurédans le fichier constants.py.

        Arguments:
            None

        Returns:
            None
        """
        all_indexes = self.client.get_indexes()
        existing_uids = {idx.uid for idx in all_indexes["results"]}

        for index_name, params in INDEX_CONFIGS.items():
            if index_name in existing_uids:
                print(f'Index "{index_name}" already exists.')
            else:
                print(f'Creating index "{index_name}"...')
                task = self.client.create_index(index_name, {"primaryKey": params["primary_key"]})
                self.client.wait_for_task(task.task_uid)

    def _remove_index(self, index_name: str) -> TaskInfo:
        """
        Remove an existing index given an index name.

        Arguments:
            index_name: Name of the index

        Returns:
            task: Information about the task
        """
        task = self.client.delete_index(index_name)
        return task

    def _index_dossiers(self, index_name: str = "dossiers") -> TaskInfo:
        """
        Lance l'indexage des dossiers à partir d'un nom d'index et primary key 'uid'.

        Arguments:
            index_name: Nom de l'index

        Returns:
            task: Information sur la tâche d'indexation
        """
        self.ensure_indexes()
        data = self.data_collector.collect_dossiers()
        task = self.client.index(index_name).add_documents(data)

        return task

    def _index_articles(self, index_name: str = "articles") -> TaskInfo:
        """
        Lance l'indexage des dossiers à partir d'un nom d'index et primary key 'id'.

        Arguments:
            index_name: Nom de l'index

        Returns:
            task: Information sur la tâche d'indexation
        """
        self.ensure_indexes()
        data = self.data_collector.collect_articles()
        task = self.client.index(index_name).add_documents(data)

        return task

    def _index_amendements(
        self, index_name: str = "amendements", batch_size: int = 10_000
    ) -> list[TaskInfo]:
        """
        Lance l'indexage en batch des amendements à partir d'un nom d'index et primary key 'uid'

        Arguments:
            index_name: Nom de l'index
            batach_size: Taille du batch pour l'indexage

        Returns:
            list_tasks: Liste des information sur la tâche d'indexation
        """
        self.ensure_indexes()
        list_tasks = []
        index = self.client.index(index_name)
        data = self.data_collector.collect_amendements()
        for i in tqdm(range(0, len(data), batch_size), desc="Batches"):
            batch = data[i : i + batch_size]
            task = index.add_documents(batch)
            list_tasks.append(task)
            print(f"Batch [{i}:{i + len(batch)}] -> {task}")

        return list_tasks

    def search_index(self, index_name: str, query: str) -> list[dict[str, Any]]:
        """
        Recherche (Full text) dans un index pour une query donné. Sans filtrage metadata.

        Arguments:
            index_name: Nom de l'index
            query: Reqête de l'utilisateur pour la recherche

        Returns:
            list[dict[str, Any]]: Tout les documents correspondant à la recherche.
        """
        results = self.client.index(index_name).search(query)
        return results["hits"]


if __name__ == "__main__":
    # uv run --with "duckdb==2.0.1" python -m backend.search.manager
    from pipeline.commit.ducklake.lake import connect

    conn = connect()
    data_collector = DataCollectorDuckDb(conn)
    task = TaskSelection.SEARCH
    manager = MeilisearchManager(task, data_collector)
    task = manager._index_articles()
    task = manager._index_dossiers()
    task = manager._index_amendements()
    # res = manager.search_index(index_name="amendements", query="jeux vidéos")
    # print(res[0])
