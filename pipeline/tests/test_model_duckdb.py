"""Tests unittest (bibliothèque standard seule) du modèle DuckDB.

Le module python duckdb exécute en mémoire le SQL réel du modèle, compilé à la volée depuis
pipeline/sql/20_model/legal par compile_model.sh ; la base d'analyse locale
(DW_MODEL_SNAPSHOT, sinon clair_dw_model_zstd.duckdb à la racine) n'est ouverte qu'en
lecture seule, par le test d'instantané ; il est ignoré si elle est absente.
"""

import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import duckdb as duckdb_module

from pipeline.compile import COMPILER, compiled_sql

ROOT = Path(__file__).resolve().parents[2]
BLOCKS = ROOT / "pipeline/sql/20_model/legal"
SNAPSHOT = Path(os.environ.get("DW_MODEL_SNAPSHOT", ROOT / "clair_dw_model_zstd.duckdb"))
_BUILD = tempfile.TemporaryDirectory(prefix="model_duckdb_")
_COMPILED = None


def compiled_model() -> Path:
    """Compile les blocs dans un dossier temporaire, une fois par session de test."""
    global _COMPILED
    if _COMPILED is None:
        _COMPILED = compiled_sql(BLOCKS, Path(_BUILD.name))
    return _COMPILED


VIEWS = (
    "V_DOSSIERS_TEXTES",
    "V_DOSSIERS_ARTICLES",
    "V_DOSSIERS_AMENDEMENTS",
    "V_TEXTES_ARTICLES",
    "V_TEXTES_AMENDEMENTS",
    "V_ARTICLES_AMENDEMENTS",
    "V_AMENDEMENTS_SOUS_AMENDEMENTS",
)
ID_TABLES = (
    "IMPORTS",
    "PERIODES_LEGISLATIVES",
    "PERSONNES",
    "ORGANES",
    "CIRCONSCRIPTIONS",
    "MANDATS",
    "DOSSIERS",
    "TEXTES",
    "ARTICLES",
    "AMENDEMENTS",
    "REUNIONS",
    "SCRUTINS",
    "INTERVENTIONS",
)
FIXTURE = """
INSERT INTO periodes_legislatives (id,chambre,period_type,numero,libelle,date_debut)
VALUES (1,'senat','session_senat',2025,'Session 2025',DATE '2025-10-01');
INSERT INTO dossiers (id,code_dossier,titre,procedure_dossier,statut,date_depot) VALUES
(4,'SENAT-d4','Dossier même date que d1','loi_ordinaire','en_cours','2025-11-01'),
(1,'SENAT-d1','Dossier récent','loi_ordinaire','en_cours','2025-11-01'),
(2,'SENAT-d2','Dossier ancien','resolution','en_cours','2025-10-01'),
(3,'SENAT-d3','Dossier sans texte',NULL,'en_cours',NULL);
INSERT INTO textes (id,code_texte,dossier_id,periode_legislative_id,chambre,nature,
 ordre_dossier,titre)
VALUES (11,'SENAT-TXT-11',1,1,'senat','proposition',2,'Deuxième texte'),
(12,'SENAT-TXT-12',1,1,'senat','proposition',1,'Premier texte'),
(13,'SENAT-TXT-13',2,1,'senat','proposition',1,'Texte ancien'),
(14,'SENAT-TXT-14',1,1,'senat','proposition',3,'Texte sans article'),
(15,'SENAT-TXT-15',4,1,'senat','proposition',1,'Texte du dossier 4');
INSERT INTO articles (id,texte_id,ordre,ordre_place,est_emplacement,est_supprime,numero,libelle,
 contenu)
VALUES (121,12,1,10,false,false,'PREMIER','Article premier','Contenu premier'),
(123,12,2,20,false,true,'2','Article 2 supprimé',NULL),
(110,11,1,10,false,false,'PREMIER','Article premier',NULL),
(130,13,1,10,false,false,'PREMIER','Article sans amendement',NULL);
INSERT INTO articles (id,texte_id,ordre_ref,ordre_place,est_emplacement,libelle)
VALUES (120,12,NULL,0,true,'Titre'),(124,12,NULL,5,true,'Avant le premier'),
(122,12,1,15,true,'Après le premier');
INSERT INTO amendements (id,code_amendement,texte_id,dossier_id,article_id,numero,
 numero_ordre,statut,est_racine,dispositif)
VALUES (101,'SENAT-AMD-101',12,1,121,'10',10,'a_discuter',true,'Dispositif 10'),
(102,'SENAT-AMD-102',12,1,121,'2',2,'a_discuter',true,'Dispositif 2'),
(103,'SENAT-AMD-103',12,1,122,'3',3,'a_discuter',true,NULL),
(104,'SENAT-AMD-104',11,1,110,'1',1,'a_discuter',true,NULL),
(105,'SENAT-AMD-105',14,1,NULL,'1',1,'a_discuter',true,NULL),
(106,'SENAT-AMD-106',12,1,121,'2 rect.',2,'a_discuter',true,NULL),
(107,'SENAT-AMD-107',12,1,123,'Inconnu',NULL,'a_discuter',true,NULL),
(108,'SENAT-AMD-108',13,2,130,'1',1,'a_discuter',true,NULL);
INSERT INTO amendements (id,code_amendement,texte_id,dossier_id,article_id,parent_id,
 parent_doit_etre_racine,
numero,numero_ordre,statut,est_racine,dispositif)
VALUES (201,'SENAT-AMD-201',12,1,121,101,true,'1',1,'a_discuter',false,'Sous-amendement 1'),
(202,'SENAT-AMD-202',12,1,121,101,true,'4',4,'a_discuter',false,'Sous-amendement 4'),
(203,'SENAT-AMD-203',12,1,123,103,true,'5',5,'a_discuter',false,NULL);
"""


