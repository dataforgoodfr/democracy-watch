"""Types du modèle de données : un StrEnum par ENUM, un type par table.

FICHIER GÉNÉRÉ depuis pipeline/sql/20_model/legal : ne pas le modifier à la main.
Modifier le SQL, puis lancer `make model-types`.
"""

from datetime import date, datetime
from enum import StrEnum

from pydantic import BaseModel


class CategorieDenouement(StrEnum):
    ADOPTE = "adopte"
    REJETE = "rejete"
    RETIRE = "retire"
    TOMBE = "tombe"
    NON_SOUTENU = "non_soutenu"
    IRRECEVABLE = "irrecevable"
    AUTRE = "autre"


class Chambre(StrEnum):
    ASSEMBLEE = "assemblee"
    SENAT = "senat"
    PARLEMENT_EUROPEEN = "parlement_europeen"


class Civilite(StrEnum):
    M = "m"
    MME = "mme"


class DenouementDossier(StrEnum):
    PROMULGUE = "promulgue"
    ADOPTE = "adopte"
    REJETE = "rejete"
    CADUC = "caduc"
    FUSIONNE = "fusionne"
    RETIRE = "retire"


class DenouementScrutin(StrEnum):
    ADOPTE = "adopte"
    REJETE = "rejete"


class FamilleOrgane(StrEnum):
    INSTANCE = "instance"
    GROUPE = "groupe"
    COMMISSION = "commission"
    MISSION = "mission"
    DELEGATION = "delegation"
    GOUVERNEMENT = "gouvernement"
    JURIDICTION = "juridiction"
    EXTERNE = "externe"


class Genre(StrEnum):
    FEMME = "femme"
    HOMME = "homme"
    NON_BINAIRE = "non_binaire"


class MotifDenouement(StrEnum):
    ADOPTE_MODIFIE = "adopte_modifie"
    RETIRE_AVANT_PUBLICATION = "retire_avant_publication"
    RETIRE_APRES_PUBLICATION = "retire_apres_publication"
    RETIRE_AVANT_SEANCE = "retire_avant_seance"
    IRRECEVABLE_40_CHARGE = "irrecevable_40_charge"
    IRRECEVABLE_40_AUTRE = "irrecevable_40_autre"
    IRRECEVABLE_GAGE = "irrecevable_gage"
    IRRECEVABLE_CREDITS = "irrecevable_credits"
    IRRECEVABLE_LOLF = "irrecevable_lolf"
    IRRECEVABLE_LOLF_AUTRE = "irrecevable_lolf_autre"
    IRRECEVABLE_LOLFSS = "irrecevable_lolfss"
    IRRECEVABLE_LOLFSS_AUTRE = "irrecevable_lolfss_autre"
    IRRECEVABLE_PREMIERE_PARTIE = "irrecevable_premiere_partie"
    IRRECEVABLE_SECONDE_PARTIE = "irrecevable_seconde_partie"
    IRRECEVABLE_98 = "irrecevable_98"
    IRRECEVABLE_AUTRE = "irrecevable_autre"
    CAVALIER_45 = "cavalier_45"
    CAVALIER_SOCIAL = "cavalier_social"
    CAVALIER_BUDGETAIRE = "cavalier_budgetaire"
    ENTONNOIR_45 = "entonnoir_45"
    CMP_45 = "cmp_45"
    SATISFAIT_INOPERANT_42 = "satisfait_inoperant_42"
    DOMAINE_LOI_41 = "domaine_loi_41"
    REGLEMENTAIRE_37 = "reglementaire_37"
    HABILITATION_38 = "habilitation_38"
    INJONCTION_20 = "injonction_20"
    ORDRE_DU_JOUR_48 = "ordre_du_jour_48"
    RATIFICATION_53 = "ratification_53"
    LOI_ORGANIQUE_127 = "loi_organique_127"
    HORS_CHAMP = "hors_champ"
    HORS_DELAIS = "hors_delais"
    DOUBLON = "doublon"
    EFFACE = "efface"
    SATISFAIT = "satisfait"
    NON_EXAMINE = "non_examine"


class NatureTexte(StrEnum):
    PROJET = "projet"
    PROPOSITION = "proposition"
    TEXTE_COMMISSION = "texte_commission"
    TEXTE_ADOPTE = "texte_adopte"


class NiveauFormation(StrEnum):
    SANS_DIPLOME = "sans_diplome"
    SECONDAIRE = "secondaire"
    BAC = "bac"
    BAC_2 = "bac_2"
    LICENCE = "licence"
    MASTER = "master"
    DOCTORAT = "doctorat"
    GRANDE_ECOLE = "grande_ecole"


