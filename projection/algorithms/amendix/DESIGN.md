# Conception

Le [README](README.md) dit ce que fait le moteur et comment l'appeler. Ce document
explique comment il est construit et pourquoi. Il finit par un exemple suivi pas à pas,
structures de données comprises.

- [Le problème](#le-problème)
- [Vocabulaire](#vocabulaire)
- [Vue d'ensemble](#vue-densemble)
- [Choix principaux](#choix-principaux)
- [Composants](#composants)
- [Limites](#limites)
- [Un exemple de bout en bout](#un-exemple-de-bout-en-bout)

## Le problème

Un amendement est un script d'édition rédigé en prose juridique. Sa formulation est
assez conventionnelle pour une grammaire. En appliquer toute une série est plus
difficile, pour trois raisons :

1. **Les amendements s'ignorent entre eux.** Leurs auteurs ont tous travaillé sur le
   même texte imprimé, aux alinéas numérotés. Si le premier amendement adopté
   supprime l'alinéa 4, le suivant appelle toujours l'alinéa 8 « l'alinéa 8 ».
2. **Un texte de loi cite la loi qu'il modifie.** Un article dit « il est inséré un
   alinéa ainsi rédigé : », puis donne cet alinéa entre guillemets. Chaque alinéa cité
   s'ouvre par «, et seul le dernier se ferme par ». Quand on insère ou supprime un
   alinéa, les guillemets doivent bouger, sans qu'aucun amendement le dise.
3. **Les amendements sont eux-mêmes amendés.** Un sous-amendement modifie le texte d'un
   amendement, avec les mêmes sortes d'instructions, avant qu'il atteigne l'article.

## Vocabulaire

| Terme | Sens |
|---|---|
| alinéa | un paragraphe d'un article : une ligne, numérotée à partir de 1 |
| dispositif | la partie d'un amendement qui contient l'instruction, par opposition à l'exposé des motifs |
| clause | une instruction d'un dispositif. Les longs dispositifs les numérotent « I. – », « II. – » |
| sous-amendement | un amendement à un amendement |
| article d'origine | l'article tel qu'il était avant le premier amendement |
| article projeté | l'article avec les amendements appliqués jusqu'ici |
| bloc cité | des alinéas consécutifs, entre guillemets, que le texte écrit dans une autre loi |
| annonce | l'alinéa qui introduit un bloc cité et finit par « ainsi rédigé : » ou une formule proche |
| délibération | une série de votes sur un même texte. Une seconde délibération part du résultat de la première |

## Vue d'ensemble

```
                     l'amendement                         l'article

  dispositif ─► repair ─► parse ─► bind ─┐      ┌─ index ◄─ article d'origine
                                         ▼      ▼
                                          resolve      cibles en positions dans l'origine
                                             │
                                             ▼
                                           apply       modifications de l'article projeté
                                             │
                                             ▼
                                          render       diff, puis texte
```

1. **Repair** remet les guillemets que l'auteur a oubliés.
2. **Parse** transforme l'instruction en arbre : une opération, une cible, un texte
   nouveau.
3. **Bind** remplace les renvois comme « le même alinéa » par ce qu'ils désignent.
4. **Resolve** trouve chaque cible dans l'article d'origine et renvoie sa position.
5. **Apply** enregistre la modification sur l'article projeté, ou la refuse.
6. **Render** lit l'article projeté comme un diff attribué. Le texte final est ce diff
   sans ses suppressions.

Les étapes 1 à 5 s'exécutent pour chaque amendement. L'article d'origine est indexé
une fois et ne change jamais. Seul l'article projeté change.

## Choix principaux

Les trois premiers sont le cœur de la conception.

### Chaque cible est cherchée dans l'article d'origine

Numéros d'alinéa, rangs de phrase et mots cités sont tous cherchés dans le texte
d'avant le premier amendement, jamais dans le texte en cours. C'est vrai aussi entre les
clauses d'un même amendement : après « I. – Supprimer la première phrase », la clause II
appelle toujours la suivante « la deuxième phrase ». Deux amendements réels s'écrivent ainsi,
et le texte adopté confirme cette lecture : CS1469 (art. 9, `DLR5L16N49868:commission`) et
AC1487 (art. 1er, `DLR5L16N47697:commission`).

*Pourquoi.* C'est le texte que les auteurs avaient sous les yeux. L'autre solution,
corriger les numéros au fil des modifications, oblige à traiter chaque paire de
modifications et se trompe sans le dire. Avec une origine fixe, le sens de
« l'alinéa 8 » ne dépend pas de ce qui a été adopté avant.

*Prix à payer.* Un amendement ne peut pas viser des mots écrits par un amendement
antérieur de la même délibération. Sur 3 310 passages cités par des amendements
adoptés, nous n'en avons trouvé aucun qui le fasse. Une seconde délibération, elle,
vise de tels mots : elle repart donc du résultat de la première comme article
d'origine.

### Un texte supprimé garde sa place

Les alinéas d'origine ne quittent jamais l'article projeté. Ils sont marqués comme
supprimés ou réécrits. Les modifications à l'intérieur d'un alinéa sont enregistrées à
leurs positions d'origine.

*Pourquoi.* Un alinéa supprimé ne peut plus être modifié, mais il peut encore situer
une insertion. Un alinéa réécrit retient les alinéas qui l'ont
remplacé : « compléter l'alinéa 18 par la phrase suivante » place donc la phrase après
le remplacement.

### Les blocs cités font partie de la structure

L'article est un arbre dont les feuilles sont les alinéas et les nœuds intérieurs les
blocs cités, parfois imbriqués. Les guillemets de l'article sont lus une fois, pour
construire l'arbre. Ensuite, ceux d'une ligne touchée par une modification se déduisent
de sa place dans l'arbre. Les autres lignes sont rendues exactement telles quelles.

*Pourquoi.* Les guillemets d'un alinéa dépendent de ses voisins : supprimer le dernier
alinéa d'un bloc déplace le guillemet fermant sur le précédent. Traités comme de simples
caractères, ils demanderaient un cas particulier par combinaison de modifications. Dans
un arbre, « le dernier alinéa visible ferme le bloc » est une règle unique.

### Refuser plutôt que deviner

Les mots cités doivent correspondre exactement et apparaître le nombre de fois attendu.
Un amendement qui modifierait des mots déjà changés par un autre échoue.

*Pourquoi.* Dans un texte de loi, une modification fausse ressemble à une modification
juste. Un échec signalé peut être vérifié par quelqu'un. Quand des amendements adoptés
se contredisent vraiment, les services les fusionnent à la main, et aucune règle
mécanique ne reproduit ce travail.

*Une exception.* Supprimer ou réécrire une phrase ou un alinéa entier absorbe les
modifications antérieures entièrement contenues dedans. L'instruction la plus large ne
laisse aucun doute sur le résultat, et le diff lui attribue la suppression de toute
l'unité. Une modification antérieure qui déborde de la phrase provoque toujours un
échec.

### Tout ou rien

Chaque clause travaille sur une copie de l'article projeté. Si une clause échoue, tout
l'amendement est écarté et l'article reste tel quel. Le sous-amendement fait exception :
s'il échoue, il est ignoré et signalé, et l'amendement parent s'applique quand même.

*Pourquoi.* Les clauses dépendent souvent les unes des autres (« II. – En
conséquence, … »). La moitié d'un amendement pourrait produire un texte que personne
n'a voté.

*Prix à payer.* Un amendement de dix clauses indépendantes est perdu si une seule
échoue.

### Le diff est le résultat, le texte en découle

Chaque modification porte jusqu'à la sortie l'amendement et les lignes de la clause qui
l'ont faite. Le texte final est le diff sans ses suppressions.

*Pourquoi.* L'attribution compte autant que le texte : on veut savoir qui a changé
quoi, et comparer les deux textes après coup ne le dirait pas. Déduire l'un de l'autre
garantit aussi que le diff et le texte concordent.

## Composants

**`parse/`, du français à un arbre.**

- `repair.py` remet les guillemets oubliés et corrige les nombres d'alinéas annoncés, pour
  que la grammaire reste stricte. Chaque correction est nommée dans le résultat.
- `grammar.lark` et `grammar.py` lisent l'instruction et recopient le texte nouveau tel
  quel. Un guillemet fermant peut être ambigu : l'analyseur (Earley) donne toutes les
  lectures possibles, et nous écartons celles qui se contredisent, par exemple « trois
  alinéas » suivi de deux.
- `bind.py` explicite les renvois entre clauses (« le même alinéa », « procéder à la même
  substitution »), sans regarder l'article.

**`resolve/`, de l'arbre aux positions.** `article.py` indexe l'article d'origine et y
cherche les cibles. `sentences.py` découpe les phrases, sans se laisser tromper par
« Art. 5 » ou « L. 2132-2 ».

**`apply/`, des positions au diff.**

- `tree.py` définit l'article projeté.
- `projection.py` enregistre une modification, ou la refuse si la cible n'est plus là.
- `placement.py` choisit le bloc cité d'un nouvel alinéa : celui de l'alinéa précédent, ou
  celui que cet alinéa annonce. Après un bloc fermé, l'alinéa reste dehors, sauf si
  l'amendement écrit lui-même un guillemet ouvrant de plus.
- `render.py` produit le diff, ferme les blocs et nettoie les espaces et les virgules aux
  bords des modifications.

**Autour.**

- `pipeline.py` enchaîne ces étapes pour un article.
- `plan.py` choisit et ordonne les amendements d'une étape : adoptés, sans doublons et, en
  commission, ceux de la seule commission saisie au fond.
- `stage.py` projette tous les articles, et `diff.py` réunit les diffs de deux
  délibérations.
- `preprocess.py` normalise de la même façon l'article et l'amendement, ce qui rend
  possible la recherche exacte. `assemblee.py` lit les identifiants de l'Assemblée.
- `layout.py` lit les guillemets de structure, et `fragments.py` définit les morceaux d'un
  diff.

## Limites

**Les modifications que personne n'a votées.** Le texte officiel contient aussi des
corrections des services de l'Assemblée. Ils renumérotent des articles, mettent à jour
les nombres (« trois alinéas » devient « quatre alinéas »), laissent une ligne
« (Supprimé) » à la place d'un élément supprimé et améliorent la rédaction. Le moteur
n'applique que ce que disent les amendements : même une projection parfaite peut donc
différer du texte officiel.

**Les formes non couvertes.** La grammaire suit les conventions de l'Assemblée nationale.
Les amendements du Sénat, qui ne mettent pas entre guillemets les mots cités, ne sont
pas pris en charge. Les amendements à l'intitulé d'un titre ou d'un chapitre sont
reconnus et mis de côté, car les données d'entrée n'ont pas d'intitulés. Elles n'ont pas
non plus les rapports annexés à un texte : les amendements qui les visent échouent.

**Le texte nouveau après un bloc fermé.** Un alinéa sans guillemet inséré juste après la
fermeture d'un bloc reste hors de ce bloc, alors que le texte officiel le met souvent
dedans. Deviner d'après le contenu serait plus souvent juste, mais mettrait parfois entre
guillemets un alinéa qui appartient à l'article lui-même.

**Une annonce écrite après coup.** Un alinéa inséré reçoit des guillemets si l'alinéa
précédent annonce un bloc, c'est-à-dire finit par « ainsi rédigé : ». Le moteur ne le vérifie
qu'au moment de l'insertion. Prenons l'article « Ancien. » et deux amendements : R réécrit
l'alinéa 1 en « L'article 5 est ainsi rédigé : », et I insère « Nouveau. » après l'alinéa 1.

```
R puis I : correct                  I puis R : guillemets manquants

L'article 5 est ainsi rédigé :      L'article 5 est ainsi rédigé :
« Nouveau. »                        Nouveau.
```

À droite, l'alinéa 1 n'annonçait encore rien quand I a été appliqué. Les cinq cas réels que
nous avons trouvés sont tous dans l'ordre de gauche.

**Le séparateur après une coupe.** Quand une même suppression coupe plusieurs blocs, le
bloc qui subsiste garde son propre `;` ou `.`, même si sa nouvelle place dans la liste
semble en demander un autre. Nous n'avons trouvé aucun cas réel qui tranche.

**Défauts connus**

- Réécrire un article qui se réduit à un bloc cité laisse les nouveaux alinéas dans ce
  bloc, un niveau trop bas.
- Quand un texte inséré finit par un guillemet fermant qui appartient au texte de loi, le
  `;` ou le `.` qui le suit peut être perdu.
- Si un guillemet ouvrant manque dans l'article d'origine, le bloc concerné reste sans
  guillemet fermant.

## Un exemple de bout en bout

Cet article et ces amendements sont inventés.

```
1   L'article 5 est ainsi rédigé :
2   « Le dossier est clos. Le juge fixe un délai.
3   « Le délai est public. »
```

```
A   I. – Supprimer la première phrase de l'alinéa 2.
    II. – En conséquence, au même alinéa, après le mot : « juge », insérer les mots : « , saisi dans le délai légal, ».

B   I. – À la seconde phrase de l'alinéa 2, substituer au mot : « délai » le mot : « terme ».
    II. – En conséquence, procéder à la même substitution à la première phrase de l'alinéa 3.
```

Deux difficultés, qui viennent toutes deux de ce que A change l'alinéa 2 avant B :

- A supprime la première phrase, et B vise « la seconde phrase » ;
- A écrit un « délai » de plus dans la phrase où B veut remplacer ce mot.

Les blocs Python ci-dessous sont les objets du moteur, tels que `repr` les donne, avec des
retours à la ligne en plus. Les étapes 2 et 3 montrent les sorties des commandes `parse`,
`bind` et `resolve`.

### 1. L'article d'origine est indexé

Chaque alinéa reçoit sa position, ses guillemets et ses phrases. Une position est un
`Range(first, past)`, compté en caractères depuis le début de l'article, `past` exclu.

```python
(
    Paragraph(
        span=Range(first=0, past=30),
        marks=ParagraphMarks(depth=0, content=Range(first=0, past=30), closings=()),
        sentences=(Range(first=0, past=30),),
    ),
    Paragraph(
        span=Range(first=31, past=76),
        marks=ParagraphMarks(depth=1, content=Range(first=33, past=76), closings=()),
        sentences=(Range(first=33, past=53), Range(first=54, past=76)),
    ),
    Paragraph(
        span=Range(first=77, past=101),
        marks=ParagraphMarks(
            depth=1,
            content=Range(first=79, past=99),
            closings=(BlockClosing(mark=" »", separator=""),),
        ),
        sentences=(Range(first=79, past=99),),
    ),
)
```

Cet index ne changera plus. La « seconde phrase de l'alinéa 2 » sera toujours
`Range(first=54, past=76)`.

### 2. Les renvois sont explicités

Voici B tel que `parse` le lit. La clause II dit seulement de répéter, et où :

```
clause (1–1)
  Replace Text "terme"
    In
      In
        Par (Single 2)
        Sentence 2
      Words ("délai", Unique)
clause (2–2)
  Repeat
    In
      Par (Single 3)
      Sentence 1
```

`bind` y recopie l'opération et les mots cités de la clause I :

```
edit (1–1)
  Replace Text "terme"
    In
      In
        Par (Single 2)
        Sentence 2
      Words ("délai", Unique)
edit (2–2)
  Replace Text "terme"
    In
      In
        Par (Single 3)
        Sentence 1
      Words ("délai", Unique)
```

### 3. Les cibles sont cherchées dans l'article d'origine

`resolve` donne la position de chaque cible de B :

```
edit (1–1) [70:75] 'délai'
edit (2–2) [82:87] 'délai'
```

La phrase supprimée par A compte toujours, et le « délai » écrit par A ne compte pas : le mot
visé est bien celui de « fixe un délai ».

### 4. Les modifications sont enregistrées dans l'arbre

Voici l'article projeté, après A et B. Les guillemets forment un bloc, qui contient les
alinéas 2 et 3 :

```python
[
    OriginalParagraph(number=1, edits=[], state=Live()),
    QuoteBlock(
        children=[
            OriginalParagraph(
                number=2,
                edits=[
                    Substitution(
                        span=Range(first=33, past=53),
                        by=ChangeId(amendment_id="A", clause_lines=(1, 1)),
                        written=(),
                    ),
                    Insertion(
                        at=61,
                        anchor=Anchor.AFTER_WORDS,
                        writing=Written(
                            text=", saisi dans le délai légal,",
                            by=ChangeId(amendment_id="A", clause_lines=(2, 2)),
                        ),
                    ),
                    Substitution(
                        span=Range(first=70, past=75),
                        by=ChangeId(amendment_id="B", clause_lines=(1, 1)),
                        written=(
                            Written(
                                text="terme",
                                by=ChangeId(amendment_id="B", clause_lines=(1, 1)),
                            ),
                        ),
                    ),
                ],
                state=Live(),
            ),
            OriginalParagraph(
                number=3,
                edits=[
                    Substitution(
                        span=Range(first=82, past=87),
                        by=ChangeId(amendment_id="B", clause_lines=(2, 2)),
                        written=(
                            Written(
                                text="terme",
                                by=ChangeId(amendment_id="B", clause_lines=(2, 2)),
                            ),
                        ),
                    ),
                ],
                state=Live(),
            ),
        ],
        mark=" »",
        separator="",
    ),
]
```

- L'arbre désigne les alinéas d'origine par leur numéro, sans recopier leur texte.
- Toutes les positions sont celles de l'origine : les modifications de A et de B s'ajoutent
  sans se décaler.
- Chaque modification porte son amendement et les lignes de sa clause.

### 5. Le diff est lu dans l'arbre

```
L'article 5 est ainsi rédigé :
« [-A:Le dossier est clos. ]Le juge[+A:, saisi dans le délai légal,] fixe un [-B:délai][+B:terme].
« Le [-B:délai][+B:terme] est public. »
```

Le texte final est ce diff sans ses suppressions.
