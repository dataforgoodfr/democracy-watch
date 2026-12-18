"""Conversions entre les formats de l'évaluation et ceux de leximpact-legi-ui.

Côté évaluation : un article est une liste d'alinéas en texte brut (CorpusArticle), un amendement
un dictionnaire aux champs de tricoteuses.Amendement. Côté leximpact : un article est du HTML, un
amendement l'entrée de `parseAmendment` (Tisseuse), et la projection rend du HTML surligné
(texte barré, texte ajouté), fait pour afficher un seul amendement.
"""

import dataclasses
import html
import re
from html.parser import HTMLParser

from projection.algorithms.leximpact.amendements import TargetPosition
from projection.algorithms.leximpact.tracked_lines import TrackedLine

# leximpact refuse un HTML vide : un article supprimé est envoyé comme un alinéa vide.
EMPTY_ARTICLE_HTML = "<p></p>"

# Classes CSS posées par leximpact (src/lib/pjl/amendment_projection.ts).
DELETION_CLASS = "pjl-amendment-deletion"
DELETED_ARTICLE_CLASS = "pjl-amendment-deleted-article"
CREATED_ARTICLE_CLASS = "pjl-amendment-created-article"
# Les balises qui forment une ligne.
BLOCK_TAGS = {"p", "li", "div"}


# --- Envoyer à leximpact --------------------------------------------------------------------


def build_tisseuse_input(amendement: dict, position: TargetPosition, label: str) -> dict:
    """L'entrée de `parseAmendment` (ParseAmendmentInput de Tisseuse), remplie comme legi-flat-db
    (refresh_amendements.sql) la remplit depuis le JSON de l'Assemblée."""
    alinea_label = amendement.get("alinea")  # « Alinéa 2 »
    alinea_number = None
    if alinea_label:
        digits = re.search(r"\d+", alinea_label)
        if digits is not None:
            alinea_number = int(digits[0])
    return {
        "sourceFormat": "assemblee-amendement",
        "amendmentId": amendement["uid"],
        "amendmentNumber": amendement.get("numero"),
        "targetArticleLabel": label,
        "targetPosition": position,
        "targetAlinea": alinea_number,
        "targetAlineaLabel": alinea_label,
        "dispositifHtml": amendement.get("dispositif"),
    }


def convert_tracked_lines_to_html(tracked_lines: list[TrackedLine]) -> str:
    """L'article en HTML, numéroté comme le texte d'entrée : leximpact compte l'alinéa n au
    n-ième <p>. Un alinéa d'entrée reste donc un <p>, même vide s'il a été supprimé ; une ligne
    insérée devient un <div>, que leximpact trouve par son texte mais ne compte pas."""
    parts = []
    for tracked_line in tracked_lines:
        if tracked_line.input_alinea is None:
            tag = "div"
        else:
            tag = "p"
        if tracked_line.text is None:
            text = ""
        else:
            text = tracked_line.text
        parts.append(f"<{tag}>{html.escape(text)}</{tag}>")
    return "".join(parts)


# --- Relire leximpact -----------------------------------------------------------------------


@dataclasses.dataclass
class ProjectionResult:
    """Le texte final lu dans le HTML surligné renvoyé par leximpact."""

    lignes: list[str]
    supprime: bool = False  # l'amendement supprime l'article
    created: list[list[str]] = dataclasses.field(default_factory=list)  # articles créés


class _ProjectionHtmlReader(HTMLParser):
    """Lit le HTML surligné de leximpact : retire le texte barré, garde le texte ajouté, et fait
    une ligne par bloc (<p>, <li>, <div>). Les articles créés ou supprimés sont repérés à leur
    classe CSS."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.result = ProjectionResult(lignes=[])
        self.open_tags: list[tuple[str, set[str]]] = []  # balises ouvertes et leurs classes
        self.pending_text: list[str] = []  # le texte du bloc en cours

    def is_inside(self, tag_or_class: str) -> bool:
        """Vrai si une des balises ouvertes est cette balise ou porte cette classe."""
        for tag, classes in self.open_tags:
            if tag == tag_or_class or tag_or_class in classes:
                return True
        return False

    def handle_starttag(self, tag, attrs):
        if tag in BLOCK_TAGS:
            self.flush_pending_text()
        classes: set[str] = set()
        class_attribute = dict(attrs).get("class")
        if class_attribute:
            classes = set(class_attribute.split())
        if DELETED_ARTICLE_CLASS in classes:
            self.result.supprime = True
        self.open_tags.append((tag, classes))

    def handle_endtag(self, tag):
        if tag in BLOCK_TAGS:
            self.flush_pending_text()
        open_tag_names = [name for name, _classes in self.open_tags]
        if tag not in open_tag_names:
            return  # balise fermante sans ouvrante : ignorée
        # Ferme cette balise, et celles restées ouvertes à l'intérieur (HTML mal fermé).
        while True:
            closed_tag, _classes = self.open_tags.pop()
            if closed_tag == tag:
                break

    def handle_data(self, data):
        if self.is_inside(DELETION_CLASS):
            return  # texte barré
        if self.is_inside(DELETED_ARTICLE_CLASS):
            return  # mention « article supprimé »
        if self.is_inside("style"):
            return  # CSS
        self.pending_text.append(data)

    def flush_pending_text(self):
        """Termine le bloc en cours : son texte donne une ligne par retour à la ligne, aux espaces
        normalisés, sans les lignes vides."""
        text = "".join(self.pending_text)
        self.pending_text = []
        lignes = []
        for raw_ligne in text.split("\n"):
            ligne = " ".join(raw_ligne.split())
            if ligne:
                lignes.append(ligne)
        if not lignes:
            return
        if self.is_inside(CREATED_ARTICLE_CLASS):
            self.result.created.append(lignes)
        else:
            self.result.lignes.extend(lignes)

    def close(self):
        """Termine la lecture, avec le texte qui suit le dernier bloc."""
        super().close()
        self.flush_pending_text()


def read_projection(projected_html: str) -> ProjectionResult:
    """Le texte final d'un article, lu dans le HTML surligné renvoyé par leximpact."""
    reader = _ProjectionHtmlReader()
    reader.feed(projected_html)
    reader.close()
    return reader.result
