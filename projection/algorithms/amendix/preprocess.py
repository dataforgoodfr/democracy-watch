"""Extrait le texte des dispositifs HTML et normalise la typographie des textes comparés."""

import html
import re
from html.parser import HTMLParser
from unicodedata import normalize

CHARACTERS = str.maketrans(
    {
        "\u00a0": " ",
        "\u2009": " ",
        "\u202f": " ",
        "\u2010": "-",
        "\u2011": "-",
        "\u2019": "'",
        "\u2018": "'",
        "\u02bc": "'",
        "\u201c": "«",
        "\u201d": "»",
        "\u00ad": "",
        "\u200b": "",
        "\x81": "",
        "\x8d": "",
        "\x90": "",
    }
)


def normalize_text(text: str) -> str:
    """Forme commune des textes que le moteur compare.

    Accents composés (NFC), espaces insécables en espaces, traits d'union en ``-``,
    apostrophes en ``'``, guillemets anglais en chevrons, invisibles retirés. Le même
    traitement pour l'amendement et pour le texte qu'il modifie : une citation se
    retrouve alors à l'identique dans l'article.
    """
    return normalize("NFC", text).translate(CHARACTERS)


class _AmendmentHTMLParser(HTMLParser):
    """Extrait le texte en conservant les frontières des alinéas."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"p", "div", "br"}:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"p", "div"}:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def preprocess(dispositif: str) -> str:
    """Décode le HTML du dispositif, puis le normalise (`normalize_text`).

    Les guillemets droits par paire deviennent des chevrons : la grammaire ne
    reconnaît une citation qu'entre « ». Le résultat est du texte brut, avec un
    alinéa par ligne.
    """
    parser = _AmendmentHTMLParser()
    parser.feed(dispositif)
    parser.close()
    text = "".join(parser.parts)
    # Certains dispositifs contiennent des entités HTML échappées deux fois.
    while True:
        decoded = html.unescape(text)
        if decoded == text:
            break
        text = decoded

    text = normalize_text(text)
    text = re.sub(r'"([^"\n]+)"', r"«\1»", text)
    return "\n".join(line.strip() for line in text.splitlines() if line.strip())
