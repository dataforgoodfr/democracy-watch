"""Visionneuse de l'évaluation : ce que chaque algorithme prédit, comparé au texte officiel.

Jeu de développement seulement (le test ne sert qu'à la comparaison finale). Les prédictions
sont calculées à la demande puis gardées en mémoire : le premier appel par algorithme est long.

Usage, depuis la racine du repo, une fois le corpus téléchargé (scripts/eval_corpus.py) :
    uv run uvicorn projection.tools.viewer.app:app --port 8766
"""

import difflib
import html
import re
from functools import cache
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from projection.algorithms import PRODUCTION, all_algorithms
from projection.eval.formats import CorpusArticle, Step, tracked, untracked
from projection.eval.metrics import Words, summarize
from projection.eval.metrics.scoring import NEW, pair_new, score_step, text_of, texts_by_number
from projection.eval.metrics.text import normalize, number_key
from projection.eval.run import load_steps

SPLIT = "dev"
DEFAULT = "regex_v1"  # l'algorithme affiché à l'ouverture, s'il existe ; sinon la prod
WORD = re.compile(r"\S+\s*")  # un mot et les blancs qui le suivent (dont les fins d'alinéa)
LINE_WORD = re.compile(r"^\s*\S+\s*|\S+\s*")  # un mot et ses blancs au sein d'un seul alinéa
TAG = re.compile(r"<[^>]+>")
TARGET = re.compile(r"^ART\.\s+(.+)$")  # « ART. 5 BIS » ; « APRÈS ART. 5 » vise un article créé

app = FastAPI(title="Visionneuse de l'évaluation")


@cache
def algorithms():
    return {a.name: a for a in all_algorithms()}


@cache
def steps() -> dict[str, Step]:
    return {s["id"]: s for s in load_steps(SPLIT)}


def step_of(step_id: str) -> Step:
    if step_id not in steps():
        raise HTTPException(404, "étape inconnue (seul le développement est visible)")
    return steps()[step_id]


def run(algorithm: str, step: Step, amendements: list[dict]) -> list[CorpusArticle]:
    """La prédiction de l'algorithme, au format du corpus pour la comparer à la sortie."""
    entree = [tracked(a) for a in step["entree"]["articles"]]
    return [untracked(a) for a in algorithms()[algorithm].predict(entree, amendements)]


@cache
def prediction(algorithm: str, step_id: str) -> list[CorpusArticle]:
    if algorithm not in algorithms():
        raise HTTPException(404, f"algorithme inconnu : {algorithm}")
    step = step_of(step_id)
    return run(algorithm, step, step["amendements"])


@cache
def single_prediction(algorithm: str, step_id: str, uid: str) -> list[CorpusArticle]:
    """Prédiction avec ce seul amendement, compté comme adopté quel que soit son sort, pour voir
    ce qu'il produit. Un sous-amendement est appliqué avec son parent, sans lequel il ne vise
    rien."""
    if algorithm not in algorithms():
        raise HTTPException(404, f"algorithme inconnu : {algorithm}")
    step = step_of(step_id)
    by_uid = {a["uid"]: a for a in step["amendements"]}
    if uid not in by_uid:
        raise HTTPException(404, "amendement inconnu")
    parent = by_uid.get(by_uid[uid]["parent_uid"] or "")
    chosen = [{**a, "sort": "Adopté"} for a in (parent, by_uid[uid]) if a is not None]
    return run(algorithm, step, chosen)


