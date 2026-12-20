# Algorithme `leximpact`

Fait tourner la projection d'amendements de [leximpact-legi-ui](https://git.leximpact.dev/leximpact/exploration/leximpact-legi-ui)
(Legiscope) sur le corpus d'évaluation, sans recopier son code, pour comparer son score aux autres
algorithmes.

## Lancer

Il faut Node ≥ 26 et un clone de leximpact-legi-ui, `npm install` fait.

```bash
git clone https://git.leximpact.dev/leximpact/exploration/leximpact-legi-ui && (cd leximpact-legi-ui && npm install)
# dans .env : LEXIMPACT_LEGI_UI_DIR=<chemin du clone>, et LEXIMPACT_NODE=<node> s'il n'est pas sur le PATH
uv run --env-file .env python -m projection.eval.run leximpact identity
```

Sans ces variables, l'algorithme est sauté (c'est le cas en CI). Les tests n'ont pas besoin de Node.

Au premier lancement, le pont est construit dans `.build/`, sous un nom qui contient le commit du
clone de leximpact. Après une modification non committée du clone, supprimer `.build/` pour qu'il
soit reconstruit.

## Limites de leximpact

Le cœur de leximpact est la **projection d'un projet de loi sur le droit en vigueur** : produire le
texte des lois tel qu'il sera une fois le PJL voté. La partie **amendements** est plus réduite : elle
sert à montrer l'effet d'un amendement sur un article du PJL, avec peu d'options. D'où :

- **Un amendement à la fois, sur un article.** Il ne connaît ni le sort des amendements, ni leur ordre
  d'examen : c'est le pont qui les choisit et les enchaîne.
- **Pas de sous-amendements.** Ni leximpact ni Tisseuse ne les gèrent (Tisseuse répond même
  « Les sous-amendements ne sont pas encore projetés » pour le Sénat). Le pont les écarte : un
  amendement sous-amendé est appliqué dans sa rédaction d'origine. Voir
  [Ajouter les sous-amendements](#ajouter-les-sous-amendements).
- **Le texte d'entrée est du HTML** dont il compte les alinéas aux `<p>` / `<li>`. Il ne cherche le
  texte visé que dans l'alinéa annoncé (« à l'alinéa 5… »), sans repli sur le reste de l'article.
- **« Projeté » dès qu'une directive passe** : si un amendement a trois parties et qu'une seule
  s'applique, le statut est `projected`, les échecs ne sont que des `warnings`.
- **« Rédiger ainsi la fin de la *phrase* »** est appliqué jusqu'à la **fin de l'alinéa** : les
  phrases suivantes sont effacées.
- **Long texte cité** : leximpact construit une expression régulière à partir du texte visé, qui
  déborde la pile (`stack overflow`).
- **Formulations non reconnues** par Tisseuse (`parseAmendment`) : coquilles (« subsister aux
  mots »), « aux deux occurrences du mot », « après le mot et le signe… ».

## Comment ça marche

L'éval appelle `Leximpact.predict` une fois par étape, avec les articles du texte d'entrée et tous
les amendements déposés dessus. leximpact, lui, ne sait appliquer qu'**un amendement à un
article**. Tout le reste est notre code Python, « le pont ».

### Le trajet d'un amendement

1. **Choisir** : seuls les amendements adoptés sont gardés, un par série d'identiques, sans les
   sous-amendements, dans l'ordre d'examen.
2. **Trouver l'article** : « APRÈS ART. 5 » donne la position (après) et le numéro (5).
3. **Préparer la requête** : l'article en HTML, numéroté comme le texte d'entrée, et l'amendement
   au format de Tisseuse.
4. **Appliquer** : Node lit l'amendement (Tisseuse, `parseAmendment`) puis l'applique à l'article
   (leximpact, `projectAmendmentOnPjlArticle`).
5. **Relire la réponse** : leximpact renvoie un diff à afficher (texte barré, texte ajouté). On en
   tire le texte final, et les articles créés ou supprimés.
6. **Mettre à jour l'article** : chaque ligne est rattachée à son alinéa d'entrée, pour que
   l'amendement suivant vise le bon alinéa. Les articles créés sont insérés.

```mermaid
flowchart LR
    subgraph Py["Python — le pont"]
        L["__init__.py<br/>Leximpact.predict<br/>enchaîne les amendements"] --> AM["amendements.py<br/>étapes 1, 2"]
        L --> S["amended_text.py<br/>AmendedText<br/>applique un amendement"]
        S --> AM
        S --> AD["adapter.py<br/>étapes 3, 5"]
        S --> TL["tracked_lines.py<br/>étape 6"]
        S --> B["node.py<br/>Bridge"]
    end
    subgraph Node["Node — bridge.mjs (étape 4)"]
        TI["Tisseuse<br/>parseAmendment"] --> LX["leximpact<br/>projectAmendmentOnPjlArticle"]
    end
    B -- "1 ligne JSON (stdin)" --> TI
    LX -- "1 ligne JSON (stdout)" --> B
```