EXCLUDED_COLUMNS = {
    "CREATED_AT",
    "UPDATED_AT",
    "IMPORT_ID",
    "SOURCE_HASH",
    "PARENT_DOIT_ETRE_RACINE",
}


def duckdb(sql):
    """Exécute le SQL en mémoire (module python duckdb) ; lignes du dernier résultat."""
    with duckdb_module.connect(":memory:") as con:
        try:
            cursor = con.execute(sql)
        except duckdb_module.Error as error:
            raise AssertionError(str(error)) from error
        if cursor.description is None:
            return []
        names = [c[0] for c in cursor.description]
        return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]


def query(sql, fixture=True):
    return duckdb(compiled_model().read_text() + "\n" + (FIXTURE if fixture else "") + "\n" + sql)


def view_columns(view):
    return [r["column_name"] for r in query(f"DESCRIBE SELECT * FROM {view};")]


class ModelTests(unittest.TestCase):
    def test_compilation_is_current_and_workdir_independent(self):
        result = subprocess.run(
            [str(COMPILER), str(BLOCKS), str(compiled_model()), "--check"],
            cwd=ROOT / "pipeline/tests",
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)

    def test_all_objects_and_existing_controls_are_present(self):
        rows = query(
            """
SELECT (SELECT count(*) FROM duckdb_tables() WHERE NOT internal) AS tables,
       (SELECT count(*) FROM duckdb_types() WHERE logical_type='ENUM' AND NOT internal) AS enums,
       (SELECT count(*) FROM duckdb_functions() WHERE function_type IN ('macro','table_macro')
        AND schema_name='main' AND NOT internal) AS macros,
       (SELECT count(*) FROM duckdb_indexes()) AS indexes,
       (SELECT count(*) FROM controles()) AS controls,
       (SELECT CAST(sum(nb) AS BIGINT) FROM controles() WHERE bloquant) AS anomalies;
""",
            fixture=False,
        )
        self.assertEqual(
            rows, [dict(tables=28, enums=26, macros=31, indexes=1, controls=16, anomalies=0)]
        )

    def test_seven_views_exist(self):
        rows = query("SELECT view_name FROM duckdb_views() WHERE NOT internal ORDER BY view_name;")
        self.assertEqual([r["view_name"] for r in rows], sorted(VIEWS))

    def test_dossier_views_preserve_parents_and_intermediates_in_order(self):
        rows = query("SELECT dossier_id, texte_id FROM v_dossiers_textes;")
        self.assertEqual(
            [(r["DOSSIER_ID"], r["TEXTE_ID"]) for r in rows],
            [(2, 13), (1, 12), (1, 11), (1, 14), (4, 15), (3, None)],
        )
        rows = query("SELECT dossier_id, texte_id, article_id FROM v_dossiers_articles;")
        self.assertEqual(
            [(r["DOSSIER_ID"], r["TEXTE_ID"], r["ARTICLE_ID"]) for r in rows],
            [
                (2, 13, 130),
                (1, 12, 120),
                (1, 12, 124),
                (1, 12, 121),
                (1, 12, 122),
                (1, 12, 123),
                (1, 11, 110),
                (1, 14, None),
                (4, 15, None),
                (3, None, None),
            ],
        )
        rows = query(
            "SELECT dossier_procedure, texte_titre, article_contenu, amendement_dispositif "
            "FROM v_dossiers_amendements WHERE amendement_id=101;"
        )
        self.assertEqual(
            rows,
            [
                dict(
                    DOSSIER_PROCEDURE="loi_ordinaire",
                    TEXTE_TITRE="Premier texte",
                    ARTICLE_CONTENU="Contenu premier",
                    AMENDEMENT_DISPOSITIF="Dispositif 10",
                )
            ],
        )

    def test_all_views_preserve_top_level_parents(self):
        for view, table, key in (
            ("v_dossiers_textes", "dossiers", "dossier_id"),
            ("v_dossiers_articles", "dossiers", "dossier_id"),
            ("v_dossiers_amendements", "dossiers", "dossier_id"),
            ("v_textes_articles", "textes", "texte_id"),
            ("v_textes_amendements", "textes", "texte_id"),
            ("v_articles_amendements", "articles", "article_id"),
        ):
            with self.subTest(view=view):
                rows = query(
                    f"SELECT count(*) AS missing FROM {table} p WHERE NOT EXISTS "
                    f"(SELECT 1 FROM {view} v WHERE v.{key}=p.id);"
                )
                self.assertEqual(rows, [dict(missing=0)])

    def test_amendments_sort_numerically_after_article_places_and_never_skip_articles(self):
        for view in ("v_dossiers_amendements", "v_textes_amendements", "v_articles_amendements"):
            with self.subTest(view=view):
                rows = query(f"SELECT amendement_id FROM {view} WHERE article_id=121;")
                self.assertEqual([r["AMENDEMENT_ID"] for r in rows], [201, 102, 106, 202, 101])
                self.assertEqual(
                    query(f"SELECT count(*) AS n FROM {view} WHERE amendement_id=105;"), [dict(n=0)]
                )
                self.assertEqual(
                    query(f"SELECT amendement_id FROM {view} WHERE article_id=123;"),
                    [dict(AMENDEMENT_ID=203), dict(AMENDEMENT_ID=107)],
                )

    def test_texte_and_article_roots_are_ordered(self):
        rows = query("SELECT texte_id, article_id FROM v_textes_articles;")
        self.assertEqual(
            [(r["TEXTE_ID"], r["ARTICLE_ID"]) for r in rows],
            [
                (12, 120),
                (12, 124),
                (12, 121),
                (12, 122),
                (12, 123),
                (11, 110),
                (14, None),
                (13, 130),
                (15, None),
            ],
        )
        rows = query("SELECT article_id, amendement_id FROM v_articles_amendements;")
        self.assertEqual(
            [(r["ARTICLE_ID"], r["AMENDEMENT_ID"]) for r in rows],
            [
                (110, 104),
                (120, None),
                (124, None),
                (121, 201),
                (121, 102),
                (121, 106),
                (121, 202),
                (121, 101),
                (122, 103),
                (123, 203),
                (123, 107),
                (130, 108),
            ],
        )

    def test_self_view_keeps_roots_without_children_and_distinct_child_target(self):
        rows = query(
            "SELECT amendement_id, sous_amendement_id FROM v_amendements_sous_amendements;"
        )
        self.assertEqual(
            [(r["AMENDEMENT_ID"], r["SOUS_AMENDEMENT_ID"]) for r in rows],
            [
                (108, None),
                (102, None),
                (106, None),
                (101, 201),
                (101, 202),
                (103, 203),
                (107, None),
                (104, None),
                (105, None),
            ],
        )
        rows = query(
            "SELECT article_id, sous_amendement_article_id, amendement_est_racine, "
            "sous_amendement_est_racine FROM v_amendements_sous_amendements "
            "WHERE sous_amendement_id=203;"
        )
        self.assertEqual(
            rows,
            [
                dict(
                    ARTICLE_ID=122,
                    SOUS_AMENDEMENT_ARTICLE_ID=123,
                    AMENDEMENT_EST_RACINE=True,
                    SOUS_AMENDEMENT_EST_RACINE=False,
                )
            ],
        )

    def test_dossier_tie_break_and_rows_without_children_in_amendment_view(self):
        rows = query(
            "SELECT dossier_id, texte_id, article_id, amendement_id FROM v_dossiers_amendements "
            "WHERE dossier_id IN (1,4) AND texte_id IS DISTINCT FROM 11 "
            "AND (texte_id IN (14,15) OR article_id=120);"
        )
        self.assertEqual(
            [(r["DOSSIER_ID"], r["TEXTE_ID"], r["ARTICLE_ID"], r["AMENDEMENT_ID"]) for r in rows],
            [(1, 12, 120, None), (1, 14, None, None), (4, 15, None, None)],
        )
        # Dossiers 1 et 4 ont la même date_depot : l'id départage, 1 avant 4.
        rows = query(
            "SELECT dossier_id FROM v_dossiers_textes WHERE dossier_date_depot=DATE '2025-11-01';"
        )
        self.assertEqual([r["DOSSIER_ID"] for r in rows], [1, 1, 1, 4])
        # Texte 14 : sans article, donc article_id et amendement_id NULL
        # (l'amendement 105 reste absent).
        rows = query(
            "SELECT article_id, amendement_id FROM v_dossiers_amendements WHERE texte_id=14;"
        )
        self.assertEqual(rows, [dict(ARTICLE_ID=None, AMENDEMENT_ID=None)])
        # Emplacement 120 sans amendement : conservé avec amendement_id NULL.
        rows = query(
            "SELECT amendement_id, article_est_emplacement FROM v_dossiers_amendements "
            "WHERE article_id=120;"
        )
        self.assertEqual(rows, [dict(AMENDEMENT_ID=None, ARTICLE_EST_EMPLACEMENT=True)])

    def test_views_expose_every_business_column_of_traversed_levels(self):
        cols = {}
        for r in query(
            "SELECT table_name, column_name FROM information_schema.columns "
            "WHERE table_name IN ('DOSSIERS','TEXTES','ARTICLES','AMENDEMENTS') "
            "ORDER BY table_name, ordinal_position;"
        ):
            if r["column_name"] not in EXCLUDED_COLUMNS:
                cols.setdefault(r["table_name"], []).append(r["column_name"])

        # Colonnes d'ordre renommées dans les vues : ORDRE_<objet>S.
        order_columns = {"ORDRE_DOSSIER", "ORDRE_PLACE", "NUMERO_ORDRE"}

        def level(table, prefix, skip):
            # La colonne propre à l'objet est lue « CODE_<objet> » et « <objet>_PROCEDURE ».
            def name(c):
                if c in order_columns:
                    return f"ORDRE_{prefix}S"
                if c.startswith("CODE_"):
                    return "CODE_" + prefix
                return prefix + "_" + c.removesuffix("_" + singular[table])

            return {name(c) for c in cols[table] if c not in skip}

        context = {"DOSSIER_ID", "TEXTE_ID", "ARTICLE_ID"}
        singular = {
            "DOSSIERS": "DOSSIER",
            "TEXTES": "TEXTE",
            "ARTICLES": "ARTICLE",
            "AMENDEMENTS": "AMENDEMENT",
        }
        hierarchy = {
            "v_dossiers_textes": (("DOSSIERS", "TEXTES"), set()),
            "v_dossiers_articles": (("DOSSIERS", "TEXTES", "ARTICLES"), set()),
            "v_dossiers_amendements": (("DOSSIERS", "TEXTES", "ARTICLES", "AMENDEMENTS"), set()),
            "v_textes_articles": (("TEXTES", "ARTICLES"), {"DOSSIER_ID"}),
            "v_textes_amendements": (("TEXTES", "ARTICLES", "AMENDEMENTS"), {"DOSSIER_ID"}),
            "v_articles_amendements": (("ARTICLES", "AMENDEMENTS"), {"DOSSIER_ID", "TEXTE_ID"}),
        }
        for view, (tables, shared) in hierarchy.items():
            expected = set(shared)
            for table in tables:
                expected |= level(table, singular[table], context)
            with self.subTest(view=view):
                self.assertEqual(set(view_columns(view)), expected)
        expected = (
            level("AMENDEMENTS", "AMENDEMENT", context)
            | {"DOSSIER_ID", "TEXTE_ID", "ARTICLE_ID"}
            | level("AMENDEMENTS", "SOUS_AMENDEMENT", {"DOSSIER_ID", "TEXTE_ID"})
        )
        with self.subTest(view="v_amendements_sous_amendements"):
            self.assertEqual(set(view_columns("v_amendements_sous_amendements")), expected)

    def test_select_star_returns_the_documented_sort_order(self):
        amendement_keys = "ordre_amendements ASC NULLS LAST, amendement_id ASC"
        article_keys = "ordre_articles ASC NULLS LAST, article_id ASC NULLS LAST"
        dossier_keys = (
            "dossier_date_depot ASC NULLS LAST, dossier_id ASC, "
            "ordre_textes ASC, texte_id ASC NULLS LAST"
        )
        texte_keys = "dossier_id ASC, ordre_textes ASC, texte_id ASC"
        keys = {
            "v_dossiers_textes": dossier_keys,
            "v_dossiers_articles": f"{dossier_keys}, {article_keys}",
            "v_dossiers_amendements": f"{dossier_keys}, {article_keys}, {amendement_keys}",
            "v_textes_articles": f"{texte_keys}, {article_keys}",
            "v_textes_amendements": f"{texte_keys}, {article_keys}, {amendement_keys}",
            "v_articles_amendements": (
                f"dossier_id ASC, texte_id ASC, {article_keys}, {amendement_keys}"
            ),
        }
        for view, order in keys.items():
            with self.subTest(view=view):
                self.assertEqual(
                    query(f"SELECT * FROM {view};"),
                    query(f"SELECT * FROM {view} ORDER BY {order};"),
                )
                self.assertGreater(len(query(f"SELECT 1 AS x FROM {view};")), 1)
        # La vue des sous-amendements n'expose pas date_depot du dossier ni ordre_dossier :
        # comparaison des ids avec une requête explicite sur les tables de base.
        view_rows = query(
            "SELECT amendement_id, sous_amendement_id FROM v_amendements_sous_amendements;"
        )
        base_rows = query("""
SELECT p.id AS AMENDEMENT_ID, c.id AS SOUS_AMENDEMENT_ID
FROM amendements p
LEFT JOIN amendements c ON c.parent_id = p.id
LEFT JOIN dossiers d ON d.id = p.dossier_id
LEFT JOIN textes t ON t.id = p.texte_id
LEFT JOIN articles a ON a.id = p.article_id
WHERE p.est_racine
ORDER BY d.date_depot ASC NULLS LAST, d.id ASC, t.ordre_dossier ASC, t.id ASC,
         a.ordre_place ASC NULLS LAST, a.id ASC NULLS LAST,
         p.numero_ordre ASC NULLS LAST, p.id ASC, c.numero_ordre ASC NULLS LAST, c.id ASC;
""")
        self.assertEqual(view_rows, base_rows)

    def test_projection_has_business_then_identifiers_then_orders(self):
        for view in VIEWS:
            with self.subTest(view=view):
                rows = query(f"DESCRIBE SELECT * FROM {view};")
                names = [r["column_name"].lower() for r in rows]
                self.assertEqual(len(names), len(set(names)))
                stages = []
                for name in names:
                    self.assertFalse(
                        any(
                            x in name
                            for x in (
                                "created_at",
                                "updated_at",
                                "import_id",
                                "source_hash",
                                "parent_doit_etre_racine",
                            )
                        )
                    )
                    if re.search(r"^ordre_|_ordre(_ref)?$", name):
                        stages.append(2)
                    elif name.endswith("_id") or name.startswith("code_"):
                        stages.append(1)
                    else:
                        stages.append(0)
                self.assertEqual(stages, sorted(stages))
                self.assertEqual(stages[-1], 2)

    def test_every_autonomous_id_has_its_own_sequence_default(self):
        rows = query(
            "SELECT table_name,column_default FROM information_schema.columns "
            "WHERE column_name='ID' ORDER BY table_name;",
            fixture=False,
        )
        self.assertEqual([r["table_name"] for r in rows], sorted(ID_TABLES))
        for row in rows:
            sequence = f"{row['table_name'].lower()}_id_seq"
            self.assertEqual(row["column_default"], f"nextval('{sequence}')")
        self.assertEqual(
            query("SELECT count(*) AS n FROM duckdb_sequences();", fixture=False), [dict(n=13)]
        )

    def test_sequence_defaults_increment_and_work_through_foreign_keys(self):
        inserts = """
INSERT INTO imports(source_name,jeu_de_donnees,statut) SELECT 'senat','test-'||n,'en_cours' FROM
 range(1,3)t(n);
INSERT INTO periodes_legislatives(chambre,period_type,numero,libelle,date_debut,date_fin)
 SELECT 'senat','session_senat',2024+n,'Session '||n,make_date(2024+n::INTEGER,10,1),
 make_date(2025+n::INTEGER,9,30) FROM range(1,3)t(n);
INSERT INTO personnes(slug,nom,prenom) SELECT 'test-'||n,'Test','Personne' FROM range(1,3)t(n);
INSERT INTO organes(code_organe,organe_type,chambre,nom) SELECT 'ORG-'||n,'SENAT',
 'senat','Organe '||n FROM range(1,3)t(n);
INSERT INTO circonscriptions(code,departement,libelle) SELECT 'C-'||n,'75','Circonscription '||n
 FROM range(1,3)t(n);
INSERT INTO mandats(personne_id,organe_id,organe_type,qualite,date_debut)
 SELECT 1,1,'SENAT','membre',DATE '2025-10-01' FROM range(1,3);
INSERT INTO dossiers(code_dossier,titre,statut) SELECT 'SENAT-D-'||n,'Dossier '||n,'en_cours'
 FROM range(1,
 3)t(n);
INSERT INTO textes(code_texte,dossier_id,periode_legislative_id,chambre,nature,ordre_dossier)
 SELECT 'SENAT-TXT-'||n,1,1,'senat','proposition',n FROM range(1,3)t(n);
INSERT INTO articles(texte_id,ordre,ordre_place,est_emplacement,numero,libelle)
 SELECT 1,n,10*n,false,n::VARCHAR,'Article '||n FROM range(1,3)t(n);
INSERT INTO amendements(code_amendement,texte_id,dossier_id,article_id,numero,numero_ordre,
 statut,est_racine)
 SELECT 'SENAT-AMD-'||n,1,1,1,n::VARCHAR,n,'a_discuter',true FROM range(1,3)t(n);
INSERT INTO reunions(code_reunion,organe_id,reunion_type,statut,debut)
 SELECT 'R-'||n,1,'seance','confirme',TIMESTAMPTZ '2025-11-01 10:00:00+00' FROM range(1,3)t(n);
INSERT INTO scrutins(code_scrutin,periode_legislative_id,chambre,numero,date_scrutin,type_vote,
 objet_vote,
 titre,
 denouement,nb_votants,nb_pour,nb_contre,nb_abstention)
 SELECT 'SENAT-SCR-2025-'||n,1,'senat',n,DATE '2025-11-01','ordinaire','ensemble','Vote '||n,
 'adopte',1,1,0,0 FROM range(1,3)t(n);
INSERT INTO interventions(code_intervention,reunion_id,ordre,intervention_type,
 orateur_libelle,contenu)
 SELECT 'I-'||n,1,n,'intervention','Orateur test','Contenu test' FROM range(1,3)t(n);
"""
        select = " UNION ALL ".join(
            f"SELECT '{table}' AS table_name,min(id) AS premier,max(id) AS dernier,"
            f"count(*) AS nb FROM {table}"
            for table in ID_TABLES
        )
        rows = query(inserts + select + ";", fixture=False)
        self.assertEqual(rows, [dict(table_name=t, premier=1, dernier=2, nb=2) for t in ID_TABLES])

    def test_champs_canutes_nullables(self):
        """Avancement du dossier et alinéas : NULL accepté (clair), valeurs relues."""
        rows = query("""
            UPDATE dossiers SET etape_code = 'AN1-DEPOT', etape_libelle = 'Dépôt',
              derniere_decision = 'Adopté', date_dernier_acte = DATE '2025-11-02',
              date_prochain_acte = DATE '2025-12-01' WHERE id = 3;
            INSERT INTO articles (id, texte_id, ordre, ordre_place, est_emplacement, numero,
              libelle, alineas) VALUES (999, 14, 1, 10, false, '1', 'Article 1', ['a', 'b']);
            SELECT d.etape_code, d.commission_fond_id, d.date_prochain_acte::VARCHAR AS prochain,
              (SELECT alineas FROM articles WHERE id = 999) AS alineas,
              (SELECT alineas FROM articles WHERE id = 121) AS vide
            FROM dossiers d WHERE d.id = 3;
        """)
        self.assertEqual(
            rows,
            [{"ETAPE_CODE": "AN1-DEPOT", "COMMISSION_FOND_ID": None, "prochain": "2025-12-01",
              "alineas": ["a", "b"], "vide": None}],
        )  # fmt: skip

    def test_champs_canutes_refuses(self):
        """Commission inconnue, ou alinéas sur un emplacement : refusés."""
        for sql in (
            "INSERT INTO dossiers (code_dossier, titre, statut, commission_fond_id) "
            "VALUES ('SENAT-x', 'x', 'en_cours', 404);",
            "INSERT INTO articles (texte_id, ordre_place, est_emplacement, libelle, alineas) "
            "VALUES (14, 0, true, 'Titre', ['a']);",
        ):
            with self.subTest(sql=sql), self.assertRaisesRegex(AssertionError, "Constraint Error"):
                query(sql)


