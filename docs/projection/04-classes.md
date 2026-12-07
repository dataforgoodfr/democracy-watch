# 4. Les données

[← L'application](03-application.md) · [Sommaire](README.md)

## Une instruction

Toutes les formules se ramènent à une seule forme, `Instruction` :

| Champ | Question | Exemple |
|---|---|---|
| `alineas` | Quels alinéas ? | `(2,)` |
| `sentence` | Quelle phrase ? | `-1` pour la dernière |
| `anchor` | Près de quels mots ? | `"deux"` |
| `rank` | Quelle occurrence ? | `2` pour la seconde |
| `side` | Où, par rapport à ces mots ? | `"at"` |
| `new` | Quoi mettre ? | `"trois"` |

`side` prend l'une de ces valeurs :

| Valeur | Sens |
|---|---|
| `at` | à la place |
| `before`, `after` | juste avant, juste après |
| `start`, `end` | au début, à la fin |
| `tail` | tout ce qui suit les mots cités |

`new` est un texte pour des mots, une liste (`tuple`) pour des alinéas. Vide, il supprime.

## Un exemple

« À l'alinéa 2, substituer au mot : « deux », le mot : « trois ». » donne :

```python
Instruction(alineas=(2,), sentence=None, anchor="deux", rank=None, side="at", new="trois")
```

## Un article en cours de modification

C'est une liste de cases, une par alinéa d'origine :

```python
[ajouts_avant, texte_actuel, ajouts_apres]  # texte_actuel vaut None s'il est supprimé
```