### Le rôle de chaque module

**[`__init__.py`](__init__.py) : la classe `Leximpact`, le point d'entrée de l'éval.**
`unavailable()` dit ce qui manque pour tourner (le clone, son `npm install`, Node ≥ 26) : l'éval
saute alors l'algorithme. `predict` lance le pont Node au premier appel et le **garde ouvert**
pour toute l'éval. Puis il crée un
`AmendedText` à partir du texte d'entrée, lui applique un à un les amendements choisis, et renvoie
le texte obtenu.

**[`amended_text.py`](amended_text.py) : le texte en cours d'amendement.** `AmendedText` garde
les articles entre deux amendements : `apply_amendement` en applique un, `to_corpus` renvoie le
texte dans son état actuel.

**[`amendements.py`](amendements.py) : comprendre les amendements** (étapes 1 et 2). leximpact
ne connaît ni le sort des amendements ni leur ordre d'examen.
`select_amendements_to_apply` choisit et trie, `parse_targeted_article` lit l'article visé.

**[`tracked_lines.py`](tracked_lines.py) : garder la numérotation d'entrée** (étape 6). Un
amendement vise « l'alinéa 3 » du texte d'entrée, même si un amendement précédent a inséré ou
supprimé un alinéa avant. Chaque ligne est donc une `TrackedLine` : son texte, et l'alinéa
d'entrée dont elle vient. `realign` rattache les lignes renvoyées par leximpact aux lignes
envoyées (avec difflib).

**[`adapter.py`](adapter.py) : convertir vers et depuis leximpact** (étapes 3 et 5).
- `convert_tracked_lines_to_html` : leximpact compte l'alinéa n au n-ième `<p>`. Un alinéa
  d'entrée reste donc un `<p>` (vide s'il a été supprimé), une ligne insérée devient un `<div>`,
  que leximpact ne compte pas.
- `build_tisseuse_input` : l'amendement au format de Tisseuse, rempli comme le fait legi-flat-db.
- `read_projection` : retire le texte barré, garde le texte ajouté, repère les articles créés ou
  supprimés à leur classe CSS.

**[`node.py`](node.py) : parler à Node.** `check_leximpact_setup` vérifie l'installation.
`start_bridge` construit le bundle s'il n'existe pas encore, puis lance Node. `Bridge` garde le
processus ouvert ; `send_amendement` envoie une requête et lit la réponse.

**[`build.mjs`](build.mjs) : construire le bundle.** Regroupe `bridge.mjs` et les sources du
clone de leximpact en un seul fichier, dans `.build/`, avec le bundler que leximpact installe
déjà (rolldown).

**[`bridge.mjs`](bridge.mjs) : le côté Node** (étape 4). Pour chaque ligne reçue :
`parseAmendment` (Tisseuse) puis `projectAmendmentOnPjlArticle` (leximpact).

### Python ↔ Node : une ligne JSON par amendement

Python et Node ne partagent rien d'autre que du JSON. Python lance Node une seule fois et le garde
ouvert pendant toute l'éval ([`Bridge`](node.py)). Pour chaque amendement, Python écrit **une
ligne JSON** sur l'entrée standard (stdin) de Node, et [`bridge.mjs`](bridge.mjs) répond par
**une ligne JSON** sur sa sortie standard (stdout).

Requête (Python → Node) : l'article courant en HTML et l'amendement au format de Tisseuse
([`convert_tracked_lines_to_html`](adapter.py), [`build_tisseuse_input`](adapter.py)).

```json
{"html": "<p>Premier alinéa.</p><p>Deuxième alinéa.</p>",
 "input": {"sourceFormat": "assemblee-amendement", "amendmentId": "AMANR5L17…", "amendmentNumber": "CE12",
           "targetArticleLabel": "ART. 2", "targetPosition": "on_article", "targetAlinea": 2,
           "targetAlineaLabel": "Alinéa 2", "dispositifHtml": "<p>À l'alinéa 2, …</p>"}}
```

Réponse (Node → Python) : le statut, l'article surligné (relu par [`read_projection`](adapter.py))
et la raison d'un échec.

```json
{"status": "projected", "html": "<p>Premier alinéa.</p><p>…</p>", "reason": null}
```

Un amendement que leximpact ne sait pas appliquer renvoie un autre `status` et sa `reason`. Une
exception renvoie `"status": "error"` et l'article inchangé : le pont ne s'arrête jamais. stdout
ne porte que ces réponses : tout autre affichage de Node part sur stderr.

Python attend chaque réponse sans limite de temps : si leximpact ne rend jamais la main sur un
amendement, l'éval reste bloquée sans message.

## Score

Split dev, corpus `2aea42ae` (249 étapes), 2026-12-16, words F1 :

