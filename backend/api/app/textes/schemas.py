"""Textes : documents de la navette d'un dossier (projet, proposition, texte adopté…)."""

from datetime import date

from pydantic import BaseModel

from .. import model_types as model
from ..dossiers.schemas import DossierRef


class TexteRef(BaseModel):
    code_texte: str
    nature: model.NatureTexte
    number: int | None


class Texte(TexteRef):
    dossier: DossierRef
    chamber: model.Chambre
    term: int  # législature (AN) ou année de début de session (Sénat)
    ordre_textes: int  # rang dans le dossier : 1 = premier texte
    title: str | None
    submitted_on: date | None
