# 2. La lecture

[← L'algorithme](01-algorithme.md) · [Sommaire](README.md) · [L'application →](03-application.md)

Code : [`reading.py`](../../projection/algorithms/engine/reading.py).

```mermaid
flowchart LR
    H(["Dispositif HTML"]) --> L["Une ligne<br/>par paragraphe"]
    L --> U["Découpage en<br/>instructions"]
    U --> I(["Une Instruction,<br/>ou rien"])
```

Une formule doit être reconnue **en entier**. Un mot de trop, et elle est refusée.

## Ce qui est compris

**Des mots**

- Substituer au mot : « a » le mot : « b ».
- Après le mot : « a », insérer le mot : « b ».
- Supprimer les mots : « a ».
- Après le mot : « a », rédiger ainsi la fin de l'alinéa 2 : « b ».
- Après le mot : « a », supprimer la fin de l'alinéa 2.
- Au début de l'alinéa 2, insérer les mots : « a ».
- Compléter l'alinéa 2 par les mots : « a ».

**Des phrases**

- Supprimer la dernière phrase de l'alinéa 2.
- Rédiger ainsi la première phrase de l'alinéa 2 : « a »
- Compléter l'alinéa 2 par une phrase ainsi rédigée : « a »

**Des alinéas ou l'article**

- Après l'alinéa 2, insérer l'alinéa suivant :
- Rédiger ainsi l'alinéa 2 :
- Substituer aux alinéas 2 à 4 les deux alinéas suivants :
- Compléter cet article par l'alinéa suivant :
- Supprimer l'alinéa 2.
- Supprimer cet article.

Quand la formule finit par « : », les nouveaux alinéas suivent, un par paragraphe, chacun ouvert
par un guillemet.

## Désigner l'endroit

| On écrit | On vise |
|---|---|
| l'alinéa 4, le troisième alinéa | un alinéa |
| le dernier alinéa, l'avant-dernier alinéa | un alinéa, compté depuis la fin |
| les alinéas 3 à 5, les alinéas 2 et 7 | plusieurs alinéas |
| la première phrase | une phrase |
| la seconde occurrence du mot | le bon mot, s'il apparaît plusieurs fois |
| cet article | tout l'article |

## Plusieurs instructions

Un amendement peut en contenir plusieurs, souvent numérotées « I. – », « II. – ».

## Ce qui n'est pas compris

- les renvois : « le même alinéa », « la même substitution » ;
- les subdivisions : « le 3° de l'alinéa 5 » ;
- « rétablir cet article dans la rédaction suivante » ;
- les titres et les intitulés ;
- un dispositif avec du contenu hors des paragraphes, un tableau par exemple.
