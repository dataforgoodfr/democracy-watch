# 3. L'application

[← La lecture](02-lecture.md) · [Sommaire](README.md) · [Les données →](04-classes.md)

Code : [`actions/`](../../projection/algorithms/engine/actions/__init__.py) et
[`writing.py`](../../projection/algorithms/engine/writing.py).

## Garder les bons numéros

Les amendements citent les alinéas du texte **de départ**. Chaque ligne garde donc le numéro de
l'alinéa d'origine auquel elle se rattache (`slot`).

```mermaid
flowchart LR
    subgraph C["Autour de l'alinéa 2"]
        direction TB
        B["ajouts avant"] ~~~ T["texte actuel"] ~~~ A["ajouts après"]
    end
```

Insérer ou supprimer ne change aucun numéro. « L'alinéa 3 » reste l'alinéa 3.

## Ce qu'on ne peut plus modifier

- un alinéa supprimé ou réécrit en entier ;
- un alinéa ajouté par un amendement ;
- un article supprimé ou réécrit en entier.

Un amendement qui essaie est laissé de côté. En revanche, on peut encore insérer à côté d'un alinéa
supprimé, et rétablir un article supprimé à une lecture précédente.

## Retrouver les mots cités

- Les mots cités doivent apparaître **une seule fois**, sauf si l'amendement précise l'occurrence.
- Le moteur cherche des mots entiers : « mo » ne correspond pas à « mois ».
- Les différences d'apostrophes et d'espaces insécables sont ignorées.
- Rien d'autre n'est toléré, pas même une faute de frappe.

## Soigner la typographie

Après une modification, le moteur :

- ajuste les espaces et la ponctuation, pour éviter « ; ; » ;
- insère après la numérotation (« 1° », « a) ») et à l'intérieur des guillemets ;
- retire la majuscule de « Le », « La », « Ces »… quand on ajoute « En principe, » devant.

Cette dernière règle peut se tromper sur un nom propre comme « La Réunion ».
