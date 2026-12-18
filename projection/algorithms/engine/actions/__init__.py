"""Les modifications élémentaires, une classe par verbe et par granularité. Chacune réalise le
port `Action`.

| Granularité | Remplacer | Supprimer | Insérer |
|---|---|---|---|
| mots | `ReplaceWords` | `DeleteWords` | `InsertWords` |
| fin d'un passage | `RewriteTail` | `DeleteTail` | |
| alinéas | `RewriteLines` | `DeleteLines` | `InsertLines` |
| article | `RewriteArticle` | `DeleteArticle` | |
"""

from projection.algorithms.engine.actions.lines import (
    DeleteArticle,
    DeleteLines,
    InsertLines,
    RewriteArticle,
    RewriteLines,
)
from projection.algorithms.engine.actions.words import (
    DeleteTail,
    DeleteWords,
    InsertWords,
    ReplaceWords,
    RewriteTail,
    WordAction,
)

__all__ = [
    "DeleteArticle",
    "DeleteLines",
    "DeleteTail",
    "DeleteWords",
    "InsertLines",
    "InsertWords",
    "ReplaceWords",
    "RewriteArticle",
    "RewriteLines",
    "RewriteTail",
    "WordAction",
]
