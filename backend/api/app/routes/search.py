"""Route de recherche plein texte."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from ..dependencies import get_settings
from ..model.search import SearchParams, SearchResponse
from ..search_client import MeilisearchSearchClient
from ..exceptions import SearchUnavailable
from ..interfaces.search import SearchProtocol
from ..settings import SearchSettings

router = APIRouter(prefix="/search", tags=["search"])


@router.get("")
def search(
    params: Annotated[SearchParams, Query()],
    settings: Annotated[SearchSettings, Depends(get_settings)],
) -> SearchResponse:
    """Recherche plein texte, paginée par limit et offset."""
    client: SearchProtocol = MeilisearchSearchClient.from_settings(settings)
    try:
        return client.search(params)
    except SearchUnavailable as error:
        raise HTTPException(status_code=503, detail="Moteur de recherche indisponible") from error
