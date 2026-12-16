"""API FastAPI de Democracy Watch.

Lancement en local :
uv run uvicorn backend.api.app.api:app --reload
"""

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.app.projections import router as projections_router


def cors_origins() -> list[str]:
    """Les origines de CORS_ORIGINS, séparées par des virgules ; localhost:3000 par défaut."""
    value = os.environ.get("CORS_ORIGINS", "")
    return [o.strip() for o in value.split(",") if o.strip()] or ["http://localhost:3000"]


app = FastAPI(title="Democracy Watch API")
# Le front appelle l'API depuis le navigateur (ssr: false) : son origine doit être autorisée.
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins(),
    allow_methods=["GET"],
)
app.include_router(projections_router)


@app.get("/health")
def health() -> dict[str, str]:
    """Indique que l'API répond."""
    return {"status": "ok"}
