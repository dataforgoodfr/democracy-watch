# 2. La lecture

[← L'algorithme](01-algorithme.md) · [Sommaire](README.md) · [L'application →](03-application.md)

Code : [`reading.py`](../../projection/algorithms/engine/reading.py) ; le HTML est découpé en lignes
par [`__init__.py`](../../projection/algorithms/engine/__init__.py).

```mermaid
flowchart LR
    H(["Dispositif HTML"]) --> L["Une ligne par paragraphe<br/>ou ligne de tableau"]
    L --> U["Découpage en<br/>instructions"]
    U --> I(["Une action,<br/>ou rien"])
```

Une formule doit être reconnue **en entier**. Un mot de trop, et elle est refusée. Seuls deux
écarts de frappe sont admis : « A » sans accent en tête, et une espace avant une virgule.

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
- Rétablir cet article dans la rédaction suivante :
- Supprimer l'alinéa 2.
- Supprimer cet article.

« Rétablir … dans la rédaction suivante » se lit comme « Rédiger ainsi ».

Quand la formule finit par « : », les nouveaux alinéas suivent, un par paragraphe. Ils sont en
principe ouverts par un guillemet, mais pas toujours. Une ligne de tableau est un alinéa, ses
cellules séparées d'une espace.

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

Un amendement peut en contenir plusieurs, souvent numérotées « I. – », « II. – ». Chaque ligne,
dans l'ordre :

1. prolonge l'instruction en cours si elle commence par un guillemet ou une minuscule
   (« le mot : », « « b » ») ;
2. après une formule finie par « : », reste dans le bloc d'alinéas, numérotation comprise, sauf si
   elle ouvre une instruction : « En conséquence », un lieu propre aux amendements (« À
   l'alinéa 3, »), « Après le mot », ou un verbe à l'infinitif en tête ou après un lieu
   (« Supprimer », « Au même alinéa, insérer »). Un texte de loi cité emploie le passif (« sont
   insérés ») et ne clôt donc pas le bloc ;
3. sinon, ouvre une nouvelle instruction.

Des mots cités tiennent dans un paragraphe : une citation sur plusieurs paragraphes est un bloc.

## Les renvois

Une instruction peut renvoyer à **la précédente**.

| On écrit | On reprend |
|---|---|
| au même alinéa | son alinéa |
| à la même phrase | sa phrase |
| procéder à la même substitution à l'alinéa 5 | son action, ailleurs |
| au même alinéa 4, à la même première phrase | rien : tout est dit |

Le renvoi est refusé si la précédente est incomprise, vise plusieurs alinéas ou en insère.
Il l'est aussi pour répéter une phrase réécrite ou une action sur « la seconde occurrence ».

## Ce qui n'est pas compris

- les renvois à une instruction plus ancienne que la précédente ;
- les subdivisions : « le 3° de l'alinéa 5 » ;
- les titres et les intitulés ;
