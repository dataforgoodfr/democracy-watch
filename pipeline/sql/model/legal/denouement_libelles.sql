-- =============================================================================
-- Table : `denouement_libelles` (SQL DuckDB)
-- =============================================================================
-- Rôle : correspondance entre le libellé de traitement d'un amendement dans la
-- source et le statut, la catégorie de dénouement et le motif du modèle interne.
--
-- Libellé AN : le sous-état de traitement, ou l'état quand le sous-état est
-- absent ou vaut 'R' (code sans signification). Ex. 'Cavalier (45)', 'Rejeté',
-- 'En traitement'. Un libellé absent de cette table laisse le statut de
-- l'amendement à NULL et fait échouer les contrôles : il faut l'ajouter ici.
-- =============================================================================

CREATE OR REPLACE TABLE denouement_libelles (
    chambre          VARCHAR NOT NULL CHECK (chambre IN ('assemblee', 'senat')),
    libelle_source   VARCHAR NOT NULL,
    statut           VARCHAR NOT NULL CHECK (statut IN ('en_recevabilite', 'a_discuter', 'en_traitement', 'traite')),
    denouement       VARCHAR CHECK (denouement IN ('adopte', 'rejete', 'retire', 'tombe', 'non_soutenu', 'irrecevable', 'autre')),
    motif_denouement VARCHAR,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    import_id        INTEGER,
    PRIMARY KEY (chambre, libelle_source),
    -- Un libellé « traité » mène toujours à un dénouement, et inversement.
    CHECK ((statut = 'traite') = (denouement IS NOT NULL))
);

INSERT INTO denouement_libelles (chambre, libelle_source, statut, denouement, motif_denouement) VALUES
    -- États sans dénouement
    ('assemblee', 'A discuter',                     'a_discuter',    NULL,          NULL),
    ('assemblee', 'En traitement',                  'en_traitement', NULL,          NULL),
    -- Discuté (en commission ou en séance). 'Retiré' vaut aussi pour l'état Retiré sans détail.
    ('assemblee', 'Adopté',                         'traite',        'adopte',      NULL),
    ('assemblee', 'Rejeté',                         'traite',        'rejete',      NULL),
    ('assemblee', 'Tombé',                          'traite',        'tombe',       NULL),
    ('assemblee', 'Non soutenu',                    'traite',        'non_soutenu', NULL),
    ('assemblee', 'Retiré',                         'traite',        'retire',      NULL),
    -- Retiré
    ('assemblee', 'Retiré avant publication',       'traite',        'retire',      'retire_avant_publication'),
    ('assemblee', 'Retiré après publication',       'traite',        'retire',      'retire_apres_publication'),
    -- Irrecevable 40 (article 40 de la Constitution, lois de finances)
    ('assemblee', 'Charge',                         'traite',        'irrecevable', 'irrecevable_40_charge'),
    ('assemblee', 'Gage',                           'traite',        'irrecevable', 'irrecevable_gage'),
    ('assemblee', 'Crédits',                        'traite',        'irrecevable', 'irrecevable_credits'),
    ('assemblee', 'Cavalier social',                'traite',        'irrecevable', 'cavalier_social'),
    ('assemblee', 'Cavalier budgétaire',            'traite',        'irrecevable', 'cavalier_budgetaire'),
    ('assemblee', 'Irr en première partie',         'traite',        'irrecevable', 'irrecevable_premiere_partie'),
    ('assemblee', 'Irr en seconde partie',          'traite',        'irrecevable', 'irrecevable_seconde_partie'),
    ('assemblee', 'Autres irr LOLF',                'traite',        'irrecevable', 'irrecevable_lolf_autre'),
    ('assemblee', 'Autres irr LOLFSS',              'traite',        'irrecevable', 'irrecevable_lolfss_autre'),
    -- Irrecevable ('Irrecevable' seul = sous-état 'R', sans détail)
    ('assemblee', 'Irrecevable',                    'traite',        'irrecevable', NULL),
    ('assemblee', 'Cavalier (45)',                  'traite',        'irrecevable', 'cavalier_45'),
    ('assemblee', 'Entonnoir (45)',                 'traite',        'irrecevable', 'entonnoir_45'),
    ('assemblee', 'Sous-amendement (98)',           'traite',        'irrecevable', 'irrecevable_98'),
    ('assemblee', 'Autre irrecevabilité',           'traite',        'irrecevable', 'irrecevable_autre'),
    ('assemblee', 'Autre irrecevabilité 40',        'traite',        'irrecevable', 'irrecevable_40_autre'),
    ('assemblee', 'Satisfait ou inopérant (42)',    'traite',        'irrecevable', 'satisfait_inoperant_42'),
    ('assemblee', 'Domaine de la loi (41)',         'traite',        'irrecevable', 'domaine_loi_41'),
    ('assemblee', 'Disposition réglementaire (37)', 'traite',        'irrecevable', 'reglementaire_37'),
    ('assemblee', 'Champ de l''habilitation (38)',  'traite',        'irrecevable', 'habilitation_38'),
    ('assemblee', 'Injonction (20)',                'traite',        'irrecevable', 'injonction_20'),
    ('assemblee', 'Ordre du jour (48)',             'traite',        'irrecevable', 'ordre_du_jour_48'),
    ('assemblee', 'Ratification traité (53)',       'traite',        'irrecevable', 'ratification_53'),
    ('assemblee', 'Domaine loi organique (127)',    'traite',        'irrecevable', 'loi_organique_127'),
    ('assemblee', 'Hors champ',                     'traite',        'irrecevable', 'hors_champ'),
    ('assemblee', 'Hors-délais',                    'traite',        'irrecevable', 'hors_delais'),
    -- Rangés par l'AN sous Irrecevable, mais dans la catégorie `autre` du modèle.
    ('assemblee', 'Doublon',                        'traite',        'autre',       'doublon'),
    ('assemblee', 'effacé',                         'traite',        'autre',       'efface');
