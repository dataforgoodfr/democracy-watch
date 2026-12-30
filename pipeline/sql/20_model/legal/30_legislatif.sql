-- =====================================================================
-- BLOC LEGISLATIF
-- Dossiers, textes, articles et emplacements, amendements, avec leurs
-- vocabulaires, macros de libellé et contrôles.
-- Dépend de : LakeMaintenance, Personnes, Organes.
-- =====================================================================

-- Procédure parlementaire d'un dossier. Codes communs aux deux chambres :
-- la correspondance des codes sources (AN : procedureParlementaire.code
-- numérique ; Sénat : dosleg_typloi) est faite à l'import. Projet ou
-- proposition : nature du premier texte du dossier. Libellé : macro
-- libelle_procedure().
CREATE TYPE procedure_parlementaire AS ENUM (
  'loi_ordinaire', 'loi_organique', 'loi_constitutionnelle', 'loi_programmation'
  , 'loi_finances', 'loi_finances_rectificative', 'loi_approbation_comptes'
  , 'loi_financement_secu', 'loi_financement_secu_rectificative'
  , 'ratification_traite', 'loi_referendum_art11'
  , 'resolution', 'resolution_34_1', 'resolution_europeenne', 'resolution_reglement'
  , 'commission_enquete', 'prerogatives_commission_enquete', 'mission_information', 'rapport_information'
  , 'motion_referendaire', 'engagement_responsabilite', 'declaration_gouvernement'
  , 'message_president_republique', 'allocution_president_assemblee', 'responsabilite_penale_president'
  , 'immunite', 'petition');

-- Nature d'un texte dans la navette.
-- ex. projet = PRJLANR5L17B3058, proposition = PIONANR5L17B1364 (ou PNRE...),
--     texte_commission = ...BTC1364, texte_adopte = ...BTA0749
CREATE TYPE nature_texte AS ENUM ('projet', 'proposition', 'texte_commission', 'texte_adopte');

-- Avancement d'un dossier législatif.
CREATE TYPE statut_dossier AS ENUM ('en_cours', 'clos');

-- Dénouement d'un dossier clos (NULL tant qu'il est en cours).
CREATE TYPE denouement_dossier AS ENUM ('promulgue', 'adopte', 'rejete', 'caduc', 'fusionne', 'retire');

-- Avancement d'un amendement. Seul « traite » implique un dénouement.
CREATE TYPE statut_amendement AS ENUM ('en_recevabilite', 'a_discuter', 'en_traitement', 'traite');

-- Dénouement d'un amendement traité : la catégorie, qui sert aux statistiques.
-- Le détail éventuel est dans motif_denouement. Analyse : ../DENOUEMENTS.md.
CREATE TYPE categorie_denouement AS ENUM (
  'adopte', 'rejete', 'retire', 'tombe', 'non_soutenu', 'irrecevable', 'autre');

-- Motif détaillé d'un dénouement, quand la source le précise. Les valeurs
-- sont rangées par catégorie ; la macro categorie_du_motif() donne la
-- catégorie de chaque motif, et un CHECK impose la cohérence des deux.
-- Pas de motif pour un simple 'rejete', 'tombe' ou 'non_soutenu'.
CREATE TYPE motif_denouement AS ENUM (
  -- catégorie adopte
  'adopte_modifie'
  -- catégorie retire
  , 'retire_avant_publication', 'retire_apres_publication', 'retire_avant_seance'
  -- catégorie irrecevable (un motif par libellé AN ; 'irrecevable' du Sénat = pas de motif)
  , 'irrecevable_40_charge', 'irrecevable_40_autre', 'irrecevable_gage', 'irrecevable_credits'
  , 'irrecevable_lolf', 'irrecevable_lolf_autre', 'irrecevable_lolfss', 'irrecevable_lolfss_autre'
  , 'irrecevable_premiere_partie', 'irrecevable_seconde_partie', 'irrecevable_98', 'irrecevable_autre'
  , 'cavalier_45', 'cavalier_social', 'cavalier_budgetaire', 'entonnoir_45', 'cmp_45'
  , 'satisfait_inoperant_42', 'domaine_loi_41', 'reglementaire_37', 'habilitation_38'
  , 'injonction_20', 'ordre_du_jour_48', 'ratification_53', 'loi_organique_127'
  , 'hors_champ', 'hors_delais'
  -- catégorie autre
  , 'doublon', 'efface', 'satisfait', 'non_examine');

