"""Algorithmes de projection comparés aux textes officiels par l'évaluation.

- base.py : Algorithm, la classe dont hérite chaque algorithme ;
- un module par algorithme. Les algorithmes lancés par défaut sont ceux importés ici.

Un algorithme tient dans un fichier (identity.py) ou dans un dossier à son nom, avec tout ce qui
lui appartient : code et données. Son empreinte couvre ce fichier ou ce dossier, plus le code
commun : la CI ne le relance que si l'un d'eux change. Du code qu'il importerait d'ailleurs n'est
pas suivi. Le code partagé entre algorithmes va donc dans commun/, qui relance tous les algorithmes
quand il change.
"""

from projection.algorithms.base import Algorithm, all_algorithms
from projection.algorithms.identity import Identity

__all__ = ["Algorithm", "Identity", "all_algorithms"]
