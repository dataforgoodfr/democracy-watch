-- Schéma minimal « lake.clair_pg » : les tables et colonnes que l'adaptateur CLAIR lit,
-- plus quelques lignes (données inventées). Le lac doit être attaché sous le nom `lake`.
CREATE SCHEMA IF NOT EXISTS lake.clair_pg;

CREATE TABLE lake.clair_pg.amendements (
    id VARCHAR, uid VARCHAR, chambre VARCHAR, legislature INTEGER, texte_ref VARCHAR,
    dossier_id VARCHAR, numero VARCHAR, numero_ordre INTEGER, article_vise VARCHAR,
    alinea_numero SMALLINT, sort VARCHAR, date_depot TIMESTAMP, date_sort TIMESTAMP,
    parlementaire_id VARCHAR, auteur_ref VARCHAR, groupe_ref VARCHAR,
    amendement_parent_id VARCHAR, dispositif VARCHAR, expose_sommaire VARCHAR,
    id_discussion_commune VARCHAR, id_discussion_identique VARCHAR,
    position_discussion_commune VARCHAR, position_discussion_identique VARCHAR,
    seance_discussion_ref VARCHAR, tri_amendement VARCHAR, created_at TIMESTAMP,
    updated_at TIMESTAMP);
CREATE TABLE lake.clair_pg."_AmendementCosignataires" ("A" VARCHAR, "B" VARCHAR);
CREATE TABLE lake.clair_pg."_AmendementToScrutin" ("A" VARCHAR, "B" VARCHAR);
CREATE TABLE lake.clair_pg.commissions (
    id VARCHAR, organe_ref VARCHAR, chambre VARCHAR, type VARCHAR, nom VARCHAR,
    nom_court VARCHAR, date_debut TIMESTAMP, date_fin TIMESTAMP, created_at TIMESTAMP,
    updated_at TIMESTAMP);
CREATE TABLE lake.clair_pg.dossiers_legislatifs (
    id VARCHAR, uid VARCHAR, titre VARCHAR, titre_court VARCHAR, procedure_code VARCHAR,
    procedure_libelle VARCHAR, etat VARCHAR, date_depot TIMESTAMP, date_adoption TIMESTAMP,
    loi_numero VARCHAR, loi_titre VARCHAR, loi_date_jo TIMESTAMP, url_legifrance VARCHAR,
    created_at TIMESTAMP, updated_at TIMESTAMP);
CREATE TABLE lake.clair_pg.groupes_politiques (
    id VARCHAR, source_id VARCHAR, chambre VARCHAR, nom VARCHAR, nom_complet VARCHAR,
    couleur VARCHAR, logo_url VARCHAR, position VARCHAR, created_at TIMESTAMP,
    updated_at TIMESTAMP);
CREATE TABLE lake.clair_pg.interventions (
    id VARCHAR, seance_id VARCHAR, seance_uid VARCHAR, reunion_id VARCHAR, chambre VARCHAR,
    date TIMESTAMP, type VARCHAR, contenu VARCHAR, parlementaire_id VARCHAR, ordre INTEGER,
    ordre_absolu INTEGER, orateur_nom VARCHAR, orateur_prenom VARCHAR, orateur_qualite VARCHAR,
    source_uid VARCHAR, amendements_vises VARCHAR[], est_presidence BOOLEAN,
    dossier_id VARCHAR, created_at TIMESTAMP, updated_at TIMESTAMP);
CREATE TABLE lake.clair_pg.intervention_scrutin (
    intervention_id VARCHAR, scrutin_id VARCHAR, created_at TIMESTAMP, updated_at TIMESTAMP);
CREATE TABLE lake.clair_pg.mandats (
    id VARCHAR, source_uid VARCHAR, parlementaire_id VARCHAR, organe_ref VARCHAR,
    type_organe VARCHAR, institution VARCHAR, qualite VARCHAR, date_debut TIMESTAMP,
    date_fin TIMESTAMP, created_at TIMESTAMP, updated_at TIMESTAMP);
CREATE TABLE lake.clair_pg.mandats_parlementaires (
    id VARCHAR, personne_id VARCHAR, chambre VARCHAR, legislature INTEGER,
    date_debut TIMESTAMP, date_fin TIMESTAMP, groupe_id VARCHAR, circonscription_id VARCHAR,
    created_at TIMESTAMP, updated_at TIMESTAMP);
CREATE TABLE lake.clair_pg.parlementaires (
    id VARCHAR, slug VARCHAR, chambre VARCHAR, nom VARCHAR, prenom VARCHAR, sexe VARCHAR,
    date_naissance TIMESTAMP, lieu_naissance VARCHAR, profession VARCHAR, photo_url VARCHAR,
    twitter VARCHAR, facebook VARCHAR, email VARCHAR, site_web VARCHAR, source_id VARCHAR,
    source_data VARCHAR, created_at TIMESTAMP, updated_at TIMESTAMP);
