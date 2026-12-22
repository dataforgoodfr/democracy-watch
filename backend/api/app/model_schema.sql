-- FICHIER GÉNÉRÉ depuis pipeline/sql/20_model/legal : `make model-types`.
CREATE TYPE statut_import AS ENUM ('en_cours', 'termine', 'echoue');
CREATE TYPE civilite AS ENUM ('m', 'mme');
CREATE TYPE genre AS ENUM ('femme', 'homme', 'non_binaire');
CREATE TYPE niveau_formation AS ENUM ('sans_diplome', 'secondaire', 'bac', 'bac_2', 'licence', 'master', 'doctorat', 'grande_ecole');
CREATE TYPE type_coordonnee AS ENUM ('email', 'telephone', 'telecopie', 'site', 'blog', 'page_institutionnelle', 'x', 'facebook', 'instagram', 'linkedin', 'bluesky', 'threads', 'tiktok', 'youtube', 'tumblr', 'mediapart', 'huffpost');
CREATE TYPE chambre AS ENUM ('assemblee', 'senat', 'parlement_europeen');
CREATE TYPE type_periode AS ENUM ('legislature', 'session_senat', 'legislature_europeenne');
CREATE TYPE type_organe AS ENUM ('ASSEMBLEE', 'SENAT', 'BUREAU', 'CONFPT', 'GP', 'GROUPESENAT', 'PARPOL', 'ALLIANCE', 'GA', 'GE', 'GEVI', 'COMPER', 'COMSENAT', 'CMP', 'CNPE', 'CNPS', 'COMSPSENAT', 'COMNL', 'MISINFO', 'MISINFOCOM', 'MISINFOPRE', 'DELEG', 'DELEGBUREAU', 'DELEGSENAT', 'OFFPAR', 'GOUVERNEMENT', 'MINISTERE', 'PRESREP', 'CONSTITU', 'HCJ', 'CJR', 'API', 'ORGEXTPARL');
CREATE TYPE famille_organe AS ENUM ('instance', 'groupe', 'commission', 'mission', 'delegation', 'gouvernement', 'juridiction', 'externe');
CREATE TYPE qualite_mandat AS ENUM ('membre', 'membre_titulaire', 'membre_suppleant', 'membre_de_droit', 'membre_bureau', 'president', 'president_de_droit', 'president_delegue', 'president_executif', 'co_president', 'vice_president', 'vice_president_delegue', 'vice_president_honneur', 'secretaire', 'secretaire_adjoint', 'secretaire_general', 'secretaire_general_adjoint', 'questeur', 'tresorier', 'tresorier_adjoint', 'rapporteur', 'co_rapporteur', 'rapporteur_adjoint', 'rapporteur_general', 'rapporteur_special', 'rapporteur_pour_avis', 'rapporteur_thematique', 'porte_parole', 'delegue', 'representant', 'representant_suppleant', 'chef', 'president_republique', 'premier_ministre', 'ministre', 'ministre_delegue', 'secretaire_etat', 'en_mission', 'collaborateur', 'autre');
CREATE TYPE procedure_parlementaire AS ENUM ('loi_ordinaire', 'loi_organique', 'loi_constitutionnelle', 'loi_programmation', 'loi_finances', 'loi_finances_rectificative', 'loi_approbation_comptes', 'loi_financement_secu', 'loi_financement_secu_rectificative', 'ratification_traite', 'loi_referendum_art11', 'resolution', 'resolution_34_1', 'resolution_europeenne', 'resolution_reglement', 'commission_enquete', 'prerogatives_commission_enquete', 'mission_information', 'rapport_information', 'motion_referendaire', 'engagement_responsabilite', 'declaration_gouvernement', 'message_president_republique', 'allocution_president_assemblee', 'responsabilite_penale_president', 'immunite', 'petition');
CREATE TYPE nature_texte AS ENUM ('projet', 'proposition', 'texte_commission', 'texte_adopte');
CREATE TYPE statut_dossier AS ENUM ('en_cours', 'clos');
CREATE TYPE denouement_dossier AS ENUM ('promulgue', 'adopte', 'rejete', 'caduc', 'fusionne', 'retire');
CREATE TYPE statut_amendement AS ENUM ('en_recevabilite', 'a_discuter', 'en_traitement', 'traite');
CREATE TYPE categorie_denouement AS ENUM ('adopte', 'rejete', 'retire', 'tombe', 'non_soutenu', 'irrecevable', 'autre');
CREATE TYPE motif_denouement AS ENUM ('adopte_modifie', 'retire_avant_publication', 'retire_apres_publication', 'retire_avant_seance', 'irrecevable_40_charge', 'irrecevable_40_autre', 'irrecevable_gage', 'irrecevable_credits', 'irrecevable_lolf', 'irrecevable_lolf_autre', 'irrecevable_lolfss', 'irrecevable_lolfss_autre', 'irrecevable_premiere_partie', 'irrecevable_seconde_partie', 'irrecevable_98', 'irrecevable_autre', 'cavalier_45', 'cavalier_social', 'cavalier_budgetaire', 'entonnoir_45', 'cmp_45', 'satisfait_inoperant_42', 'domaine_loi_41', 'reglementaire_37', 'habilitation_38', 'injonction_20', 'ordre_du_jour_48', 'ratification_53', 'loi_organique_127', 'hors_champ', 'hors_delais', 'doublon', 'efface', 'satisfait', 'non_examine');
CREATE TYPE position_discussion AS ENUM ('premier', 'milieu', 'dernier');
CREATE TYPE type_reunion AS ENUM ('seance', 'commission', 'initiative_parlementaire');
CREATE TYPE statut_reunion AS ENUM ('confirme', 'annule');
CREATE TYPE type_intervention AS ENUM ('intervention', 'interruption', 'question', 'reponse_gouvernement', 'explication_vote');
CREATE TYPE type_vote AS ENUM ('ordinaire', 'solennel', 'motion_censure');
CREATE TYPE objet_vote AS ENUM ('amendement', 'article', 'ensemble', 'motion', 'credits', 'declaration', 'autre');
CREATE TYPE denouement_scrutin AS ENUM ('adopte', 'rejete');
CREATE TYPE position_vote AS ENUM ('pour', 'contre', 'abstention', 'non_votant', 'absent');
CREATE TYPE type_lien_organe AS ENUM ('membre_de', 'succede_a', 'affilie_a');
CREATE MACRO non_vide(s) AS ((S IS NULL) OR ("trim"(S) != ''));
CREATE MACRO est_md5(h) AS ((H IS NULL) OR regexp_full_match(H, '[0-9a-f]{32}'));
CREATE MACRO est_url(u) AS ((U IS NULL) OR regexp_full_match(U, 'https?://\S+'));
CREATE MACRO se_chevauchent(debut_a, fin_a, debut_b, fin_b) AS ((DEBUT_A <= COALESCE(FIN_B, CAST('9999-12-31' AS DATE))) AND (DEBUT_B <= COALESCE(FIN_A, CAST('9999-12-31' AS DATE))));
CREATE MACRO en_cours_le(debut, fin, d) AS (((DEBUT IS NULL) OR (DEBUT <= D)) AND ((FIN IS NULL) OR (D <= FIN)));
CREATE MACRO coordonnee_valide(TYPE_COORDONNEE, v) AS CASE  WHEN ((TYPE_COORDONNEE = 'email')) THEN (regexp_full_match(V, '[^@\s]+@[^@\s]+\.[^@\s]+')) WHEN ((TYPE_COORDONNEE IN ('telephone', 'telecopie'))) THEN (regexp_full_match(V, '\+?[0-9][0-9 .()-]{5,}')) WHEN ((TYPE_COORDONNEE IN ('site', 'blog', 'page_institutionnelle', 'mediapart', 'huffpost'))) THEN (regexp_full_match(V, 'https?://\S+')) WHEN ((TYPE_COORDONNEE IN ('x', 'facebook', 'instagram', 'linkedin', 'bluesky', 'threads', 'tiktok', 'youtube', 'tumblr'))) THEN (regexp_full_match(V, '\S+')) ELSE false END;
CREATE MACRO url_coordonnee(TYPE_COORDONNEE, v) AS CASE  WHEN (regexp_matches(V, '^https?://')) THEN (V) WHEN ((TYPE_COORDONNEE = 'email')) THEN (('mailto:' || V)) WHEN ((TYPE_COORDONNEE IN ('telephone', 'telecopie'))) THEN (('tel:' || "replace"(V, ' ', ''))) WHEN ((TYPE_COORDONNEE = 'x')) THEN (('https://x.com/' || ltrim(V, '@'))) WHEN ((TYPE_COORDONNEE = 'facebook')) THEN (('https://www.facebook.com/' || ltrim(V, '@'))) WHEN ((TYPE_COORDONNEE = 'instagram')) THEN (('https://www.instagram.com/' || ltrim(V, '@'))) WHEN ((TYPE_COORDONNEE = 'linkedin')) THEN (('https://www.linkedin.com/in/' || ltrim(V, '@'))) WHEN ((TYPE_COORDONNEE = 'bluesky')) THEN (('https://bsky.app/profile/' || ltrim(V, '@'))) WHEN ((TYPE_COORDONNEE = 'threads')) THEN (('https://www.threads.net/@' || ltrim(V, '@'))) WHEN ((TYPE_COORDONNEE = 'tiktok')) THEN (('https://www.tiktok.com/@' || ltrim(V, '@'))) WHEN ((TYPE_COORDONNEE = 'youtube')) THEN (('https://www.youtube.com/@' || ltrim(V, '@'))) ELSE NULL END;
CREATE MACRO famille_du_type(t) AS CAST(CASE  WHEN ((T IN ('ASSEMBLEE', 'SENAT', 'BUREAU', 'CONFPT'))) THEN ('instance') WHEN ((T IN ('GP', 'GROUPESENAT', 'PARPOL', 'ALLIANCE', 'GA', 'GE', 'GEVI'))) THEN ('groupe') WHEN ((T IN ('COMPER', 'COMSENAT', 'CMP', 'CNPE', 'CNPS', 'COMSPSENAT', 'COMNL'))) THEN ('commission') WHEN ((T IN ('MISINFO', 'MISINFOCOM', 'MISINFOPRE'))) THEN ('mission') WHEN ((T IN ('DELEG', 'DELEGBUREAU', 'DELEGSENAT', 'OFFPAR'))) THEN ('delegation') WHEN ((T IN ('GOUVERNEMENT', 'MINISTERE', 'PRESREP'))) THEN ('gouvernement') WHEN ((T IN ('CONSTITU', 'HCJ', 'CJR'))) THEN ('juridiction') WHEN ((T IN ('API', 'ORGEXTPARL'))) THEN ('externe') ELSE NULL END AS famille_organe);
CREATE MACRO chambre_du_type(t) AS CAST(CASE  WHEN ((T = 'ASSEMBLEE')) THEN ('assemblee') WHEN ((T IN ('SENAT', 'COMSENAT', 'COMSPSENAT', 'DELEGSENAT', 'GROUPESENAT'))) THEN ('senat') ELSE NULL END AS chambre);
CREATE MACRO libelle_type_organe(t) AS CASE  WHEN ((T = 'ASSEMBLEE')) THEN ('Assemblée nationale') WHEN ((T = 'SENAT')) THEN ('Sénat') WHEN ((T = 'BUREAU')) THEN ('Bureau') WHEN ((T = 'CONFPT')) THEN ('Conférence des présidents') WHEN ((T = 'GP')) THEN ('Groupe politique') WHEN ((T = 'GROUPESENAT')) THEN ('Groupe politique du Sénat') WHEN ((T = 'PARPOL')) THEN ('Parti politique') WHEN ((T = 'ALLIANCE')) THEN ('Alliance politique') WHEN ((T = 'GA')) THEN ('Groupe d''amitié') WHEN ((T = 'GE')) THEN ('Groupe d''études') WHEN ((T = 'GEVI')) THEN ('Groupe d''études à vocation internationale') WHEN ((T = 'COMPER')) THEN ('Commission permanente') WHEN ((T = 'COMSENAT')) THEN ('Commission du Sénat') WHEN ((T = 'CMP')) THEN ('Commission mixte paritaire') WHEN ((T = 'CNPE')) THEN ('Commission d''enquête') WHEN ((T = 'CNPS')) THEN ('Commission spéciale') WHEN ((T = 'COMSPSENAT')) THEN ('Commission spéciale du Sénat') WHEN ((T = 'COMNL')) THEN ('Autre commission') WHEN ((T = 'MISINFO')) THEN ('Mission d''information') WHEN ((T = 'MISINFOCOM')) THEN ('Mission d''information commune') WHEN ((T = 'MISINFOPRE')) THEN ('Mission d''information de la Conférence des présidents') WHEN ((T = 'DELEG')) THEN ('Délégation parlementaire') WHEN ((T = 'DELEGBUREAU')) THEN ('Délégation du Bureau') WHEN ((T = 'DELEGSENAT')) THEN ('Délégation du Sénat') WHEN ((T = 'OFFPAR')) THEN ('Office parlementaire') WHEN ((T = 'GOUVERNEMENT')) THEN ('Gouvernement') WHEN ((T = 'MINISTERE')) THEN ('Ministère') WHEN ((T = 'PRESREP')) THEN ('Présidence de la République') WHEN ((T = 'CONSTITU')) THEN ('Conseil constitutionnel') WHEN ((T = 'HCJ')) THEN ('Haute Cour') WHEN ((T = 'CJR')) THEN ('Cour de justice de la République') WHEN ((T = 'API')) THEN ('Assemblée parlementaire internationale') WHEN ((T = 'ORGEXTPARL')) THEN ('Organisme extra-parlementaire') ELSE NULL END;
CREATE MACRO libelle_qualite(q, civ) AS (SELECT CASE  WHEN ((CIV = 'mme')) THEN (F) WHEN ((CIV = 'm')) THEN (H) ELSE N END AS LIBELLE FROM (SELECT * FROM (VALUES ('membre', 'Membre', 'Membre', 'Membre'), ('membre_titulaire', 'Membre titulaire', 'Membre titulaire', 'Membre titulaire'), ('membre_suppleant', 'Membre suppléant', 'Membre suppléante', 'Membre suppléant·e'), ('membre_de_droit', 'Membre de droit', 'Membre de droit', 'Membre de droit'), ('membre_bureau', 'Membre du bureau', 'Membre du bureau', 'Membre du bureau'), ('president', 'Président', 'Présidente', 'Président·e'), ('president_de_droit', 'Président de droit', 'Présidente de droit', 'Président·e de droit'), ('president_delegue', 'Président délégué', 'Présidente déléguée', 'Président·e délégué·e'), ('president_executif', 'Président exécutif', 'Présidente exécutive', 'Président·e exécutif·ve'), ('co_president', 'Coprésident', 'Coprésidente', 'Coprésident·e'), ('vice_president', 'Vice-président', 'Vice-présidente', 'Vice-président·e'), ('vice_president_delegue', 'Vice-président délégué', 'Vice-présidente déléguée', 'Vice-président·e délégué·e'), ('vice_president_honneur', 'Vice-président d''honneur', 'Vice-présidente d''honneur', 'Vice-président·e d''honneur'), ('secretaire', 'Secrétaire', 'Secrétaire', 'Secrétaire'), ('secretaire_adjoint', 'Secrétaire adjoint', 'Secrétaire adjointe', 'Secrétaire adjoint·e'), ('secretaire_general', 'Secrétaire général', 'Secrétaire générale', 'Secrétaire général·e'), ('secretaire_general_adjoint', 'Secrétaire général adjoint', 'Secrétaire générale adjointe', 'Secrétaire général·e adjoint·e'), ('questeur', 'Questeur', 'Questrice', 'Questeur·rice'), ('tresorier', 'Trésorier', 'Trésorière', 'Trésorier·e'), ('tresorier_adjoint', 'Trésorier adjoint', 'Trésorière adjointe', 'Trésorier·e adjoint·e'), ('rapporteur', 'Rapporteur', 'Rapporteure', 'Rapporteur·e'), ('co_rapporteur', 'Corapporteur', 'Corapporteure', 'Corapporteur·e'), ('rapporteur_adjoint', 'Rapporteur adjoint', 'Rapporteure adjointe', 'Rapporteur·e adjoint·e'), ('rapporteur_general', 'Rapporteur général', 'Rapporteure générale', 'Rapporteur·e général·e'), ('rapporteur_special', 'Rapporteur spécial', 'Rapporteure spéciale', 'Rapporteur·e spécial·e'), ('rapporteur_pour_avis', 'Rapporteur pour avis', 'Rapporteure pour avis', 'Rapporteur·e pour avis'), ('rapporteur_thematique', 'Rapporteur thématique', 'Rapporteure thématique', 'Rapporteur·e thématique'), ('porte_parole', 'Porte-parole', 'Porte-parole', 'Porte-parole'), ('delegue', 'Délégué', 'Déléguée', 'Délégué·e'), ('representant', 'Représentant', 'Représentante', 'Représentant·e'), ('representant_suppleant', 'Représentant suppléant', 'Représentante suppléante', 'Représentant·e suppléant·e'), ('chef', 'Chef', 'Cheffe', 'Chef·fe'), ('president_republique', 'Président de la République', 'Présidente de la République', 'Président·e de la République'), ('premier_ministre', 'Premier ministre', 'Première ministre', 'Premier·ère ministre'), ('ministre', 'Ministre', 'Ministre', 'Ministre'), ('ministre_delegue', 'Ministre délégué', 'Ministre déléguée', 'Ministre délégué·e'), ('secretaire_etat', 'Secrétaire d''État', 'Secrétaire d''État', 'Secrétaire d''État'), ('en_mission', 'En mission', 'En mission', 'En mission'), ('collaborateur', 'Collaborateur', 'Collaboratrice', 'Collaborateur·rice'), ('autre', 'Autre fonction', 'Autre fonction', 'Autre fonction')) AS valueslist) AS T(CODE, H, F, N) WHERE (CODE = CAST(Q AS VARCHAR)));
CREATE MACRO categorie_du_motif(m) AS CAST(CASE  WHEN ((M = 'adopte_modifie')) THEN ('adopte') WHEN ((M IN ('retire_avant_publication', 'retire_apres_publication', 'retire_avant_seance'))) THEN ('retire') WHEN ((M IN ('doublon', 'efface', 'satisfait', 'non_examine'))) THEN ('autre') WHEN ((M IN ('irrecevable_40_charge', 'irrecevable_40_autre', 'irrecevable_gage', 'irrecevable_credits', 'irrecevable_lolf', 'irrecevable_lolf_autre', 'irrecevable_lolfss', 'irrecevable_lolfss_autre', 'irrecevable_premiere_partie', 'irrecevable_seconde_partie', 'irrecevable_98', 'irrecevable_autre', 'cavalier_45', 'cavalier_social', 'cavalier_budgetaire', 'entonnoir_45', 'cmp_45', 'satisfait_inoperant_42', 'domaine_loi_41', 'reglementaire_37', 'habilitation_38', 'injonction_20', 'ordre_du_jour_48', 'ratification_53', 'loi_organique_127', 'hors_champ', 'hors_delais'))) THEN ('irrecevable') ELSE NULL END AS categorie_denouement);
CREATE MACRO libelle_procedure(p) AS CASE  WHEN ((P = 'loi_ordinaire')) THEN ('Loi ordinaire') WHEN ((P = 'loi_organique')) THEN ('Loi organique') WHEN ((P = 'loi_constitutionnelle')) THEN ('Loi constitutionnelle') WHEN ((P = 'loi_programmation')) THEN ('Loi de programmation') WHEN ((P = 'loi_finances')) THEN ('Loi de finances de l''année') WHEN ((P = 'loi_finances_rectificative')) THEN ('Loi de finances rectificative') WHEN ((P = 'loi_approbation_comptes')) THEN ('Loi d''approbation des comptes (ex-loi de règlement)') WHEN ((P = 'loi_financement_secu')) THEN ('Loi de financement de la sécurité sociale') WHEN ((P = 'loi_financement_secu_rectificative')) THEN ('Loi de financement rectificative de la sécurité sociale') WHEN ((P = 'ratification_traite')) THEN ('Ratification d''un traité ou d''une convention') WHEN ((P = 'loi_referendum_art11')) THEN ('Proposition de loi référendaire (article 11)') WHEN ((P = 'resolution')) THEN ('Résolution') WHEN ((P = 'resolution_34_1')) THEN ('Résolution (article 34-1)') WHEN ((P = 'resolution_europeenne')) THEN ('Résolution européenne') WHEN ((P = 'resolution_reglement')) THEN ('Modification du règlement') WHEN ((P = 'commission_enquete')) THEN ('Commission d''enquête') WHEN ((P = 'prerogatives_commission_enquete')) THEN ('Attribution des prérogatives d''une commission d''enquête') WHEN ((P = 'mission_information')) THEN ('Mission d''information') WHEN ((P = 'rapport_information')) THEN ('Rapport d''information sans mission') WHEN ((P = 'motion_referendaire')) THEN ('Motion référendaire') WHEN ((P = 'engagement_responsabilite')) THEN ('Engagement de la responsabilité du Gouvernement') WHEN ((P = 'declaration_gouvernement')) THEN ('Déclaration du Gouvernement') WHEN ((P = 'message_president_republique')) THEN ('Message du président de la République') WHEN ((P = 'allocution_president_assemblee')) THEN ('Allocution du président de l''Assemblée nationale') WHEN ((P = 'responsabilite_penale_president')) THEN ('Responsabilité pénale du président de la République') WHEN ((P = 'immunite')) THEN ('Immunité parlementaire') WHEN ((P = 'petition')) THEN ('Pétition') ELSE NULL END;
CREATE TABLE amendements (
    "id" INTEGER,
    "code_amendement" VARCHAR,
    "texte_id" INTEGER,
    "dossier_id" INTEGER,
    "article_id" INTEGER,
    "parent_id" INTEGER,
    "organe_examen_id" INTEGER,
    "deliberation" SMALLINT,
    "auteur_id" INTEGER,
    "auteur_organe_id" INTEGER,
    "groupe_id" INTEGER,
    "numero" VARCHAR,
    "numero_ordre" INTEGER,
    "article_vise" VARCHAR,
    "alinea_numero" SMALLINT,
    "statut" statut_amendement,
    "denouement" categorie_denouement,
    "motif_denouement" motif_denouement,
    "date_depot" DATE,
    "date_denouement" TIMESTAMP WITH TIME ZONE,
    "est_racine" BOOLEAN,
    "parent_doit_etre_racine" BOOLEAN,
    "dispositif" VARCHAR,
    "expose_sommaire" VARCHAR,
    "discussion_commune_id" INTEGER,
    "discussion_identique_id" INTEGER,
    "position_commune" position_discussion,
    "position_identique" position_discussion,
    "created_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "updated_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "import_id" INTEGER,
    "source_hash" VARCHAR
);
CREATE TABLE amendement_cosignataires (
    "amendement_id" INTEGER,
    "personne_id" INTEGER,
    "dossier_id" INTEGER,
    "rang" SMALLINT,
    "created_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "updated_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "import_id" INTEGER
);
CREATE TABLE amendement_discussions (
    "amendement_id" INTEGER,
    "reunion_id" INTEGER,
    "cle_tri" VARCHAR,
    "created_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "updated_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "import_id" INTEGER
);
CREATE TABLE articles (
    "id" INTEGER,
    "texte_id" INTEGER,
    "ordre" SMALLINT,
    "ordre_ref" SMALLINT,
    "ordre_place" SMALLINT,
    "est_emplacement" BOOLEAN,
    "est_supprime" BOOLEAN DEFAULT false,
    "numero" VARCHAR,
    "libelle" VARCHAR,
    "contenu" VARCHAR,
    "alineas" VARCHAR[],
    "created_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "updated_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "import_id" INTEGER
);
CREATE TABLE article_filiations (
    "article_id" INTEGER,
    "article_source_id" INTEGER,
    "created_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "updated_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "import_id" INTEGER
);
CREATE TABLE circonscriptions (
    "id" INTEGER,
    "code" VARCHAR,
    "departement" VARCHAR,
    "numero" SMALLINT,
    "libelle" VARCHAR,
    "created_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "updated_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "import_id" INTEGER
);
CREATE TABLE dossiers (
    "id" INTEGER,
    "code_dossier" VARCHAR,
    "procedure_dossier" procedure_parlementaire,
    "titre" VARCHAR,
    "titre_court" VARCHAR,
    "statut" statut_dossier,
    "denouement" denouement_dossier,
    "date_depot" DATE,
    "date_denouement" DATE,
    "loi_numero" VARCHAR,
    "loi_titre" VARCHAR,
    "loi_date_jo" DATE,
    "url_legifrance" VARCHAR,
    "etape_code" VARCHAR,
    "etape_libelle" VARCHAR,
    "derniere_decision" VARCHAR,
    "date_dernier_acte" DATE,
    "date_prochain_acte" DATE,
    "commission_fond_id" INTEGER,
    "created_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "updated_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "import_id" INTEGER,
    "source_hash" VARCHAR
);
CREATE TABLE groupes_politiques (
    "organe_id" INTEGER,
    "organe_type" type_organe,
    "couleur" VARCHAR,
    "logo_url" VARCHAR,
    "position_politique" VARCHAR,
    "created_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "updated_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "import_id" INTEGER
);
CREATE TABLE imports (
    "id" INTEGER,
    "source_name" VARCHAR,
    "jeu_de_donnees" VARCHAR,
    "statut" statut_import,
    "debut" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "fin" TIMESTAMP WITH TIME ZONE,
    "nb_lignes_ecrites" INTEGER,
    "version_chargeur" VARCHAR,
    "created_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "updated_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp
);
CREATE TABLE interventions (
    "id" INTEGER,
    "code_intervention" VARCHAR,
    "reunion_id" INTEGER,
    "ordre" INTEGER,
    "personne_id" INTEGER,
    "dossier_id" INTEGER,
    "texte_id" INTEGER,
    "article_id" INTEGER,
    "intervention_type" type_intervention,
    "est_presidence" BOOLEAN DEFAULT false,
    "orateur_libelle" VARCHAR,
    "qualite" VARCHAR,
    "contenu" VARCHAR,
    "created_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "updated_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "import_id" INTEGER,
    "source_hash" VARCHAR
);
CREATE TABLE intervention_amendements (
    "intervention_id" INTEGER,
    "amendement_id" INTEGER,
    "created_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "updated_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "import_id" INTEGER
);
CREATE TABLE intervention_scrutins (
    "intervention_id" INTEGER,
    "scrutin_id" INTEGER,
    "created_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "updated_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "import_id" INTEGER
);
CREATE TABLE mandats (
    "id" INTEGER,
    "code_mandat" VARCHAR,
    "personne_id" INTEGER,
    "organe_id" INTEGER,
    "organe_type" type_organe,
    "qualite" qualite_mandat,
    "rang" SMALLINT,
    "qualite_precision" VARCHAR,
    "circonscription_id" INTEGER,
    "date_debut" DATE,
    "date_fin" DATE,
    "created_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "updated_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "import_id" INTEGER,
    "source_hash" VARCHAR
);
CREATE TABLE organes (
    "id" INTEGER,
    "code_organe" VARCHAR,
    "organe_type" type_organe,
    "chambre" chambre,
    "parent_id" INTEGER,
    "nom" VARCHAR,
    "nom_court" VARCHAR,
    "nom_precedent" VARCHAR,
    "nom_court_precedent" VARCHAR,
    "date_debut" DATE,
    "date_fin" DATE,
    "created_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "updated_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "import_id" INTEGER,
    "source_hash" VARCHAR
);
CREATE TABLE organe_liens (
    "organe_id" INTEGER,
    "organe_cible_id" INTEGER,
    "organe_lien_type" type_lien_organe,
    "date_debut" DATE,
    "date_fin" DATE,
    "created_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "updated_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "import_id" INTEGER
);
CREATE TABLE periodes_legislatives (
    "id" SMALLINT,
    "chambre" chambre,
    "period_type" type_periode,
    "numero" SMALLINT,
    "libelle" VARCHAR,
    "date_debut" DATE,
    "date_fin" DATE,
    "created_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "updated_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "import_id" INTEGER
);
CREATE TABLE personnes (
    "id" INTEGER,
    "slug" VARCHAR,
    "nom" VARCHAR,
    "nom_naissance" VARCHAR,
    "prenom" VARCHAR,
    "civilite" civilite,
    "genre" genre,
    "date_naissance" DATE,
    "lieu_naissance" VARCHAR,
    "code_insee_naissance" VARCHAR,
    "date_deces" DATE,
    "profession" VARCHAR,
    "photo_url" VARCHAR,
    "created_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "updated_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "import_id" INTEGER,
    "source_hash" VARCHAR
);
CREATE TABLE personne_activites (
    "personne_id" INTEGER,
    "rang" SMALLINT,
    "employeur" VARCHAR,
    "employeur_siren" VARCHAR,
    "poste" VARCHAR,
    "date_debut" DATE,
    "date_fin" DATE,
    "source_name" VARCHAR,
    "created_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "updated_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "import_id" INTEGER
);
CREATE TABLE personne_coordonnees (
    "personne_id" INTEGER,
    "coordonnee_type" type_coordonnee,
    "valeur" VARCHAR,
    "source_name" VARCHAR,
    "date_debut" DATE,
    "date_fin" DATE,
    "created_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "updated_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "import_id" INTEGER
);
CREATE TABLE personne_formations (
    "personne_id" INTEGER,
    "rang" SMALLINT,
    "etablissement" VARCHAR,
    "diplome" VARCHAR,
    "niveau" niveau_formation,
    "annee_debut" SMALLINT,
    "annee_fin" SMALLINT,
    "source_name" VARCHAR,
    "created_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "updated_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "import_id" INTEGER
);
CREATE TABLE personne_identifiants (
    "personne_id" INTEGER,
    "source_name" VARCHAR,
    "valeur" VARCHAR,
    "created_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "updated_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "import_id" INTEGER
);
CREATE TABLE reunions (
    "id" INTEGER,
    "code_reunion" VARCHAR,
    "organe_id" INTEGER,
    "reunion_type" type_reunion,
    "statut" statut_reunion,
    "debut" TIMESTAMP WITH TIME ZONE,
    "fin" TIMESTAMP WITH TIME ZONE,
    "lieu" VARCHAR,
    "created_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "updated_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "import_id" INTEGER,
    "source_hash" VARCHAR
);
CREATE TABLE scrutins (
    "id" INTEGER,
    "code_scrutin" VARCHAR,
    "periode_legislative_id" SMALLINT,
    "chambre" chambre,
    "numero" INTEGER,
    "date_scrutin" DATE,
    "reunion_id" INTEGER,
    "dossier_id" INTEGER,
    "texte_id" INTEGER,
    "article_id" INTEGER,
    "type_vote" type_vote,
    "objet_vote" objet_vote,
    "titre" VARCHAR,
    "demandeur" VARCHAR,
    "denouement" denouement_scrutin,
    "nb_votants" SMALLINT,
    "nb_pour" SMALLINT,
    "nb_contre" SMALLINT,
    "nb_abstention" SMALLINT,
    "created_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "updated_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "import_id" INTEGER,
    "source_hash" VARCHAR
);
CREATE TABLE scrutin_amendements (
    "scrutin_id" INTEGER,
    "amendement_id" INTEGER,
    "created_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "updated_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "import_id" INTEGER
);
CREATE TABLE scrutin_groupes (
    "scrutin_id" INTEGER,
    "groupe_id" INTEGER,
    "position_majoritaire" position_vote,
    "nb_pour" SMALLINT,
    "nb_contre" SMALLINT,
    "nb_abstention" SMALLINT,
    "nb_non_votants" SMALLINT,
    "created_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "updated_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "import_id" INTEGER
);
CREATE TABLE sources (
    "code" VARCHAR,
    "libelle" VARCHAR,
    "url" VARCHAR,
    "licence" VARCHAR,
    "attribution" VARCHAR,
    "format_identifiant" VARCHAR,
    "created_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "updated_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp
);
CREATE TABLE textes (
    "id" INTEGER,
    "code_texte" VARCHAR,
    "dossier_id" INTEGER,
    "periode_legislative_id" SMALLINT,
    "chambre" chambre,
    "nature" nature_texte,
    "numero" SMALLINT,
    "ordre_dossier" SMALLINT,
    "titre" VARCHAR,
    "texte_source_id" INTEGER,
    "date_depot" DATE,
    "created_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "updated_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "import_id" INTEGER,
    "source_hash" VARCHAR
);
CREATE TABLE votes (
    "scrutin_id" INTEGER,
    "personne_id" INTEGER,
    "groupe_id" INTEGER,
    "position_vote" position_vote,
    "par_delegation" BOOLEAN DEFAULT false,
    "created_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "updated_at" TIMESTAMP WITH TIME ZONE DEFAULT current_timestamp,
    "import_id" INTEGER
);
