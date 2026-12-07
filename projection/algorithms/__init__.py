"""Algorithmes de projection comparés aux textes officiels par l'évaluation.

- base.py : Algorithm, la classe dont hérite chaque algorithme ;
- un dossier par algorithme, à son nom, avec tout ce qui lui appartient (code, données, tests).
  Les algorithmes lancés par défaut sont ceux importés ici.
"""

from projection.algorithms.base import Algorithm, all_algorithms
from projection.algorithms.engine import Engine
from projection.algorithms.identity import Identity

# L'algorithme de prod : le score à battre.
PRODUCTION = "identity"

__all__ = ["PRODUCTION", "Algorithm", "Engine", "Identity", "all_algorithms"]