class ObjetVote(StrEnum):
    AMENDEMENT = "amendement"
    ARTICLE = "article"
    ENSEMBLE = "ensemble"
    MOTION = "motion"
    CREDITS = "credits"
    DECLARATION = "declaration"
    AUTRE = "autre"


class PositionDiscussion(StrEnum):
    PREMIER = "premier"
    MILIEU = "milieu"
    DERNIER = "dernier"


class PositionVote(StrEnum):
    POUR = "pour"
    CONTRE = "contre"
    ABSTENTION = "abstention"
    NON_VOTANT = "non_votant"
    ABSENT = "absent"


class ProcedureParlementaire(StrEnum):
    LOI_ORDINAIRE = "loi_ordinaire"
    LOI_ORGANIQUE = "loi_organique"
    LOI_CONSTITUTIONNELLE = "loi_constitutionnelle"
    LOI_PROGRAMMATION = "loi_programmation"
    LOI_FINANCES = "loi_finances"
    LOI_FINANCES_RECTIFICATIVE = "loi_finances_rectificative"
    LOI_APPROBATION_COMPTES = "loi_approbation_comptes"
    LOI_FINANCEMENT_SECU = "loi_financement_secu"
    LOI_FINANCEMENT_SECU_RECTIFICATIVE = "loi_financement_secu_rectificative"
    RATIFICATION_TRAITE = "ratification_traite"
    LOI_REFERENDUM_ART11 = "loi_referendum_art11"
    RESOLUTION = "resolution"
    RESOLUTION_34_1 = "resolution_34_1"
    RESOLUTION_EUROPEENNE = "resolution_europeenne"
    RESOLUTION_REGLEMENT = "resolution_reglement"
    COMMISSION_ENQUETE = "commission_enquete"
    PREROGATIVES_COMMISSION_ENQUETE = "prerogatives_commission_enquete"
    MISSION_INFORMATION = "mission_information"
    RAPPORT_INFORMATION = "rapport_information"
    MOTION_REFERENDAIRE = "motion_referendaire"
    ENGAGEMENT_RESPONSABILITE = "engagement_responsabilite"
    DECLARATION_GOUVERNEMENT = "declaration_gouvernement"
    MESSAGE_PRESIDENT_REPUBLIQUE = "message_president_republique"
    ALLOCUTION_PRESIDENT_ASSEMBLEE = "allocution_president_assemblee"
    RESPONSABILITE_PENALE_PRESIDENT = "responsabilite_penale_president"
    IMMUNITE = "immunite"
    PETITION = "petition"


class QualiteMandat(StrEnum):
    MEMBRE = "membre"
    MEMBRE_TITULAIRE = "membre_titulaire"
    MEMBRE_SUPPLEANT = "membre_suppleant"
    MEMBRE_DE_DROIT = "membre_de_droit"
    MEMBRE_BUREAU = "membre_bureau"
    PRESIDENT = "president"
    PRESIDENT_DE_DROIT = "president_de_droit"
    PRESIDENT_DELEGUE = "president_delegue"
    PRESIDENT_EXECUTIF = "president_executif"
    CO_PRESIDENT = "co_president"
    VICE_PRESIDENT = "vice_president"
    VICE_PRESIDENT_DELEGUE = "vice_president_delegue"
    VICE_PRESIDENT_HONNEUR = "vice_president_honneur"
    SECRETAIRE = "secretaire"  # pragma: allowlist secret
    SECRETAIRE_ADJOINT = "secretaire_adjoint"  # pragma: allowlist secret
    SECRETAIRE_GENERAL = "secretaire_general"  # pragma: allowlist secret
    SECRETAIRE_GENERAL_ADJOINT = "secretaire_general_adjoint"  # pragma: allowlist secret
    QUESTEUR = "questeur"
    TRESORIER = "tresorier"
    TRESORIER_ADJOINT = "tresorier_adjoint"
    RAPPORTEUR = "rapporteur"
    CO_RAPPORTEUR = "co_rapporteur"
    RAPPORTEUR_ADJOINT = "rapporteur_adjoint"
    RAPPORTEUR_GENERAL = "rapporteur_general"
    RAPPORTEUR_SPECIAL = "rapporteur_special"
    RAPPORTEUR_POUR_AVIS = "rapporteur_pour_avis"
    RAPPORTEUR_THEMATIQUE = "rapporteur_thematique"
    PORTE_PAROLE = "porte_parole"
    DELEGUE = "delegue"
    REPRESENTANT = "representant"
    REPRESENTANT_SUPPLEANT = "representant_suppleant"
    CHEF = "chef"
    PRESIDENT_REPUBLIQUE = "president_republique"
    PREMIER_MINISTRE = "premier_ministre"
    MINISTRE = "ministre"
    MINISTRE_DELEGUE = "ministre_delegue"
    SECRETAIRE_ETAT = "secretaire_etat"  # pragma: allowlist secret
    EN_MISSION = "en_mission"
    COLLABORATEUR = "collaborateur"
    AUTRE = "autre"