-- Place d'un amendement dans sa discussion groupée (commune ou identique).
CREATE TYPE position_discussion AS ENUM ('premier', 'milieu', 'dernier');

-- Catégorie de chaque motif de dénouement (macro utilisable dans un CHECK
-- et dans les requêtes). Un motif absent de la liste donne NULL, et le
-- CHECK le refuse : tout nouveau motif doit être ajouté ici.
CREATE MACRO categorie_du_motif(m) AS CAST(CASE
  WHEN M = 'adopte_modifie' THEN 'adopte'
  WHEN M IN ('retire_avant_publication', 'retire_apres_publication', 'retire_avant_seance') THEN 'retire'
  WHEN M IN ('doublon', 'efface', 'satisfait', 'non_examine') THEN 'autre'
  WHEN M IN ('irrecevable_40_charge', 'irrecevable_40_autre', 'irrecevable_gage', 'irrecevable_credits'
             , 'irrecevable_lolf', 'irrecevable_lolf_autre', 'irrecevable_lolfss', 'irrecevable_lolfss_autre'
             , 'irrecevable_premiere_partie', 'irrecevable_seconde_partie', 'irrecevable_98', 'irrecevable_autre'
             , 'cavalier_45', 'cavalier_social', 'cavalier_budgetaire', 'entonnoir_45', 'cmp_45'
             , 'satisfait_inoperant_42', 'domaine_loi_41', 'reglementaire_37', 'habilitation_38'
             , 'injonction_20', 'ordre_du_jour_48', 'ratification_53', 'loi_organique_127'
             , 'hors_champ', 'hors_delais') THEN 'irrecevable'
END AS categorie_denouement);

-- Libellé de chaque procédure.
CREATE MACRO libelle_procedure(p) AS CASE P
  WHEN 'loi_ordinaire' THEN 'Loi ordinaire'
  WHEN 'loi_organique' THEN 'Loi organique'
  WHEN 'loi_constitutionnelle' THEN 'Loi constitutionnelle'
  WHEN 'loi_programmation' THEN 'Loi de programmation'
  WHEN 'loi_finances' THEN 'Loi de finances de l''année'
  WHEN 'loi_finances_rectificative' THEN 'Loi de finances rectificative'
  WHEN 'loi_approbation_comptes' THEN 'Loi d''approbation des comptes (ex-loi de règlement)'
  WHEN 'loi_financement_secu' THEN 'Loi de financement de la sécurité sociale'
  WHEN 'loi_financement_secu_rectificative' THEN 'Loi de financement rectificative de la sécurité sociale'
  WHEN 'ratification_traite' THEN 'Ratification d''un traité ou d''une convention'
  WHEN 'loi_referendum_art11' THEN 'Proposition de loi référendaire (article 11)'
  WHEN 'resolution' THEN 'Résolution'
  WHEN 'resolution_34_1' THEN 'Résolution (article 34-1)'
  WHEN 'resolution_europeenne' THEN 'Résolution européenne'
  WHEN 'resolution_reglement' THEN 'Modification du règlement'
  WHEN 'commission_enquete' THEN 'Commission d''enquête'
  WHEN 'prerogatives_commission_enquete' THEN 'Attribution des prérogatives d''une commission d''enquête'
  WHEN 'mission_information' THEN 'Mission d''information'
  WHEN 'rapport_information' THEN 'Rapport d''information sans mission'
  WHEN 'motion_referendaire' THEN 'Motion référendaire'
  WHEN 'engagement_responsabilite' THEN 'Engagement de la responsabilité du Gouvernement'
  WHEN 'declaration_gouvernement' THEN 'Déclaration du Gouvernement'
  WHEN 'message_president_republique' THEN 'Message du président de la République'
  WHEN 'allocution_president_assemblee' THEN 'Allocution du président de l''Assemblée nationale'
  WHEN 'responsabilite_penale_president' THEN 'Responsabilité pénale du président de la République'
  WHEN 'immunite' THEN 'Immunité parlementaire'
  WHEN 'petition' THEN 'Pétition'
