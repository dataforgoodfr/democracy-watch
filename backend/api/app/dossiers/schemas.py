"""Dossiers : sommet de la hiérarchie législative (dossier > texte > article > amendement)."""

from datetime import date

from pydantic import BaseModel

from .. import model_types as model
from ..organes.schemas import OrganeRef


class DossierRef(BaseModel):
    code_dossier: str
    title: str
    short_title: str | None


class Loi(BaseModel):
    """Loi issue d'un dossier promulgué."""

    number: str | None
    title: str | None
    published_on: date | None
    legifrance_url: str | None


class Dossier(DossierRef):
    procedure_dossier: model.ProcedureParlementaire | None
    procedure_label: str | None
    status: model.StatutDossier
    outcome: model.DenouementDossier | None
    submitted_on: date | None
    outcome_on: date | None
    loi: Loi | None
    stage_code: str | None  # étape en cours de la navette
    stage_label: str | None
    last_decision: str | None
    last_act_on: date | None
    next_act_on: date | None
    commission_fond: OrganeRef | None  # commission saisie au fond
