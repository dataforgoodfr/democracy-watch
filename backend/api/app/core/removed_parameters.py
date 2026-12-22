"""Anciens noms de paramètres : refusés plutôt qu'ignorés, pour ne pas élargir la réponse."""

from fastapi import HTTPException, Request

REMOVED = ("dossier_uid", "texte_uid", "article_uid", "organe_uid", "groupe_uid")


def reject_removed_parameters(request: Request) -> None:
    if names := [name for name in REMOVED if name in request.query_params]:
        raise HTTPException(422, "Paramètres supprimés : " + ", ".join(names))