END;

-- =====================================================================
-- TRAVAIL LÉGISLATIF : DOSSIERS, TEXTES, ARTICLES
-- =====================================================================

CREATE SEQUENCE DOSSIERS_ID_SEQ START 1;

-- Rôle : un dossier législatif, qui regroupe tous les textes d'une navette.
CREATE TABLE DOSSIERS (
  ID                         INTEGER PRIMARY KEY DEFAULT nextval('dossiers_id_seq')
  , CODE_DOSSIER                        VARCHAR NOT NULL UNIQUE CHECK (regexp_full_match(CODE_DOSSIER, 'DLR5L[0-9]+N[0-9]+|SENAT-\S+'))  -- ex. 'DLR5L17N52725', 'SENAT-ppl24-123'
  , PROCEDURE_DOSSIER                  procedure_parlementaire  -- valeurs : voir le type procedure_parlementaire, ex. 'loi_ordinaire' ; NULL = code source inconnu
  , TITRE                      VARCHAR NOT NULL CHECK (non_vide(TITRE))  -- ex. 'Projet de loi de finances pour 2026'
  , TITRE_COURT                VARCHAR CHECK (non_vide(TITRE_COURT))     -- ex. 'PLF 2026'
  , STATUT                     statut_dossier NOT NULL  -- valeurs : en_cours | clos
  , DENOUEMENT                 denouement_dossier    -- valeurs : promulgue | adopte | rejete | caduc | fusionne | retire ; NULL tant que statut = 'en_cours'
  , DATE_DEPOT                 DATE
  , DATE_DENOUEMENT            DATE
  , LOI_NUMERO                 VARCHAR CHECK (regexp_full_match(LOI_NUMERO, '[0-9]{2,4}-[0-9]+'))  -- ex. '2008-1076'
  , LOI_TITRE                  VARCHAR CHECK (non_vide(LOI_TITRE))
  , LOI_DATE_JO                DATE
  , URL_LEGIFRANCE             VARCHAR CHECK (est_url(URL_LEGIFRANCE))
  -- Avancement publié par canutes (Tricoteuses) ; NULL avec clair.
  , ETAPE_CODE                 VARCHAR CHECK (non_vide(ETAPE_CODE))     -- code de l'acte en cours
  , ETAPE_LIBELLE              VARCHAR CHECK (non_vide(ETAPE_LIBELLE))  -- libellé de l'étape en cours
  , DERNIERE_DECISION          VARCHAR CHECK (non_vide(DERNIERE_DECISION))
  , DATE_DERNIER_ACTE          DATE
  , DATE_PROCHAIN_ACTE         DATE
  , COMMISSION_FOND_ID         INTEGER REFERENCES ORGANES (ID)  -- commission saisie au fond
  , CREATED_AT                 TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , UPDATED_AT                 TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , IMPORT_ID                  INTEGER REFERENCES IMPORTS (ID)
  , SOURCE_HASH                VARCHAR CHECK (est_md5(SOURCE_HASH))
  -- Impact : un dossier clos a toujours un dénouement ; un dossier en cours n'en a pas.
  , CHECK ((STATUT = 'clos') = (DENOUEMENT IS NOT NULL))
  -- Impact : seule une loi promulguée a un numéro, un titre de loi, une date au JO, un lien Légifrance.
  , CHECK (DENOUEMENT = 'promulgue'
         OR (LOI_NUMERO IS NULL AND LOI_TITRE IS NULL AND LOI_DATE_JO IS NULL AND URL_LEGIFRANCE IS NULL))
  , CHECK (DATE_DENOUEMENT >= DATE_DEPOT)
  , CHECK (LOI_DATE_JO >= DATE_DEPOT)
  , CHECK (UPDATED_AT >= CREATED_AT)
);
COMMENT ON TABLE DOSSIERS IS 'Dossier législatif : regroupe les textes d''une navette.';

