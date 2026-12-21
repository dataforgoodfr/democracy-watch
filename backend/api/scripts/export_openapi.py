"""Écrit le contrat OpenAPI sur la sortie standard, sans lire de données ni démarrer le serveur."""

import json
from typing import Any

from backend.api.app.core.config import Settings
from backend.api.app.main import create_app


def build_document() -> dict[str, Any]:
    app = create_app(Settings(_env_file=None, DATA_PATH=None, API_PASSWORD=None))
    return app.openapi()


if __name__ == "__main__":
    print(json.dumps(build_document(), ensure_ascii=False, indent=2))