def paired_articles(step: Step, predicted_articles: list[CorpusArticle]) -> dict[str, dict]:
    """{numéro : textes d'entrée, prédit et officiel}, appariés comme dans scoring.score_step."""
    inputs = texts_by_number(step["entree"]["articles"])
    targets = texts_by_number(step["sortie"]["articles"])
    predicted = texts_by_number(predicted_articles)
    new = [text_of(a) for a in predicted_articles if a["numero"] is None]
    free = {n: t for n, t in targets.items() if t and n not in inputs and n not in predicted}
    pairs = pair_new(new, free)
    unpaired = []
    for rank, text in enumerate(new):
        if rank in pairs:
            predicted[pairs[rank]] = text
        else:
            unpaired.append(text)
    articles = {}
    for number in dict.fromkeys([*inputs, *targets, *predicted]):
        articles[number] = {
            "entree": inputs.get(number, ""),
            "predit": predicted.get(number, ""),
            "officiel": targets.get(number, ""),
            "cree": number in pairs.values(),
        }
    for rank, text in enumerate(unpaired, 1):
        articles[f"{NEW} {rank}"] = {"entree": "", "predit": text, "officiel": "", "cree": True}
    return articles


def summary(a: dict) -> dict:
    exact = normalize(a["predit"]) == normalize(a["officiel"])
    return {
        "touche": normalize(a["entree"]) != normalize(a["officiel"]),
        "exact": exact,
        "f1": round(Words().score(a["predit"], a["officiel"])["f1"], 3),
    }


def diff(before: str, after: str) -> list[dict]:
    """Diff mot à mot : [{t: "=" | "+" | "-", s: texte}], les blancs comparés à part."""
    old, new = WORD.findall(before), WORD.findall(after)
    matcher = difflib.SequenceMatcher(
        None, [normalize(w) for w in old], [normalize(w) for w in new], autojunk=False
    )
    segments: list[dict] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        parts = [("=", new[j1:j2])] if tag == "equal" else [("-", old[i1:i2]), ("+", new[j1:j2])]
        for t, words in parts:
            if not words:
                continue
            if segments and segments[-1]["t"] == t:
                segments[-1]["s"] += "".join(words)
            else:
                segments.append({"t": t, "s": "".join(words)})
    return segments


def targeted_number(amendement: dict) -> str | None:
    """Numéro normalisé de l'article que vise l'amendement, None s'il en crée un."""
    match = TARGET.match((amendement["article_vise"] or "").strip())
    return number_key(match[1]) if match else None


def plain(dispositif: str | None) -> str:
    """Le dispositif HTML en texte : un alinéa par paragraphe."""
    text = re.sub(r"</p>|<br\s*/?>", "\n", dispositif or "")
    return html.unescape(TAG.sub("", text)).strip()


@app.get("/")
def page():
    return FileResponse(Path(__file__).with_name("index.html"))


@app.get("/simple")
def simple_page():
    return FileResponse(Path(__file__).with_name("simple.html"))


@app.get("/api/versions")
def versions():
    """Les algorithmes : celui par défaut en premier (la page affiche le premier), puis la prod."""
    return sorted(algorithms(), key=lambda name: (name != DEFAULT, name != PRODUCTION, name))


@cache
def scores(algorithm: str) -> dict:
    rows = [r for s in steps() for r in score_step(steps()[s], prediction(algorithm, s))]
    return {subset: {"articles": v.articles, **v.scores} for subset, v in summarize(rows).items()}


@app.get("/api/comparaison")
def comparison():
    """Moyennes par sous-ensemble d'articles, pour chaque algorithme. Long au premier appel."""
    return {name: scores(name) for name in versions()}


@app.get("/api/etapes")
def list_steps(version: str):
    output = []
    for step_id, step in steps().items():
        paired = paired_articles(step, prediction(version, step_id))
        articles = [summary(a) for a in paired.values()]
        touched = [a for a in articles if a["touche"]]
        output.append(
            {
                "id": step_id,
                "titre": step["titre"],
                "etape": step["etape"],
                "adoptes": sum(a["sort"] == "Adopté" for a in step["amendements"]),
                "touches": len(touched),
                "exacts_%": round(100 * sum(a["exact"] for a in touched) / len(touched))
                if touched
                else None,
            }
        )
    return output


@app.get("/api/etape")
def step_detail(version: str, step: str):
    s = step_of(step)
    adopted = [targeted_number(a) for a in s["amendements"] if a["sort"] == "Adopté"]
    return {
        "titre": s["titre"],
        "entree": s["entree"]["ref"],
        "sortie": s["sortie"]["ref"],
        "articles": [
            {"id": number, **summary(a), "cree": a["cree"], "nb_amendements": adopted.count(number)}
            for number, a in paired_articles(s, prediction(version, step)).items()
        ],
    }