CREATE SEQUENCE TEXTES_ID_SEQ START 1;

-- Rôle : un document de la navette (projet, proposition, texte de commission,
-- texte adopté). Existe sans articles : 1 064 des textes visés par des
-- amendements n'ont pas d'articles dans les données actuelles.
CREATE TABLE TEXTES (
  ID                     INTEGER PRIMARY KEY DEFAULT nextval('textes_id_seq')
  , CODE_TEXTE                    VARCHAR NOT NULL UNIQUE   -- ex. 'PRJLANR5L17B3058', 'SENAT-TXT-107168'
  , DOSSIER_ID             INTEGER NOT NULL REFERENCES DOSSIERS (ID)
  , PERIODE_LEGISLATIVE_ID SMALLINT NOT NULL
  , CHAMBRE                chambre NOT NULL          -- valeurs : assemblee | senat
  , NATURE                 nature_texte NOT NULL     -- valeurs : projet | proposition | texte_commission | texte_adopte
  , NUMERO                 SMALLINT CHECK (NUMERO > 0)  -- numéro officiel sans « n° », ex. 3058 ; NULL tant qu'inconnu (Sénat)
  , ORDRE_DOSSIER          SMALLINT NOT NULL CHECK (ORDRE_DOSSIER >= 1)  -- rang dans le dossier : 1 = premier texte, puis chaque étape
  , TITRE                  VARCHAR CHECK (non_vide(TITRE))
  , TEXTE_SOURCE_ID        INTEGER                   -- ex. BTC3058 vers B3058
  , DATE_DEPOT             DATE
  , CREATED_AT             TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , UPDATED_AT             TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , IMPORT_ID              INTEGER REFERENCES IMPORTS (ID)
  , SOURCE_HASH            VARCHAR CHECK (est_md5(SOURCE_HASH))
  -- Impact : uid au format de sa chambre ; pour l'AN, nature et numéro sont
  -- ceux que porte l'uid (B = dépôt, BTC = commission, BTA = adopté).
  -- Chambre sans règle (PE) : refusée.
  , CHECK (CASE CHAMBRE
           WHEN 'senat' THEN regexp_full_match(CODE_TEXTE, 'SENAT-TXT-[0-9]+')
           WHEN 'assemblee' THEN regexp_full_match(CODE_TEXTE, '[A-Z]{4}ANR5L[0-9]+B(TC|TA)?[0-9]+')
                AND NUMERO = CAST(regexp_extract(CODE_TEXTE, '[0-9]+$') AS INTEGER)
                AND NATURE = CASE WHEN contains(CODE_TEXTE, 'BTC') THEN 'texte_commission'
                                  WHEN contains(CODE_TEXTE, 'BTA') THEN 'texte_adopte'
                                  WHEN starts_with(CODE_TEXTE, 'PRJL') THEN 'projet'
                                  ELSE 'proposition' END
           ELSE FALSE
         END)
  , CHECK (TEXTE_SOURCE_ID != ID)
  -- Impact : un texte de commission ou adopté dérive d'un texte, pas un dépôt.
  , CHECK (TEXTE_SOURCE_ID IS NULL OR NATURE IN ('texte_commission', 'texte_adopte'))
  , CHECK (UPDATED_AT >= CREATED_AT)
  -- Impact : la période appartient à la chambre du texte.
  , FOREIGN KEY (PERIODE_LEGISLATIVE_ID, CHAMBRE) REFERENCES PERIODES_LEGISLATIVES (ID, CHAMBRE)
  -- Impact : le texte source appartient au même dossier.
  , FOREIGN KEY (TEXTE_SOURCE_ID, DOSSIER_ID) REFERENCES TEXTES (ID, DOSSIER_ID)
  -- Impact : un numéro par période et par nature (B3058 et BTC3058 partagent 3058).
  , UNIQUE (PERIODE_LEGISLATIVE_ID, NATURE, NUMERO)
  , UNIQUE (DOSSIER_ID, ORDRE_DOSSIER)
  -- Cible des clés de contexte (texte_id, dossier_id) des amendements, scrutins et du texte source.
  , UNIQUE (ID, DOSSIER_ID)
);
COMMENT ON TABLE TEXTES IS 'Document de la navette : projet, proposition, texte de commission, texte adopté.';

