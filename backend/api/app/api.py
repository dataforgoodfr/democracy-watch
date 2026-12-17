"""API FastAPI de Democracy Watch.

Lancement en local, depuis la racine du repo :
uv run uvicorn backend.api.app.api:app --reload
ou
uv run python -m backend.api.app.api
"""

from fastapi import FastAPI

from .routes.health import router as health_router
from .routes.search import router as search_router

app = FastAPI(title="Democracy Watch API")
app.include_router(health_router)
app.include_router(search_router)

if __name__ == "__main__":
    # pour une execution en local
    # depuis la racine /democracy-watch, executer:
    # uv run python -m backend.api.app.api

    import uvicorn

    # chemin d'import en chaîne : nécessaire pour que --reload recharge l'application
    uvicorn.run("backend.api.app.api:app", reload=True)