@app.get("/api/article")
def article_detail(version: str, step: str, article: str):
    s = step_of(step)
    a = paired_articles(s, prediction(version, step)).get(article)
    if a is None:
        raise HTTPException(404, "article inconnu")
    amendements = sorted(
        (x for x in s["amendements"] if targeted_number(x) == article),
        key=lambda x: (x["sort"] != "Adopté", x["tri_amendement"] or ""),
    )
    return {
        "numero": article,
        **summary(a),
        "autres_adoptes": sum(
            x["sort"] == "Adopté" and targeted_number(x) == article for x in s["amendements"]
        ),
        "cree": a["cree"],
        "officiel_supprime": not a["officiel"],
        "effet": diff(a["entree"], a["predit"]),
        "reel": diff(a["entree"], a["officiel"]),
        "ecart": diff(a["predit"], a["officiel"]),
        "amendements": [
            {
                "uid": x["uid"],
                "numero": x["numero"],
                "sort": x["sort"],
                "parent": bool(x["parent_uid"]),
                "dispositif": plain(x["dispositif"]),
            }
            for x in amendements
        ],
    }


@app.get("/api/amendement")
def amendement_detail(version: str, step: str, article: str, uid: str):
    """Ce que produit l'amendement seul sur l'article, comparé au texte officiel."""
    s = step_of(step)
    official = paired_articles(s, prediction(version, step)).get(article)
    if official is None:
        raise HTTPException(404, "article inconnu")
    alone = paired_articles(s, single_prediction(version, step, uid)).get(article)
    predicted = alone["predit"] if alone else ""
    return {
        "effet": diff(official["entree"], predicted),
        "reel": diff(official["entree"], official["officiel"]),
        "ecart": diff(predicted, official["officiel"]),
        "inchange": normalize(predicted) == normalize(official["entree"]),
    }


def annotated_lines(lines: list[str], tags: list[str], touched: set[int]) -> list[dict]:
    """Alinéas numérotés dès 1 avec leurs segments (« = », « - » ou « + »)."""
    it, result = iter(tags), []
    for i, line in enumerate(lines):
        segs: list[dict] = []
        for word in LINE_WORD.findall(line):
            t = next(it)
            if segs and segs[-1]["t"] == t:
                segs[-1]["s"] += word
            else:
                segs.append({"t": t, "s": word})
        result.append({"numero": i + 1, "touche": i in touched, "segments": segs})
    return result


def compare_lines(before: list[str], after: list[str]) -> tuple[list[dict], list[dict]]:
    """Compare deux listes d'alinéas : suppressions (« - ») à gauche, ajouts (« + ») à droite."""
    old = [(i, w) for i, line in enumerate(before) for w in LINE_WORD.findall(line)]
    new = [(j, w) for j, line in enumerate(after) for w in LINE_WORD.findall(line)]
    old_tags, new_tags = ["-"] * len(old), ["+"] * len(new)
    old_touched, new_touched = set(), set()
    matcher = difflib.SequenceMatcher(
        None, [normalize(w) for _, w in old], [normalize(w) for _, w in new], autojunk=False
    )
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            old_tags[i1:i2], new_tags[j1:j2] = ["="] * (i2 - i1), ["="] * (j2 - j1)
            for k, m in zip(range(i1, i2), range(j1, j2), strict=True):
                if k > 0 and m > 0 and (old[k - 1][0] != old[k][0]) != (new[m - 1][0] != new[m][0]):
                    old_touched.update((old[k - 1][0], old[k][0]))
                    new_touched.update((new[m - 1][0], new[m][0]))
        else:
            old_touched.update(old[k][0] for k in range(i1, i2))
            new_touched.update(new[k][0] for k in range(j1, j2))
            if i1 == i2 and old:
                old_touched.update((old[max(0, i1 - 1)][0], old[min(len(old) - 1, i1)][0]))
            if j1 == j2 and new:
                new_touched.update((new[max(0, j1 - 1)][0], new[min(len(new) - 1, j1)][0]))
    return (
        annotated_lines(before, old_tags, old_touched),
        annotated_lines(after, new_tags, new_touched),
    )