| | leximpact | regex_v1 | identity |
|---|---|---|---|
| Articles modifiés (2 472) | 0.869 | 0.892 | 0.453 |
| Articles inchangés (513) | 0.826 | 0.854 | 1.000 |

## Estimation des erreurs

> ⚠️ Cette estimation a été faite quand le pont appliquait encore les sous-amendements : les
> lignes qui les concernent sont à revoir.

Sur ~7 300 amendements adoptés (split dev), ~570 ne sont pas, ou mal, appliqués.

**À cause de leximpact (~330)**
- Formulation non comprise par Tisseuse (~145) : « subsister aux mots », « aux deux occurrences du
  mot ».
- Amendement appliqué en partie seulement (~90) : une de ses parties échoue, les autres passent.
- Texte cité trop long : leximpact plante (~35).
- Sous-amendement qui ne s'applique pas au texte de son amendement parent (~25).
- « Rédiger ainsi la fin de la phrase » efface tout le reste de l'alinéa (~20).
- Cas plus rares : texte présent mais non trouvé, suppression imprécise, texte visé mal lu (~20).

**À cause des données (~80)**
- Le texte cité n'est pas dans l'alinéa visé : coquille, autre version du texte, autre article, ou
  texte déjà modifié par un amendement adopté avant (~70).
- Sous-amendement d'un amendement non adopté (~10).

**À cause du pont (~60)**
- Un article créé pendant l'étape puis amendé n'est pas retrouvé (~45) : les articles créés n'ont
  pas de numéro, « ART. 3 BIS » ne les trouve pas.
- Sous-amendement d'un amendement écarté parce qu'identique à un autre déjà appliqué (~15).

**Hors périmètre (~90)** : amendements au rapport annexé (absent du corpus) ou aux titres.

**À retenir** : le pont applique presque tout ; l'écart restant avec regex_v1 vient surtout de la
compréhension des amendements par leximpact.

## Ajouter les sous-amendements

Un sous-amendement est écarté par
[`select_amendements_to_apply`](amendements.py) et son parent est appliqué dans sa rédaction
d'origine. leximpact ne les gère pas : il faut les faire gérer par le pont. `regex_v1` le fait déjà,
avec la même idée (voir le docstring et la gestion de `parent_uid` dans
[`regex_v1/__init__.py`](../regex_v1/__init__.py)).

**L'idée** : un sous-amendement s'écrit avec les mêmes formules qu'un amendement (« À l'alinéa 2,
substituer… »), mais il vise le **dispositif de son parent** au lieu d'un article de loi. On peut
donc réutiliser la projection de leximpact en lui envoyant le dispositif comme s'il était un
article : chaque paragraphe du dispositif devient un alinéa.

**Les étapes** :

1. Dans [`amendements.py`](amendements.py), une fonction `group_subamendments_by_parent` : les
   sous-amendements **adoptés**, rangés par `parent_uid`, dans l'ordre d'examen
   (`get_examination_sort_key`).
2. Dans un nouveau module `subamendments.py`, une fonction
   `apply_subamendments(parent, subamendments, send_amendement)` qui renvoie le parent avec son
   dispositif modifié. Elle doit :
   - lire le dispositif du parent en lignes (`read_projection`), puis les numéroter
     (`number_lines`) ;
   - pour chaque sous-amendement : `build_tisseuse_input` avec la position `ON_ARTICLE` et un
     libellé d'article quelconque (« ART. 1 » : leximpact en demande un), envoyer
     `convert_tracked_lines_to_html(...)` avec `send_amendement`, puis `realign` si la réponse est
     `PROJECTED` ;
   - reconstruire le dispositif avec `keep_visible_text`, puis un `<p>` par ligne. Ce HTML doit
     être propre (sans `<p></p>` vides ni `<div>`) : c'est le texte d'un amendement, que Tisseuse
     va lire, pas un article à numéroter.
3. Dans la boucle de `Leximpact.predict`, avant `text.apply_amendement` : si l'amendement a des
   sous-amendements adoptés, le remplacer par `apply_subamendments(...)`.
4. Tests (avec une fausse fonction `send_amendement`, sans Node) : le sous-amendement est envoyé
   avec le dispositif d'origine, puis le parent avec le dispositif modifié.

**Les pièges** (mesurés quand le pont les appliquait, split dev) :

- **Parent écarté comme identique** (~15) : si le parent fait partie d'une série d'identiques et
  qu'un autre amendement de la série a été gardé, ses sous-amendements sont perdus. Il faut les
  reporter sur l'amendement gardé de la série.
- **Parent non adopté** (~10) : le sous-amendement est ignoré, ce qui est logique, mais le texte
  officiel le contredit parfois (données incohérentes).
- **Formules propres aux sous-amendements** (~25 non appliqués) : « Au deuxième alinéa de
  l'amendement… » n'est pas toujours compris par Tisseuse, qui s'attend à viser un article.
- Le score de leximpact mesurera alors aussi ce travail du pont : le dire dans ce README.
