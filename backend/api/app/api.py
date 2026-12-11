"""API FastAPI de Democracy Watch.

Lancement en local :
uv run uvicorn backend.api.app.api:app --reload
"""

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.app.projections import router as projections_router

app = FastAPI(title="Democracy Watch API")
# Le front appelle l'API depuis le navigateur (ssr: false) : son origine doit être autorisée.
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("CORS_ORIGINS", "http://localhost:3000").split(","),
    allow_methods=["GET"],
)
app.include_router(projections_router)


@app.get("/health")
def health() -> dict[str, str]:
    """Indique que l'API répond."""
    return {"status": "ok"}
