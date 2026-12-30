"""Amendements : bas de la hiérarchie législative, rattachés à leur article, texte et dossier."""

from datetime import date, datetime

from pydantic import BaseModel

from .. import model_types as model
from ..articles.schemas import ArticleRef
from ..dossiers.schemas import DossierRef
from ..groupes_politiques.schemas import GroupePolitiqueRef
from ..organes.schemas import OrganeRef
from ..personnes.schemas import PersonneRef
from ..textes.schemas import TexteRef


class Amendement(BaseModel):
    code_amendement: str
    number: str
    dossier: DossierRef
    texte: TexteRef
    article: ArticleRef | None  # NULL si l'emplacement visé n'a pas été résolu
    targeted_article: str | None  # libellé source, ex. « APRÈS ART. 2 »
    paragraph_number: int | None
    code_amendement_parent: str | None  # sous-amendement : l'amendement visé
    examining_organe: OrganeRef | None  # commission ou séance
    author: PersonneRef | None
    author_organe: OrganeRef | None  # auteur institutionnel : Gouvernement, commission
    groupe: GroupePolitiqueRef | None  # groupe de l'auteur au dépôt
    status: model.StatutAmendement
    outcome: model.CategorieDenouement | None
    outcome_reason: model.MotifDenouement | None
    submitted_on: date | None
    outcome_at: datetime | None
    body: str | None  # dispositif
    explanation: str | None  # exposé sommaire
