# AGENTS.md - `projection/engine`

Complète le `AGENTS.md` racine. Le moteur lit les amendements, en tire des actions dont il garde l'origine, et les projette sur le texte
qu'ils modifient : `usecases.project(text, amendments)`.

## Architecture : hexagonale légère

Un cœur pur, et une seule règle : **les dépendances vont vers le cœur**. Pas de ports formels
(`Protocol`/ABC) : les types du `domain` jouent ce rôle.

| Couche      | Rôle                                                                             | Peut importer                  |
| ----------- | -------------------------------------------------------------------------------- | ------------------------------ |
| `domain/`   | Types et règles métier (`Patch`, `Operation`, `Amendment`…). Pur, sans I/O.      | stdlib                         |
| `actions/`  | Opérations enfichables : chacune se traduit en `Patch` (`Operation.plan`).       | `domain`                       |
| `reading/`  | Texte d'un dispositif → opérations (grammaire Lark). Seul `read` est public.     | `domain`, `actions`, `lark`    |
| `usecases/` | Orchestration pure : `project`.                                                  | `domain`, `actions`, `reading` |

Interdits (vérifiés par `tests/test_architecture.py`) :

- `domain`, `actions` : ni `lark`, ni `datasources`, ni `usecases`/`reading` (selon la couche).
- `reading`, `usecases` : pas `datasources` ; `usecases` : pas `lark`.
- Le moteur ne connaît aucune source (Tricoteuses…) ni ses champs.

## Règles

- **Cœur pur** : mêmes entrées, même sortie, aucun I/O (réseau, base, fichier, horloge).
- **Entrées** : l'appelant construit les types de `domain/documents.py`
  (voir `projection/algorithms/engine`).
- **Nouvelle opération** : une classe dans `actions/` + la règle de grammaire dans `reading/`.
- **Un patch n'a de sens que contre sa base** : pour changer de base, on réévalue l'opération,
  on ne décale jamais des positions.
- **Exact ou absent** : une instruction refusée ou en conflit refuse tout l'amendement
  (`Refusal`/`Reason`), jamais de résultat approximatif. Seule nuance : l'ancre est cherchée
  exactement, puis par les paliers de `domain/tolerance.py` (typographie, coquille), à condition
  qu'un palier désigne un seul endroit ; il est tracé (`Instruction.tolerance`). Les paliers peuvent confondre deux mots proches (« mairie »/« maire »,
  « peut être »/« peut-être ») : d'où la trace, à relire en premier. Jamais de repli sur une position ni de choix entre candidats.
- **Nouvelle couche ou nouvel import interdit** : mettre à jour `FORBIDDEN` dans
  `tests/test_architecture.py` dans le même diff.
- Tests dans `tests/`, un fichier par module ; le test d'architecture doit toujours passer.
