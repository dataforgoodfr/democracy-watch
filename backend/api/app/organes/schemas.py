"""Organes : sommet de la hiérarchie des acteurs (organe > groupe politique > personne)."""

from datetime import date

from pydantic import BaseModel

from .. import model_types as model


class TypeOrgane(BaseModel):
    """Référentiel à part, hors hiérarchie : sert de filtre aux organes."""

    code: model.TypeOrgane
    label: str
    family: model.FamilleOrgane
    chamber: model.Chambre | None


class OrganeRef(BaseModel):
    code_organe: str
    organe_type: model.TypeOrgane
    name: str
    short_name: str | None


class Organe(OrganeRef):
    type_label: str
    family: model.FamilleOrgane
    chamber: model.Chambre | None
    code_organe_parent: str | None
    start_date: date | None
    end_date: date | None
