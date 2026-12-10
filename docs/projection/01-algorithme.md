# 1. L'algorithme

[Sommaire](README.md) · [La lecture →](02-lecture.md)

```mermaid
flowchart TD
    A(["Amendements"]) --> F["<b>1. Trier</b><br/>garder les adoptés"]
    F --> L["<b>2. Lire</b><br/>le dispositif"]
    L --> P["<b>3. Appliquer</b><br/>tout ou rien"]
    P --> S(["Articles projetés"])
```

Les étapes 2 et 3 se font amendement par amendement.

## 1. Trier

- Seuls les amendements **adoptés** comptent.
- Les sous-amendements sont écartés.
- Les amendements sont pris **dans l'ordre du vote** (`date_sort`). Sans date, ils passent à la fin.
- Deux amendements au même article et au même texte ne comptent qu'une fois.

## 2. Lire

Le dispositif est découpé en instructions, puis chacune est comprise ou non. Voir
[la lecture](02-lecture.md).

## 3. Appliquer

Toutes les instructions d'un amendement doivent réussir. Sinon, aucune n'est appliquée. Voir
[l'application](03-application.md).

## Les articles nouveaux

Un amendement « APRÈS ART. 5 » ou « AVANT ART. 5 » crée un article : son dispositif en est le texte.

Exception : si le dispositif commence comme une instruction (« Supprimer… », « À l'alinéa… »),
aucun article n'est créé.

## Le résultat

- Tous les articles du départ, dans le même ordre.
- Un article supprimé reste dans la liste, vide et marqué `supprime`.
- Les articles nouveaux sont à la fin, sans numéro.

`replay` rend en plus un [patch](05-architecture.md#le-patch) par amendement adopté : son diff, ou la
raison de son refus. Les doublons n'en ont pas.

## La limite à connaître

Le moteur n'applique pas les **sous-amendements**. Quand un amendement a été sous-amendé :

| Si l'amendement… | Le moteur… |
|---|---|
| modifie seulement des mots | le laisse de côté |
| ajoute, réécrit ou supprime des alinéas, ou crée un article | l'applique **sans** les sous-amendements |

Dans le second cas, le texte obtenu peut donc différer du texte voté.