CREATE SEQUENCE ARTICLES_ID_SEQ START 1;

-- Rôle : emplacements d'un texte, ceux qu'un amendement peut viser :
-- l'intitulé, les articles réels (avec leur contenu), et les emplacements
-- entre deux articles (« APRÈS ART. 2 » et « AVANT ART. 3 » désignent la
-- même ligne). Les emplacements (est_emplacement) sont créés à l'import, à
-- la demande, quand un amendement les vise.
-- Règle de ordre_place, appliquée par l'import :
--   0 = titre ; 5 = avant le premier article ; 10k = article de rang k ;
--   10k + 5 = emplacement après l'article k (ordre_ref = k). Plafond :
--   3 276 articles (SMALLINT) ; le texte le plus long de clair en compte 328.
CREATE TABLE ARTICLES (
  ID                  INTEGER PRIMARY KEY DEFAULT nextval('articles_id_seq')
  , TEXTE_ID            INTEGER NOT NULL REFERENCES TEXTES (ID)
  , ORDRE               SMALLINT CHECK (ORDRE >= 1)  -- rang parmi les articles réels (1, 2...) ; NULL pour un emplacement
  , ORDRE_REF           SMALLINT CHECK (ORDRE_REF >= 1)  -- emplacement après l'article de rang k : k ; NULL sinon
  , ORDRE_PLACE         SMALLINT NOT NULL CHECK (ORDRE_PLACE >= 0)  -- rang dans le document, voir la règle ci-dessus
  , EST_EMPLACEMENT     BOOLEAN NOT NULL             -- emplacement (titre ou intervalle, pas un article réel) ; = numero IS NULL
  , EST_SUPPRIME        BOOLEAN NOT NULL DEFAULT FALSE  -- article réel marqué « (Supprimé) » : garde son numéro, sans contenu propre
  -- Forme normalisée (majuscules, sans espace en bord), celle des libellés
  -- visés par les amendements ; groupes et annexes existent ('ARTICLES 3 ET 4', 'RAPPORT ANNEXÉ').
  , NUMERO              VARCHAR CHECK (non_vide(NUMERO) AND NUMERO = upper(trim(NUMERO)))  -- ex. 'PREMIER', '3 BIS', '20 A', 'LIMINAIRE' ; NULL = emplacement
  , LIBELLE             VARCHAR NOT NULL CHECK (non_vide(LIBELLE))  -- ex. 'Article 3 bis (nouveau)', 'Après l''article 2', 'Titre'
  , CONTENU             VARCHAR CHECK (non_vide(CONTENU))  -- articles réels : ex. 'I. – L''article 224 du code général des impôts...'
  , ALINEAS             VARCHAR[]                    -- alinéas dans l'ordre, publiés par canutes ; NULL avec clair
  , CREATED_AT          TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , UPDATED_AT          TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , IMPORT_ID           INTEGER REFERENCES IMPORTS (ID)
  , CHECK (EST_EMPLACEMENT = (NUMERO IS NULL))
  -- Impact : un article réel a un rang et pas de référence ; un emplacement n'a
  -- ni rang, ni mention « supprimé », ni contenu, ni alinéas.
  , CHECK (CASE WHEN NUMERO IS NOT NULL THEN ORDRE IS NOT NULL AND ORDRE_REF IS NULL
              ELSE ORDRE IS NULL AND NOT EST_SUPPRIME AND CONTENU IS NULL AND ALINEAS IS NULL END)
  -- Impact : la règle de ordre_place est vérifiée : 10k pour un article réel,
  -- 10k + 5 après l'article k, 0 (titre) ou 5 (avant le premier article) sinon.
  , CHECK (CASE WHEN NUMERO IS NOT NULL    THEN ORDRE_PLACE = 10 * ORDRE
              WHEN ORDRE_REF IS NOT NULL THEN ORDRE_PLACE = 10 * ORDRE_REF + 5
              ELSE ORDRE_PLACE IN (0, 5) END)
  , CHECK (UPDATED_AT >= CREATED_AT)
  -- Impact : l'emplacement suit un article réel du même texte (un
  -- emplacement a ordre NULL : il ne peut pas être visé ; ordre_ref NULL :
  -- pas de contrôle).
  , FOREIGN KEY (TEXTE_ID, ORDRE_REF) REFERENCES ARTICLES (TEXTE_ID, ORDRE)
  , UNIQUE (TEXTE_ID, NUMERO)
  , UNIQUE (TEXTE_ID, ORDRE)
  -- Impact : un seul titre, un seul « avant le premier article », un seul
  -- emplacement après chaque article.
  , UNIQUE (TEXTE_ID, ORDRE_PLACE)
  , UNIQUE (ID, TEXTE_ID)                             -- cible de (article_id, texte_id) des amendements, scrutins, interventions
);
COMMENT ON TABLE ARTICLES IS 'Emplacements d''un texte : titre, articles réels avec contenu, intervalles entre articles.';

