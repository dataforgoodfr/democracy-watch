from pydantic import BaseModel


class DossierData(BaseModel):
    uid: str
    procedure: str
    status: str
    titre: str
    statut: str
    denouement: str
    date_depot: str
    date_update: str
    date_denouement: str


class ArticleData(BaseModel):
    numero: str
    libele: str
    contenu: str


class AmendementsData(BaseModel):
    uid: str
    texte: str
    dispositif: str
    expose_sommaire: str
    date_depot: str
    date_creation: str
    # auteur: str