class StatutAmendement(StrEnum):
    EN_RECEVABILITE = "en_recevabilite"
    A_DISCUTER = "a_discuter"
    EN_TRAITEMENT = "en_traitement"
    TRAITE = "traite"


class StatutDossier(StrEnum):
    EN_COURS = "en_cours"
    CLOS = "clos"


class StatutImport(StrEnum):
    EN_COURS = "en_cours"
    TERMINE = "termine"
    ECHOUE = "echoue"


class StatutReunion(StrEnum):
    CONFIRME = "confirme"
    ANNULE = "annule"


class TypeCoordonnee(StrEnum):
    EMAIL = "email"
    TELEPHONE = "telephone"
    TELECOPIE = "telecopie"
    SITE = "site"
    BLOG = "blog"
    PAGE_INSTITUTIONNELLE = "page_institutionnelle"
    X = "x"
    FACEBOOK = "facebook"
    INSTAGRAM = "instagram"
    LINKEDIN = "linkedin"
    BLUESKY = "bluesky"
    THREADS = "threads"
    TIKTOK = "tiktok"
    YOUTUBE = "youtube"
    TUMBLR = "tumblr"
    MEDIAPART = "mediapart"
    HUFFPOST = "huffpost"


class TypeIntervention(StrEnum):
    INTERVENTION = "intervention"
    INTERRUPTION = "interruption"
    QUESTION = "question"
    REPONSE_GOUVERNEMENT = "reponse_gouvernement"
    EXPLICATION_VOTE = "explication_vote"


class TypeLienOrgane(StrEnum):
    MEMBRE_DE = "membre_de"
    SUCCEDE_A = "succede_a"
    AFFILIE_A = "affilie_a"


class TypeOrgane(StrEnum):
    ASSEMBLEE = "ASSEMBLEE"
    SENAT = "SENAT"
    BUREAU = "BUREAU"
    CONFPT = "CONFPT"
    GP = "GP"
    GROUPESENAT = "GROUPESENAT"
    PARPOL = "PARPOL"
    ALLIANCE = "ALLIANCE"
    GA = "GA"
    GE = "GE"
    GEVI = "GEVI"
    COMPER = "COMPER"
    COMSENAT = "COMSENAT"
    CMP = "CMP"
    CNPE = "CNPE"
    CNPS = "CNPS"
    COMSPSENAT = "COMSPSENAT"
    COMNL = "COMNL"
    MISINFO = "MISINFO"
    MISINFOCOM = "MISINFOCOM"
    MISINFOPRE = "MISINFOPRE"
    DELEG = "DELEG"
    DELEGBUREAU = "DELEGBUREAU"
    DELEGSENAT = "DELEGSENAT"
    OFFPAR = "OFFPAR"
    GOUVERNEMENT = "GOUVERNEMENT"
    MINISTERE = "MINISTERE"
    PRESREP = "PRESREP"
    CONSTITU = "CONSTITU"
    HCJ = "HCJ"
    CJR = "CJR"
    API = "API"
    ORGEXTPARL = "ORGEXTPARL"


class TypePeriode(StrEnum):
    LEGISLATURE = "legislature"
    SESSION_SENAT = "session_senat"
    LEGISLATURE_EUROPEENNE = "legislature_europeenne"


class TypeReunion(StrEnum):
    SEANCE = "seance"
    COMMISSION = "commission"
    INITIATIVE_PARLEMENTAIRE = "initiative_parlementaire"


class TypeVote(StrEnum):
    ORDINAIRE = "ordinaire"
    SOLENNEL = "solennel"
    MOTION_CENSURE = "motion_censure"