-- =====================================================================
-- AMENDEMENTS
-- =====================================================================

-- La correspondance des libellés sources de clair (« Rejeté », « rejete »,
-- « R », « Cavalier (45) »...) vers statut, catégorie et motif sert seulement
-- au chargement (couche d'import), hors modèle. Contenu : ../DENOUEMENTS.md.

CREATE SEQUENCE AMENDEMENTS_ID_SEQ START 1;

-- Rôle : un amendement : métadonnées, texte (dispositif, exposé) et groupes
-- de discussion. Les cosignataires et la réunion de discussion sont dans
-- leurs propres tables.
-- Groupes de discussion, tels que l'AN les forme :
--   - discussion identique : amendements au dispositif identique ;
--   - discussion commune : amendements qui portent sur le même sujet.
CREATE TABLE AMENDEMENTS (
  ID                      INTEGER PRIMARY KEY DEFAULT nextval('amendements_id_seq')
  , CODE_AMENDEMENT                     VARCHAR NOT NULL UNIQUE   -- ex. 'AMANR5L17PO419610B3058P0D1N000083', 'SENAT-AMD-1316454'
  , TEXTE_ID                INTEGER NOT NULL
  , DOSSIER_ID              INTEGER NOT NULL          -- contexte : copie de textes.dossier_id
  , ARTICLE_ID              INTEGER                   -- emplacement visé (article réel, intervalle ou titre)
  , PARENT_ID               INTEGER                   -- sous-amendement : l'amendement visé
  , ORGANE_EXAMEN_ID        INTEGER REFERENCES ORGANES (ID)  -- organe saisi (commission ou séance), PO de l'uid AN ; NULL au Sénat
  , DELIBERATION            SMALLINT CHECK (DELIBERATION >= 1)  -- 1 = délibération normale, 2 = seconde délibération (D de l'uid AN)
  , AUTEUR_ID               INTEGER REFERENCES PERSONNES (ID)  -- auteur parlementaire
  , AUTEUR_ORGANE_ID        INTEGER REFERENCES ORGANES (ID)    -- auteur institutionnel : Gouvernement, commission
  , GROUPE_ID               INTEGER REFERENCES GROUPES_POLITIQUES (ORGANE_ID)  -- groupe de l'auteur au dépôt (instantané)
  , NUMERO                  VARCHAR NOT NULL CHECK (non_vide(NUMERO))  -- numéro affiché, ex. 'CE83', 'I-164', '374', '21 (Rect)'
  , NUMERO_ORDRE            INTEGER CHECK (NUMERO_ORDRE > 0)  -- ex. 83
  , ARTICLE_VISE            VARCHAR CHECK (non_vide(ARTICLE_VISE))  -- libellé brut, ex. 'APRÈS ART. 2' ; conservé si article_id non résolu
  , ALINEA_NUMERO           SMALLINT CHECK (ALINEA_NUMERO >= 0)  -- alinéa visé dans l'article, ex. 4 (source AN)
  , STATUT                  statut_amendement NOT NULL  -- valeurs : en_recevabilite | a_discuter | en_traitement | traite
  , DENOUEMENT              categorie_denouement      -- valeurs : adopte | rejete | retire | tombe | non_soutenu | irrecevable | autre ; NULL tant que statut <> 'traite'
  , MOTIF_DENOUEMENT        motif_denouement          -- valeurs : voir le type motif_denouement, ex. 'cavalier_45' ; NULL = pas de détail
  , DATE_DEPOT              DATE
  , DATE_DENOUEMENT         TIMESTAMPTZ
  , EST_RACINE              BOOLEAN NOT NULL          -- = parent_id IS NULL (cible de la clé parent)
  , PARENT_DOIT_ETRE_RACINE BOOLEAN                   -- true si parent_id est renseigné, NULL sinon
  , DISPOSITIF              VARCHAR                   -- ex. 'Supprimer cet article.'
  , EXPOSE_SOMMAIRE         VARCHAR                   -- ex. 'Cet amendement vise à...'
  , DISCUSSION_COMMUNE_ID   INTEGER CHECK (DISCUSSION_COMMUNE_ID > 0)    -- groupe de discussion commune dans la source, ex. 37569
  , DISCUSSION_IDENTIQUE_ID INTEGER CHECK (DISCUSSION_IDENTIQUE_ID > 0)  -- groupe d'amendements identiques, ex. 59933
  , POSITION_COMMUNE        position_discussion       -- valeurs : premier | milieu | dernier
  , POSITION_IDENTIQUE      position_discussion       -- valeurs : premier | milieu | dernier
  , CREATED_AT              TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , UPDATED_AT              TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
  , IMPORT_ID               INTEGER REFERENCES IMPORTS (ID)
  , SOURCE_HASH             VARCHAR CHECK (est_md5(SOURCE_HASH))
  -- Impact : uid au format de sa source ; pour l'AN, la délibération est celle de l'uid.
  , CHECK (CASE WHEN starts_with(CODE_AMENDEMENT, 'SENAT-') THEN regexp_full_match(CODE_AMENDEMENT, 'SENAT-AMD-\S+') AND DELIBERATION IS NULL
              ELSE regexp_full_match(CODE_AMENDEMENT, 'AMANR5L[0-9]+PO[0-9]+B(TC|TA)?[0-9]+P[0-9]+D[0-9]+N[0-9]+')
                   AND DELIBERATION = CAST(regexp_extract(CODE_AMENDEMENT, 'D([0-9]+)N', 1) AS INTEGER) END)
  -- Impact : les colonnes de cible de clé suivent leur définition (ex-colonnes générées).
  , CHECK (EST_RACINE = (PARENT_ID IS NULL))
  , CHECK (PARENT_DOIT_ETRE_RACINE IS NOT DISTINCT FROM CASE WHEN PARENT_ID IS NOT NULL THEN TRUE END)
  , CHECK (PARENT_ID != ID)
  -- Impact : un seul auteur, parlementaire ou institutionnel.
  , CHECK (AUTEUR_ID IS NULL OR AUTEUR_ORGANE_ID IS NULL)
  -- Impact : un amendement traité a toujours un dénouement, et inversement.
  , CHECK ((STATUT = 'traite') = (DENOUEMENT IS NOT NULL))
  -- Impact : le motif appartient à la catégorie du dénouement (ex. 'cavalier_45' => 'irrecevable').
  , CHECK (MOTIF_DENOUEMENT IS NULL OR DENOUEMENT IS NOT DISTINCT FROM categorie_du_motif(MOTIF_DENOUEMENT))
  -- Impact : un groupe de discussion a toujours une position, et inversement.
  , CHECK ((DISCUSSION_COMMUNE_ID IS NULL) = (POSITION_COMMUNE IS NULL))
  , CHECK ((DISCUSSION_IDENTIQUE_ID IS NULL) = (POSITION_IDENTIQUE IS NULL))
  , CHECK (UPDATED_AT >= CREATED_AT)
  -- Impact : dossier_id suit le texte.
  , FOREIGN KEY (TEXTE_ID, DOSSIER_ID) REFERENCES TEXTES (ID, DOSSIER_ID)
  -- Impact : l'emplacement visé appartient au même texte.
  , FOREIGN KEY (ARTICLE_ID, TEXTE_ID) REFERENCES ARTICLES (ID, TEXTE_ID)
  -- Impact : le parent est un amendement racine du même texte (pas de sous-sous-amendement).
  , FOREIGN KEY (PARENT_ID, TEXTE_ID, PARENT_DOIT_ETRE_RACINE) REFERENCES AMENDEMENTS (ID, TEXTE_ID, EST_RACINE)
  , UNIQUE (ID, TEXTE_ID, EST_RACINE)                -- cible de la clé parent
  , UNIQUE (ID, DOSSIER_ID)                          -- cible des clés de contexte des tables filles
  -- Impact : un numéro par texte, organe d'examen et délibération (AN).
  -- Au Sénat, organe et délibération sont NULL : pas de contrôle (NULL non comparés).
  , UNIQUE (TEXTE_ID, ORGANE_EXAMEN_ID, DELIBERATION, NUMERO)
  -- Organe de l'uid AN = organe_examen_id : macro amendements_organe_incoherent().
);
COMMENT ON TABLE AMENDEMENTS IS 'Amendement : métadonnées, dispositif, exposé sommaire, groupes de discussion.';
-- uid_canonique de clair = replace(uid, 'BTC', 'B') pour 100 % des lignes :
-- index sur l'expression plutôt qu'une colonne stockée.
-- Requête : WHERE replace(uid, 'BTC', 'B') = 'AMANR5L15PO717460B0857P0D1N000374'.
CREATE UNIQUE INDEX AMENDEMENTS_UID_CANONIQUE ON AMENDEMENTS ((replace(CODE_AMENDEMENT, 'BTC', 'B')));

-- Texte AN : la législature de l'uid (L17) est celle de la période.
CREATE MACRO textes_hors_periode() AS TABLE
  SELECT
TEXTE.ID
, TEXTE.CODE_TEXTE
, PERIODE.NUMERO AS PERIODE_NUMERO
  FROM TEXTES AS TEXTE INNER JOIN PERIODES_LEGISLATIVES AS PERIODE
ON TEXTE.PERIODE_LEGISLATIVE_ID = PERIODE.ID
  WHERE TEXTE.CHAMBRE = 'assemblee'
    AND CAST(regexp_extract(TEXTE.CODE_TEXTE, 'L([0-9]+)B', 1) AS INTEGER) != PERIODE.NUMERO;

-- Amendement AN : l'organe de l'uid (PO...) est l'organe d'examen.
CREATE MACRO amendements_organe_incoherent() AS TABLE
  SELECT
AMENDEMENT.ID
, AMENDEMENT.CODE_AMENDEMENT
, ORGANE.CODE_ORGANE AS CODE_ORGANE_EXAMEN
  FROM AMENDEMENTS AS AMENDEMENT LEFT JOIN ORGANES AS ORGANE
ON AMENDEMENT.ORGANE_EXAMEN_ID = ORGANE.ID
  WHERE starts_with(AMENDEMENT.CODE_AMENDEMENT, 'AMANR')
    AND ORGANE.CODE_ORGANE IS DISTINCT FROM regexp_extract(AMENDEMENT.CODE_AMENDEMENT, 'PO[0-9]+');