def article_lines(articles: list[CorpusArticle], target: str | None, known: set[str]) -> list[str]:
    """Alinéas de l'article visé, ou des articles créés quand target vaut None."""
    keep = (
        (lambda n: n is not None and number_key(n) == target)
        if target
        else (lambda n: n is None or number_key(n) not in known)
    )
    return [x for a in articles if not a.get("supprime") and keep(a["numero"]) for x in a["lignes"]]


def serialize_amendement(a: dict) -> dict:
    return {k: a[k] for k in ("uid", "numero", "sort", "article_vise")} | {
        "dispositif": plain(a["dispositif"])
    }


@app.get("/api/simple/etapes")
def simple_steps():
    """Liste des étapes sans calcul sur tout le corpus : l'ouverture de /simple est immédiate."""
    return [
        {
            "id": sid,
            "titre": s["titre"],
            "etape": s["etape"],
            "nb_amendements": len(s["amendements"]),
            "nb_sous_amendements": sum(bool(a["parent_uid"]) for a in s["amendements"]),
        }
        for sid, s in steps().items()
    ]


@app.get("/api/simple/etape")
def simple_step(step: str):
    s = step_of(step)
    by_uid = {a["uid"]: a for a in s["amendements"]}
    parents = {a["parent_uid"] for a in s["amendements"] if a["parent_uid"]}
    ordered = sorted(
        s["amendements"], key=lambda x: (x["sort"] != "Adopté", x["tri_amendement"] or "")
    )
    articles = [number_key(a["numero"]) for a in s["entree"]["articles"] if a["numero"] is not None]
    return {
        "titre": s["titre"],
        "entree": s["entree"]["ref"],
        "articles": list(dict.fromkeys(articles)),
        "amendements": [
            {k: x[k] for k in ("uid", "numero", "sort", "article_vise", "parent_uid")}
            | {
                "article": targeted_number(x),
                "parent_numero": by_uid[p]["numero"] if (p := x["parent_uid"]) in by_uid else None,
                "a_sous_amendements": x["uid"] in parents,
            }
            for x in ordered
        ],
    }


@app.get("/api/simple/projection")
def simple_projection(version: str, step: str, uid: str):
    """Texte d'entrée, amendement (et sous-amendement éventuel) et texte prédit, par alinéa."""
    s = step_of(step)
    by_uid = {a["uid"]: a for a in s["amendements"]}
    if uid not in by_uid:
        raise HTTPException(404, "amendement inconnu")
    chosen = by_uid[uid]
    parent = by_uid.get(chosen["parent_uid"] or "")
    main_am, sub_am = (parent, chosen) if parent else (chosen, None)
    children = sorted(
        (a for a in s["amendements"] if a["parent_uid"] == main_am["uid"]),
        key=lambda x: (x["sort"] != "Adopté", x["tri_amendement"] or ""),
    )
    known = {number_key(a["numero"]) for a in s["entree"]["articles"] if a["numero"] is not None}
    target = targeted_number(main_am)
    before = article_lines(s["entree"]["articles"], target, known) if target else []
    after = article_lines(single_prediction(version, step, uid), target, known)
    entree_lines, predit_lines = compare_lines(before, after)
    return {
        "article": target,
        "article_vise": main_am["article_vise"],
        "cree": target is None,
        "supprime": bool(before) and not after,
        "inchange": [normalize(x) for x in before] == [normalize(x) for x in after],
        "entree": entree_lines,
        "predit": predit_lines,
        "amendement": serialize_amendement(main_am),
        "sous_amendement": serialize_amendement(sub_am) if sub_am else None,
        "sous_amendements": [
            {"uid": c["uid"], "numero": c["numero"], "sort": c["sort"]} for c in children
        ],
    }