class AmendementsRow(BaseModel):
    id: int
    code_amendement: str
    texte_id: int
    dossier_id: int
    article_id: int | None
    parent_id: int | None
    organe_examen_id: int | None
    deliberation: int | None
    auteur_id: int | None
    auteur_organe_id: int | None
    groupe_id: int | None
    numero: str
    numero_ordre: int | None
    article_vise: str | None
    alinea_numero: int | None
    statut: StatutAmendement
    denouement: CategorieDenouement | None
    motif_denouement: MotifDenouement | None
    date_depot: date | None
    date_denouement: datetime | None
    est_racine: bool
    parent_doit_etre_racine: bool | None
    dispositif: str | None
    expose_sommaire: str | None
    discussion_commune_id: int | None
    discussion_identique_id: int | None
    position_commune: PositionDiscussion | None
    position_identique: PositionDiscussion | None
    created_at: datetime
    updated_at: datetime
    import_id: int | None
    source_hash: str | None


class AmendementCosignatairesRow(BaseModel):
    amendement_id: int
    personne_id: int
    dossier_id: int
    rang: int | None
    created_at: datetime
    updated_at: datetime
    import_id: int | None


class AmendementDiscussionsRow(BaseModel):
    amendement_id: int
    reunion_id: int | None
    cle_tri: str | None
    created_at: datetime
    updated_at: datetime
    import_id: int | None


class ArticlesRow(BaseModel):
    id: int
    texte_id: int
    ordre: int | None
    ordre_ref: int | None
    ordre_place: int
    est_emplacement: bool
    est_supprime: bool
    numero: str | None
    libelle: str
    contenu: str | None
    alineas: list[str] | None
    created_at: datetime
    updated_at: datetime
    import_id: int | None


class ArticleFiliationsRow(BaseModel):
    article_id: int
    article_source_id: int
    created_at: datetime
    updated_at: datetime
    import_id: int | None


class CirconscriptionsRow(BaseModel):
    id: int
    code: str
    departement: str
    numero: int | None
    libelle: str
    created_at: datetime
    updated_at: datetime
    import_id: int | None


class DossiersRow(BaseModel):
    id: int
    code_dossier: str
    procedure_dossier: ProcedureParlementaire | None
    titre: str
    titre_court: str | None
    statut: StatutDossier
    denouement: DenouementDossier | None
    date_depot: date | None
    date_denouement: date | None
    loi_numero: str | None
    loi_titre: str | None
    loi_date_jo: date | None
    url_legifrance: str | None
    etape_code: str | None
    etape_libelle: str | None
    derniere_decision: str | None
    date_dernier_acte: date | None
    date_prochain_acte: date | None
    commission_fond_id: int | None
    created_at: datetime
    updated_at: datetime
    import_id: int | None
    source_hash: str | None


class GroupesPolitiquesRow(BaseModel):
    organe_id: int
    organe_type: TypeOrgane
    couleur: str | None
    logo_url: str | None
    position_politique: str | None
    created_at: datetime
    updated_at: datetime
    import_id: int | None


class ImportsRow(BaseModel):
    id: int
    source_name: str
    jeu_de_donnees: str
    statut: StatutImport
    debut: datetime
    fin: datetime | None
    nb_lignes_ecrites: int | None
    version_chargeur: str | None
    created_at: datetime
    updated_at: datetime


class InterventionsRow(BaseModel):
    id: int
    code_intervention: str
    reunion_id: int
    ordre: int
    personne_id: int | None
    dossier_id: int | None
    texte_id: int | None
    article_id: int | None
    intervention_type: TypeIntervention
    est_presidence: bool
    orateur_libelle: str
    qualite: str | None
    contenu: str
    created_at: datetime
    updated_at: datetime
    import_id: int | None
    source_hash: str | None


class InterventionAmendementsRow(BaseModel):
    intervention_id: int
    amendement_id: int
    created_at: datetime
    updated_at: datetime
    import_id: int | None


class InterventionScrutinsRow(BaseModel):
    intervention_id: int
    scrutin_id: int
    created_at: datetime
    updated_at: datetime
    import_id: int | None


class MandatsRow(BaseModel):
    id: int
    code_mandat: str | None
    personne_id: int
    organe_id: int
    organe_type: TypeOrgane
    qualite: QualiteMandat
    rang: int | None
    qualite_precision: str | None
    circonscription_id: int | None
    date_debut: date
    date_fin: date | None
    created_at: datetime
    updated_at: datetime
    import_id: int | None
    source_hash: str | None


