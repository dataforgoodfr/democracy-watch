"""Conversions vers et depuis leximpact. Les HTML lus sont des rendus réels de
projectAmendmentOnPjlArticle sur l'article ARTICLE (attributs style abrégés)."""

from projection.algorithms.leximpact.adapter import (
    build_tisseuse_input,
    convert_tracked_lines_to_html,
    read_projection,
)
from projection.algorithms.leximpact.amendements import TargetPosition
from projection.algorithms.leximpact.tracked_lines import TrackedLine

ARTICLE = (
    "<p>Les organismes contrôlent la fraude.</p><p>Deuxième alinéa.</p><p>Troisième alinéa.</p>"
)
DEL = '<span class="pjl-amendment-deletion rounded-md px-0.5" style="color: #991b1b">'
INS = '<span class="pjl-amendment-insertion rounded-md px-0.5" style="color: #166534">'


def amendement(uid, sort="Adopté", **fields):
    return {"uid": uid, "sort": sort, **fields}


def test_build_tisseuse_input():
    data = amendement("AM1", numero="CE4", alinea="Alinéa 2", dispositif="<p>Supprimer.</p>")
    assert build_tisseuse_input(data, TargetPosition.ON_ARTICLE, "ART. 3") == {
        "sourceFormat": "assemblee-amendement",
        "amendmentId": "AM1",
        "amendmentNumber": "CE4",
        "targetArticleLabel": "ART. 3",
        "targetPosition": "on_article",
        "targetAlinea": 2,
        "targetAlineaLabel": "Alinéa 2",
        "dispositifHtml": "<p>Supprimer.</p>",
    }
    no_alinea = build_tisseuse_input(amendement("AM2"), TargetPosition.ON_ARTICLE, "ART. 3")
    assert no_alinea["targetAlinea"] is None


def test_convert_tracked_lines_to_html():
    # alinéa d'entrée → <p> (vide s'il est supprimé), ligne insérée → <div>, non comptée
    tracked_lines = [
        TrackedLine(1, "Un."),
        TrackedLine(None, "Inséré & ajouté."),
        TrackedLine(2, None),
        TrackedLine(3, "Trois."),
    ]
    expected = "<p>Un.</p><div>Inséré &amp; ajouté.</div><p></p><p>Trois.</p>"
    assert convert_tracked_lines_to_html(tracked_lines) == expected


def test_read_replace_and_insert():
    projection = read_projection(
        f"<p>Les {DEL}organismes</span> {INS}administrations</span> contrôlent la fraude.</p>"
        f"<p>Deuxième {INS}et dernier</span> alinéa.</p>"
    )
    assert projection.lignes == [
        "Les administrations contrôlent la fraude.",
        "Deuxième et dernier alinéa.",
    ]
    assert not projection.supprime
    assert projection.created == []


def test_read_deleted_alinea():
    html = f"<p>Les organismes contrôlent la fraude.</p><p>{DEL}Deuxième alinéa.</span></p>"
    assert read_projection(html).lignes == ["Les organismes contrôlent la fraude."]


def test_read_rewritten_article():
    html = '<div class="pjl-amendment-rewrite" style="color: #166534">I. - Premier alinéa.</div>'
    assert read_projection(html).lignes == ["I. - Premier alinéa."]


def test_read_deleted_article():
    projection = read_projection(
        '<div class="pjl-amendment-deleted-article" style="font-weight: 700;">'
        f"Article supprimé par l’amendement sélectionné.</div>{DEL}{ARTICLE}</span>"
    )
    assert projection.supprime
    assert projection.lignes == []


def test_read_created_article():
    projection = read_projection(
        f'{ARTICLE}<div class="pjl-amendment-created-article" style="color: #166534">'
        "L'État remet un rapport.</div>"
    )
    assert len(projection.lignes) == 3
    assert projection.created == [["L'État remet un rapport."]]


def test_read_text_after_last_block():
    assert read_projection("<p>Un.</p>Deux.").lignes == ["Un.", "Deux."]


def test_read_ignores_style():
    html = "<style>.x::before { content: 'a' }</style><p>Texte.</p>"
    assert read_projection(html).lignes == ["Texte."]