CREATE TABLE lake.clair_pg.parlementaires_identifiants (
    personne_id VARCHAR, chambre VARCHAR, source_id VARCHAR);
CREATE TABLE lake.clair_pg.declarations_hatvp (parlementaire_id VARCHAR, url_dossier VARCHAR);
CREATE TABLE lake.clair_pg.reunions (
    id VARCHAR, uid VARCHAR, type VARCHAR, etat VARCHAR, date_debut TIMESTAMP,
    date_fin TIMESTAMP, lieu VARCHAR, organe_ref VARCHAR, created_at TIMESTAMP,
    updated_at TIMESTAMP);
CREATE TABLE lake.clair_pg.scrutins (
    id VARCHAR, numero INTEGER, date TIMESTAMP, titre VARCHAR, type_vote VARCHAR,
    nature_vote VARCHAR, sort VARCHAR, nombre_votants INTEGER, nombre_pour INTEGER,
    nombre_contre INTEGER, nombre_abstention INTEGER, chambre VARCHAR, session VARCHAR,
    seance_ref VARCHAR, dossier_id VARCHAR, amendement_id VARCHAR, demandeur_texte VARCHAR,
    source_data VARCHAR, created_at TIMESTAMP, updated_at TIMESTAMP);
CREATE TABLE lake.clair_pg.textes_articles (
    id VARCHAR, texte_ref VARCHAR, chambre VARCHAR, dossier_id VARCHAR, numero VARCHAR,
    ordre INTEGER, libelle VARCHAR, contenu VARCHAR, created_at TIMESTAMP, updated_at TIMESTAMP);
CREATE TABLE lake.clair_pg.votes (
    scrutin_id VARCHAR, parlementaire_id VARCHAR, position VARCHAR, par_delegation BOOLEAN,
    created_at TIMESTAMP, updated_at TIMESTAMP);
CREATE TABLE lake.clair_pg.circonscriptions (
    id VARCHAR, type VARCHAR, departement VARCHAR, numero INTEGER, nom VARCHAR,
    created_at TIMESTAMP, updated_at TIMESTAMP);

INSERT INTO lake.clair_pg.parlementaires (id, slug, chambre, nom, prenom, sexe, source_id,
                                          created_at, updated_at)