class OrganesRow(BaseModel):
    id: int
    code_organe: str
    organe_type: TypeOrgane
    chambre: Chambre | None
    parent_id: int | None
    nom: str
    nom_court: str | None
    nom_precedent: str | None
    nom_court_precedent: str | None
    date_debut: date | None
    date_fin: date | None
    created_at: datetime
    updated_at: datetime
    import_id: int | None
    source_hash: str | None


class OrganeLiensRow(BaseModel):
    organe_id: int
    organe_cible_id: int
    organe_lien_type: TypeLienOrgane
    date_debut: date
    date_fin: date | None
    created_at: datetime
    updated_at: datetime
    import_id: int | None


class PeriodesLegislativesRow(BaseModel):
    id: int
    chambre: Chambre
    period_type: TypePeriode
    numero: int
    libelle: str
    date_debut: date
    date_fin: date | None
    created_at: datetime
    updated_at: datetime
    import_id: int | None


class PersonnesRow(BaseModel):
    id: int
    slug: str
    nom: str
    nom_naissance: str | None
    prenom: str
    civilite: Civilite | None
    genre: Genre | None
    date_naissance: date | None
    lieu_naissance: str | None
    code_insee_naissance: str | None
    date_deces: date | None
    profession: str | None
    photo_url: str | None
    created_at: datetime
    updated_at: datetime
    import_id: int | None
    source_hash: str | None


class PersonneActivitesRow(BaseModel):
    personne_id: int
    rang: int
    employeur: str | None
    employeur_siren: str | None
    poste: str | None
    date_debut: date | None
    date_fin: date | None
    source_name: str | None
    created_at: datetime
    updated_at: datetime
    import_id: int | None


class PersonneCoordonneesRow(BaseModel):
    personne_id: int
    coordonnee_type: TypeCoordonnee
    valeur: str
    source_name: str | None
    date_debut: date | None
    date_fin: date | None
    created_at: datetime
    updated_at: datetime
    import_id: int | None


class PersonneFormationsRow(BaseModel):
    personne_id: int
    rang: int
    etablissement: str | None
    diplome: str | None
    niveau: NiveauFormation | None
    annee_debut: int | None
    annee_fin: int | None
    source_name: str | None
    created_at: datetime
    updated_at: datetime
    import_id: int | None


class PersonneIdentifiantsRow(BaseModel):
    personne_id: int
    source_name: str
    valeur: str
    created_at: datetime
    updated_at: datetime
    import_id: int | None


class ReunionsRow(BaseModel):
    id: int
    code_reunion: str
    organe_id: int
    reunion_type: TypeReunion
    statut: StatutReunion
    debut: datetime
    fin: datetime | None
    lieu: str | None
    created_at: datetime
    updated_at: datetime
    import_id: int | None
    source_hash: str | None


class ScrutinsRow(BaseModel):
    id: int
    code_scrutin: str
    periode_legislative_id: int
    chambre: Chambre
    numero: int
    date_scrutin: date
    reunion_id: int | None
    dossier_id: int | None
    texte_id: int | None
    article_id: int | None
    type_vote: TypeVote
    objet_vote: ObjetVote
    titre: str
    demandeur: str | None
    denouement: DenouementScrutin
    nb_votants: int
    nb_pour: int
    nb_contre: int
    nb_abstention: int
    created_at: datetime
    updated_at: datetime
    import_id: int | None
    source_hash: str | None


class ScrutinAmendementsRow(BaseModel):
    scrutin_id: int
    amendement_id: int
    created_at: datetime
    updated_at: datetime
    import_id: int | None


class ScrutinGroupesRow(BaseModel):
    scrutin_id: int
    groupe_id: int
    position_majoritaire: PositionVote
    nb_pour: int
    nb_contre: int
    nb_abstention: int
    nb_non_votants: int
    created_at: datetime
    updated_at: datetime
    import_id: int | None


class SourcesRow(BaseModel):
    code: str
    libelle: str
    url: str | None
    licence: str
    attribution: str | None
    format_identifiant: str | None
    created_at: datetime
    updated_at: datetime


class TextesRow(BaseModel):
    id: int
    code_texte: str
    dossier_id: int
    periode_legislative_id: int
    chambre: Chambre
    nature: NatureTexte
    numero: int | None
    ordre_dossier: int
    titre: str | None
    texte_source_id: int | None
    date_depot: date | None
    created_at: datetime
    updated_at: datetime
    import_id: int | None
    source_hash: str | None


class VotesRow(BaseModel):
    scrutin_id: int
    personne_id: int
    groupe_id: int | None
    position_vote: PositionVote
    par_delegation: bool
    created_at: datetime
    updated_at: datetime
    import_id: int | None