@unittest.skipUnless(SNAPSHOT.exists(), "Base d'analyse locale absente")
class SnapshotTests(unittest.TestCase):
    def test_views_on_read_only_snapshot_preserve_parents_and_measure_unlinked_amendments(self):
        db = str(SNAPSHOT).replace("'", "''")
        setup = f"ATTACH '{db}' AS snapshot (READ_ONLY);\n"
        setup += "\n".join(
            f"CREATE TEMP VIEW {table} AS SELECT * FROM snapshot.main.{table};"
            for table in ("dossiers", "textes", "articles", "amendements")
        )
        setup += "\n" + (BLOCKS / "60_vues_legislatif.sql").read_text()
        sql = """
SELECT (SELECT count(*) FROM amendements WHERE article_id IS NULL) AS unlinked,
       (SELECT count(*) FROM amendements WHERE article_id IS NOT NULL) AS linked,
       (SELECT count(DISTINCT amendement_id) FROM v_dossiers_amendements) AS in_dossier_view,
       (SELECT count(DISTINCT amendement_id) FROM v_textes_amendements) AS in_texte_view,
       (SELECT count(DISTINCT amendement_id) FROM v_articles_amendements) AS in_article_view,
       (SELECT count(*) FROM dossiers d WHERE NOT EXISTS
         (SELECT 1 FROM v_dossiers_amendements v WHERE v.dossier_id=d.id)) AS missing_dossiers,
       (SELECT count(*) FROM textes t WHERE NOT EXISTS
         (SELECT 1 FROM v_textes_amendements v WHERE v.texte_id=t.id)) AS missing_textes,
       (SELECT count(*) FROM articles a WHERE NOT EXISTS
         (SELECT 1 FROM v_articles_amendements v WHERE v.article_id=a.id)) AS missing_articles,
       (SELECT count(DISTINCT amendement_id) FROM v_amendements_sous_amendements) AS roots_in_view,
       (SELECT count(*) FROM amendements WHERE est_racine) AS roots,
       (SELECT count(DISTINCT sous_amendement_id) FROM v_amendements_sous_amendements) AS
 children_in_view,
       (SELECT count(*) FROM amendements WHERE NOT est_racine) AS children;
"""
        row = duckdb(setup + sql)[0]
        for key in ("IN_DOSSIER_VIEW", "IN_TEXTE_VIEW", "IN_ARTICLE_VIEW"):
            self.assertEqual(row[key], row["LINKED"])
        self.assertEqual(row["MISSING_DOSSIERS"], 0)
        self.assertEqual(row["MISSING_TEXTES"], 0)
        self.assertEqual(row["MISSING_ARTICLES"], 0)
        self.assertEqual(row["ROOTS_IN_VIEW"], row["ROOTS"])
        self.assertEqual(row["CHILDREN_IN_VIEW"], row["CHILDREN"])
        self.assertEqual(row["UNLINKED"], 223601)


if __name__ == "__main__":
    unittest.main()
