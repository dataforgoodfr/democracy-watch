"""API FastAPI de Democracy Watch.

Lancement en local :
uv run uvicorn backend.api.app.api:app --reload
"""

from fastapi import FastAPI

from .routes.health import router as health_router
from .routes.search import router as search_router

app = FastAPI(title="Democracy Watch API")
app.include_router(health_router)
app.include_router(search_router)
