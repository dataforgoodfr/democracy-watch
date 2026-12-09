-- Schéma vide des tables sources Canutes pour le dry-run CI (sans données).
--
-- TODO (futurs modèles Tricoteuses / Canutes) :
-- - Lors de l'ajout d'un nouveau script SQL dans `pipeline/sql/adapters/tricoteuses/`,
--   ajouter ici (ou compléter) les définitions `CREATE TABLE` vides des tables et
--   colonnes sources nécessaires (par exemple
--   `assemblee.deputes_signataires_amendements`, `assemblee.scrutins`).
-- - Ne jamais insérer de données réelles : ce fichier ne doit contenir que du DDL vide.
-- - Pour une autre source (ex. `pipeline/sql/adapters/clair/`), créer un fichier dédié
--   `pipeline/tests/fixtures/<source>_schema.sql`.

CREATE SCHEMA IF NOT EXISTS assemblee;
CREATE SCHEMA IF NOT EXISTS tisseuse;

CREATE TABLE assemblee.acteurs (
    uid VARCHAR,
    slug VARCHAR,
    data VARCHAR
);

CREATE TABLE assemblee.amendements (
    uid VARCHAR,
    data VARCHAR,
    legislature INTEGER
);

CREATE TABLE assemblee.dossiers (
    uid VARCHAR,
    data VARCHAR,
    date_dernier_acte TIMESTAMP WITH TIME ZONE,
    date_prochain_acte TIMESTAMP WITH TIME ZONE,
    legislature INTEGER
);

CREATE TABLE assemblee.documents (
    uid VARCHAR,
    data VARCHAR,
    legislature INTEGER
);

CREATE TABLE assemblee.organes (
    uid VARCHAR,
    data VARCHAR
);

CREATE TABLE tisseuse.assemblee_text_search (
    document_uid VARCHAR,
    item_id VARCHAR,
    item_kind VARCHAR,
    item_label VARCHAR,
    item_title VARCHAR,
    article_anchor VARCHAR,
    article_number VARCHAR,
    content VARCHAR,
    legislature INTEGER,
    dossier_uid VARCHAR,
    dossier_title VARCHAR,
    document_date DATE,
    document_date_kind VARCHAR,
    document_number VARCHAR,
    document_provenance VARCHAR,
    document_title VARCHAR,
    document_type_code VARCHAR,
    projection_hash VARCHAR,
    source_hash VARCHAR,
    source_url VARCHAR,
    text_search VARCHAR,
    updated_at TIMESTAMP WITH TIME ZONE
);