VALUES ('p1', 'jeanne-exemple', 'senat', 'Exemple', 'Jeanne', 'F', '00001A',
        TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01');

-- Au moins deux lignes par table du modèle à identifiant (stabilité des id entre chargements).
-- Les dossiers cités ('id-DLR5L17N1', 'id-DLR5L17N2') sont écrits par les tests.
INSERT INTO lake.clair_pg.commissions (organe_ref, chambre, type, nom, date_debut, created_at, updated_at)
VALUES ('PO1', 'assemblee', 'hemicycle', 'Assemblée nationale de la 17ème législature',
        TIMESTAMP '2024-07-18', TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01'),
       ('SENAT-SEN', 'senat', 'hemicycle', 'Sénat', NULL, TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01'),
       ('PO11', 'assemblee', 'permanente', 'Commission des finances', NULL,
        TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01'),
       ('PO12', 'assemblee', 'permanente', 'Commission des lois', NULL,
        TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01');

INSERT INTO lake.clair_pg.groupes_politiques (id, source_id, chambre, nom, created_at, updated_at)
VALUES ('g1', 'PO21', 'assemblee', 'Groupe un', TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01'),
       ('g2', 'PO22', 'assemblee', 'Groupe deux', TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01');

INSERT INTO lake.clair_pg.circonscriptions
VALUES ('c1', 'legislative', '75', 1, 'Paris 1', TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01'),
       ('c2', 'senatoriale', '21', 0, 'Côte-d''Or', TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01');

INSERT INTO lake.clair_pg.parlementaires (id, slug, chambre, nom, prenom, sexe, source_id,
                                          created_at, updated_at)
VALUES ('p2', 'paul-exemple', 'assemblee', 'Exemple', 'Paul', 'M', 'PA2',
        TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01'),
       ('p3', 'rose-exemple', 'assemblee', 'Exemple', 'Rose', 'F', 'PA3',
        TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01');

INSERT INTO lake.clair_pg.mandats (source_uid, parlementaire_id, organe_ref, type_organe, qualite,
                                   date_debut, created_at, updated_at)
VALUES ('PM2', 'p2', 'PO11', 'COMPER', 'Membre', TIMESTAMP '2024-07-20',
        TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01'),
       ('PM3', 'p3', 'PO12', 'COMPER', 'Président', TIMESTAMP '2024-07-20',
        TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01');

INSERT INTO lake.clair_pg.mandats_parlementaires
VALUES ('mp2', 'p2', 'assemblee', 17, TIMESTAMP '2024-07-18', NULL, 'g1', 'c1',
        TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01'),
       ('mp3', 'p3', 'assemblee', 17, TIMESTAMP '2024-07-18', NULL, 'g2', NULL,
        TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01');

INSERT INTO lake.clair_pg.textes_articles (id, texte_ref, chambre, dossier_id, numero, ordre, libelle,
                                           contenu, created_at, updated_at)
VALUES ('a1', 'PRJLANR5L17B0001', 'assemblee', 'id-DLR5L17N1', '1', 1, 'Article 1', 'Un.',
        TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01'),
       ('a2', 'PIONANR5L17B0002', 'assemblee', 'id-DLR5L17N2', '1', 1, 'Article 1', 'Un.',
        TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01'),
       ('a3', 'PIONANR5L17B0002', 'assemblee', 'id-DLR5L17N2', '2', 2, 'Article 2', 'Deux.',
        TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01');

INSERT INTO lake.clair_pg.amendements (id, uid, chambre, texte_ref, dossier_id, numero, article_vise,
    sort, date_depot, parlementaire_id, groupe_ref, amendement_parent_id, created_at, updated_at)
VALUES ('m1', 'AMANR5L17PO11B0001P0D1N000001', 'assemblee', 'PRJLANR5L17B0001', 'id-DLR5L17N1', '1',
        'APRÈS ART. 1', 'Adopté', TIMESTAMP '2024-10-01', 'p2', 'PO21', NULL,
        TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01'),
       ('m2', 'AMANR5L17PO11B0002P0D1N000002', 'assemblee', 'PIONANR5L17B0002', 'id-DLR5L17N2', '2',
        'ART. 1', 'Rejeté', TIMESTAMP '2024-10-01', 'p2', 'PO21', NULL,
        TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01'),
       ('m3', 'AMANR5L17PO11B0002P0D1N000003', 'assemblee', 'PIONANR5L17B0002', 'id-DLR5L17N2', '3',
        'APRÈS ART. 2', 'Rejeté', TIMESTAMP '2024-10-02', 'p3', 'PO22', 'm2',
        TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01'),
       ('m4', 'SENAT-AMD-1', 'senat', 'SENAT-TXT-1', 'id-DLR5L17N2', '4', NULL, 'adopte',
        TIMESTAMP '2024-11-01', 'p1', NULL, NULL, TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01');

INSERT INTO lake.clair_pg.reunions
VALUES ('r1', 'RUANR5L17S2025IDS1', 'commission', 'confirme', TIMESTAMP '2024-10-03', NULL, NULL,
        'PO11', TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01'),
       ('r2', 'RUANR5L17S2025IDS2', 'commission', 'confirme', TIMESTAMP '2024-10-04', NULL, NULL,
        'PO12', TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01');

INSERT INTO lake.clair_pg.scrutins (id, numero, date, titre, type_vote, nature_vote, sort,
    nombre_votants, nombre_pour, nombre_contre, nombre_abstention, chambre, session, seance_ref,
    dossier_id, source_data, created_at, updated_at)
VALUES ('s1', 1, TIMESTAMP '2024-10-05', 'Scrutin un', 'ordinaire', 'ensemble', 'adopte', 1, 1, 0, 0,
        'assemblee', '17', 'RUANR5L17S2025IDS1', 'id-DLR5L17N1', '{"uid":"VTANR5L17V1"}',
        TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01'),
       ('s2', 2, TIMESTAMP '2024-10-06', 'Scrutin deux', 'ordinaire', 'ensemble', 'adopte', 1, 1, 0, 0,
        'assemblee', '17', 'RUANR5L17S2025IDS2', 'id-DLR5L17N2', '{"uid":"VTANR5L17V2"}',
        TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01'),
       ('s3', 3, TIMESTAMP '2024-11-06', 'Scrutin trois', 'ordinaire', 'ensemble', 'adopte', 1, 1, 0, 0,
        'senat', '2024', NULL, 'id-DLR5L17N2', NULL,
        TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01');

INSERT INTO lake.clair_pg."_AmendementCosignataires" VALUES ('m2', 'p3');
INSERT INTO lake.clair_pg."_AmendementToScrutin" VALUES ('m2', 's2');
INSERT INTO lake.clair_pg.votes
VALUES ('s2', 'p2', 'pour', false, TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01');

INSERT INTO lake.clair_pg.interventions (id, reunion_id, chambre, date, type, contenu,
    parlementaire_id, ordre, orateur_nom, source_uid, dossier_id, created_at, updated_at)
VALUES ('i1', 'r1', 'assemblee', TIMESTAMP '2024-10-03', 'intervention', 'Bonjour.', 'p2', 1,
        'Exemple', 'ITV1', 'id-DLR5L17N1', TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01'),
       ('i2', 'r2', 'assemblee', TIMESTAMP '2024-10-04', 'intervention', 'Bonsoir.', 'p3', 1,
        'Exemple', 'ITV2', 'id-DLR5L17N2', TIMESTAMP '2024-01-01', TIMESTAMP '2024-01-01');
