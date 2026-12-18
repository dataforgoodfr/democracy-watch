"""Le texte en cours d'amendement, sans Node : le pont est remplacé par une fausse fonction
apply."""

from projection.algorithms.leximpact.amended_text import AmendedText

DEL = '<span class="pjl-amendment-deletion">'
CREATED = '<div class="pjl-amendment-created-article">'
DELETED = '<div class="pjl-amendment-deleted-article">Supprimé.</div>'


def amendement(uid, article_vise):
    return {"uid": uid, "article_vise": article_vise, "sort": "Adopté", "dispositif": "<p>…</p>"}


def projected(html):
    """Une réponse du pont pour un amendement projeté."""
    return {"status": "projected", "html": html}


def apply_all(entree, amendements, apply):
    """Applique les amendements dans l'ordre donné et renvoie le texte obtenu."""
    text = AmendedText(entree, apply)
    for one_amendement in amendements:
        text.apply_amendement(one_amendement)
    return text.to_corpus()


def test_to_corpus_does_not_modify():
    """to_corpus lit le texte sans le modifier : deux appels donnent le même résultat."""
    entree = [{"numero": "1", "lignes": ["A."], "supprime": False}]
    text = AmendedText(entree, lambda html, input_: projected("<p>B.</p>"))
    text.apply_amendement(amendement("AM1", "ART. 1"))
    assert text.to_corpus() == text.to_corpus()
    assert text.to_corpus() == [{"numero": "1", "lignes": ["B."], "supprime": False}]
    assert entree[0]["lignes"] == ["A."]  # l'entrée n'est pas modifiée


def test_ignores_what_it_cannot_apply():
    """Un amendement hors du texte, sur le titre, ou que leximpact ne projette pas, ne change
    rien."""
    entree = [{"numero": "1", "lignes": ["A."], "supprime": False}]

    def apply(html, input_):
        return {"status": "not_projectable", "html": html, "reason": "Texte cible introuvable."}

    amendements = [amendement("AM1", "ART. 9"), amendement("AM2", "TITRE")]
    amendements.append(amendement("AM3", "ART. 1"))
    assert apply_all(entree, amendements, apply) == entree


def test_keeps_input_numbering():
    """Après une insertion et une suppression, l'alinéa 3 de l'entrée reste le 3e <p>."""
    entree = [{"numero": "1", "lignes": ["A.", "B.", "C."], "supprime": False}]
    sent = []

    def apply(html, input_):
        sent.append(html)
        return {
            "AM1": projected("<p>A.</p><p>Inséré.</p><p>B.</p><p>C.</p>"),
            "AM2": projected(f"<p>A.</p><p>Inséré.</p><p>{DEL}B.</span></p><p>C.</p>"),
            "AM3": projected("<p>A.</p><p>Inséré.</p><p>C modifié.</p>"),
        }[input_["amendmentId"]]

    amendements = [amendement(f"AM{i}", "ART. 1") for i in (1, 2, 3)]
    articles = apply_all(entree, amendements, apply)
    assert sent[1] == "<p>A.</p><div>Inséré.</div><p>B.</p><p>C.</p>"
    assert sent[2] == "<p>A.</p><div>Inséré.</div><p></p><p>C.</p>"
    assert articles[0]["lignes"] == ["A.", "Inséré.", "C modifié."]


def test_deleted_in_input():
    """Un article supprimé en entrée est envoyé vide : il peut être rétabli, ou servir d'ancre."""
    entree = [{"numero": "1", "lignes": [], "supprime": True}]
    sent = []

    def apply(html, input_):
        sent.append(html)
        return {
            "AM1": projected(f"{html}{CREATED}Nouveau.</div>"),
            "AM2": projected('<div class="pjl-amendment-rewrite">Rétabli.</div>'),
        }[input_["amendmentId"]]

    amendements = [amendement("AM1", "APRÈS ART. 1"), amendement("AM2", "ART. 1")]
    articles = apply_all(entree, amendements, apply)
    assert sent == ["<p></p>", "<p></p>"]
    assert articles == [
        {"numero": "1", "lignes": ["Rétabli."], "supprime": False},
        {"numero": None, "lignes": ["Nouveau."]},
    ]


def test_deleted_by_amendement():
    """Supprimé par un amendement, l'article n'est plus amendé (les amendements suivants sont
    tombés) ; il reste une ancre pour un article additionnel."""
    entree = [{"numero": "1", "lignes": ["A."], "supprime": False}]
    sent = []

    def apply(html, input_):
        sent.append(input_["amendmentId"])
        return {
            "SUPPR": projected(f"{DELETED}{DEL}{html}</span>"),
            "APRES": projected(f"{html}{CREATED}Nouveau.</div>"),
        }[input_["amendmentId"]]

    amendements = [
        amendement("SUPPR", "ART. 1"),
        amendement("REDIGER", "ART. 1"),
        amendement("APRES", "APRÈS ART. 1"),
    ]
    articles = apply_all(entree, amendements, apply)
    assert sent == ["SUPPR", "APRES"]
    assert articles == [
        {"numero": "1", "lignes": [], "supprime": True},
        {"numero": None, "lignes": ["Nouveau."]},
    ]


def test_created_articles_keep_order():
    """Plusieurs articles additionnels au même endroit restent dans l'ordre d'application."""
    entree = [
        {"numero": "1", "lignes": ["A."], "supprime": False},
        {"numero": "2", "lignes": ["B."], "supprime": False},
    ]

    def apply(html, input_):
        uid = input_["amendmentId"]
        if input_["targetPosition"] == "before_article":
            return projected(f"{CREATED}{uid}.</div>{html}")
        return projected(f"{html}{CREATED}{uid}.</div>")

    amendements = [
        amendement("APRES1", "APRÈS ART. 1"),
        amendement("APRES2", "APRÈS ART. 1"),
        amendement("AVANT1", "AVANT ART. 2"),
        amendement("AVANT2", "AVANT ART. 2"),
    ]
    articles = apply_all(entree, amendements, apply)
    assert [a["lignes"][0] for a in articles] == [
        "A.",
        "APRES1.",
        "APRES2.",
        "AVANT1.",
        "AVANT2.",
        "B.",
    ]
