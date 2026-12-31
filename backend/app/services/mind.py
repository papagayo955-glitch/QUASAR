"""What the application knows about a person's intellectual life, and what it suggests from it.

Inferred interests are computed from activity each time and never stored. Beliefs are only what the person saved.
"""

import re
from collections import Counter, defaultdict
from collections.abc import Iterable
from datetime import date, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..knowledge.concepts import EDGES, NODES, ref_url
from ..knowledge.exercises import ARGUMENTS, ITEMS
from ..knowledge.mechanisms import DOMAIN_CONCEPTS
from ..knowledge.questions import DIMENSIONS, QUESTIONS
from ..knowledge.resources import BY_KEY as BY_RESOURCE
from ..knowledge.resources import CHECKED, RESOURCES, Resource
from ..models import (
    Attempt,
    ConceptState,
    Dialogue,
    HiddenInference,
    IntellectState,
    LibraryItem,
    MemoryItem,
    NewsState,
    Note,
    Position,
)
from .common import L
from .search import Doc, Index
from .taxonomy import norm

CATEGORIES = ("positions", "questions", "interests", "reading", "formats", "ambitions", "learning", "conversations")
EDGE_NAMES: dict[str, tuple[str, str]] = {
    "influence": ("Historical influence", "Influence historique"), "response": ("Reply or criticism", "Réponse ou critique"), "holds": ("Main source of the idea", "Source principale de l'idée"),
    "part": ("Part of a larger question", "Partie d'une question plus large"), "contrast": ("Rival answer", "Réponse rivale"), "similar": ("Conceptual similarity only", "Ressemblance conceptuelle seulement"),
    "mine": ("Your own link", "Votre propre lien"), "about": ("You linked it to this", "Rattaché par vous"),
}


def name(k: str, lang: str) -> str:
    return NODES[k][2 if lang == "fr" else 1]


_ALIAS = {"avicenna": "ibn_sina", "avicenne": "ibn_sina", "averroes": "ibn_rushd", "algazel": "ghazali", "scepticism": "skepticism", "materialism": "physicalism", "materialisme": "physicalism", "utilitarianism": "consequentialism",
          "utilitarisme": "consequentialism", "turing": "machine_mind", "inequality": "equality", "inegalite": "equality", "paradigms": "paradigm", "nozick": "libertarianism", "epictetus": "stoicism", "epictete": "stoicism"}


def mentioned(text: str) -> list[str]:
    t = f" {norm(text)} "
    found = []
    for k, n in NODES.items():
        for label in (n[1], n[2]):
            full = norm(re.sub(r"\(.*?\)", "", label)).strip(" ?")
            last = full.split()[-1]
            if re.search(rf"\b{re.escape(full)}\b", t) or (n[0] == "person" and len(last) > 3 and re.search(rf"\b{re.escape(last)}\b", t)):
                found.append((t.find(last), k))
                break
    found += [(t.find(a), k) for a, k in _ALIAS.items() if re.search(rf"\b{a}\b", t)]
    return list(dict.fromkeys(k for _, k in sorted(found)))


def concept_view(k: str, lang: str) -> dict[str, Any]:
    kind, en, fr, years, field, sen, sfr, ref = NODES[k]
    return {"key": k, "kind": kind, "name": fr if lang == "fr" else en, "years": years, "field": field, "field_name": DIMENSIONS[field][lang == "fr"], "summary": sfr if lang == "fr" else sen, "source": ref_url(ref)}


def neighbours(k: str) -> set[str]:
    return {b if a == k else a for a, b, *_ in EDGES if k in (a, b)}


class Mind:
    """One read of the person's private rows, respecting the memory categories they turned off."""

    def __init__(self, db: Session, uid: int, lang: str) -> None:
        self.db, self.uid, self.lang = db, uid, lang
        st = db.get(IntellectState, uid)
        self.state = st
        self.consent = bool(st and st.consent_at)
        off = set(st.memory_off) if st else set()
        self.on = {c: c not in off for c in CATEGORIES}

        def rows(m: Any) -> list[Any]:
            return list(db.scalars(select(m).where(m.user_id == uid))) if self.consent else []
        self.positions: list[Position] = sorted(rows(Position), key=lambda p: p.updated_at, reverse=True)
        self.dialogues: list[Dialogue] = rows(Dialogue)
        self.items: list[LibraryItem] = sorted(rows(LibraryItem), key=lambda i: i.added_at, reverse=True)
        self.notes: list[Note] = sorted(rows(Note), key=lambda n: n.created_at, reverse=True)
        self.attempts: list[Attempt] = rows(Attempt)
        self.states: dict[str, ConceptState] = {s.concept: s for s in rows(ConceptState)}
        self.memory: list[MemoryItem] = rows(MemoryItem)
        self.hidden = {h.key for h in rows(HiddenInference)}

    # ---- interests
    def weights(self) -> dict[str, tuple[float, list[str]]]:
        """Concept -> (strength, reasons in words). Reasons are shown to the person."""
        w: dict[str, float] = defaultdict(float)
        why: dict[str, list[str]] = defaultdict(list)

        def add(keys: Iterable[str], x: float, reason: str) -> None:
            for k in keys:
                if k in NODES:
                    w[k] += x
                    if reason not in why[k]:
                        why[k].append(reason)
        if self.on["interests"]:
            for k, s in self.states.items():
                add([k], min(s.views, 4) * 0.5, L(self.lang, "you opened it", "vous l'avez consulté"))
            for n in self.notes:
                add(n.concepts, 1, L(self.lang, "you wrote notes on it", "vous avez pris des notes dessus"))
        for x in self.memory:
            if x.category in ("learning", "ambitions", "interests") and self.on[x.category]:
                add(mentioned(x.text), 3, L(self.lang, "you told the app about it", "vous l'avez indiqué à l'application"))
        if self.on["reading"]:
            for i in self.items:
                add(i.concepts, 1.5, L(self.lang, f"\"{i.title}\" is in your library", f"« {i.title} » est dans votre bibliothèque"))
        if self.on["questions"]:
            for d in self.dialogues:
                last = next((t for t in reversed(d.turns) if t["role"] == "assistant" and t.get("concepts")), None)
                if last:
                    add(last["concepts"], 1.2, L(self.lang, "it came up in your worldview conversation", "c'est apparu dans votre conversation sur votre vision du monde"))
        if self.on["positions"]:
            for p in self.positions:
                add(p.concepts, 1, L(self.lang, "it relates to a position you saved", "c'est lié à une position que vous avez enregistrée"))
        return {k: (v, why[k]) for k, v in w.items() if f"concept:{k}" not in self.hidden}

    def interests(self, limit: int = 12) -> list[dict[str, Any]]:
        ws = sorted(self.weights().items(), key=lambda kv: -kv[1][0])[:limit]
        return [{"key": k, "name": name(k, self.lang), "reasons": r, "basis": "inferred"} for k, (_, r) in ws]

    def domains(self) -> Counter[str]:
        """News categories that touch what the person explores."""
        ws, c = self.weights(), Counter[str]()
        for d, keys in DOMAIN_CONCEPTS.items():
            c[d] = round(sum(ws[k][0] for k in keys if k in ws), 2)  # type: ignore[assignment]
        return +c

    def explored(self) -> set[str]:
        return {k for k, s in self.states.items() if s.views} | {c for n in self.notes for c in n.concepts} | {c for i in self.items if i.status in ("reading", "done") for c in i.concepts}

    # ---- gaps and progress
    def gaps(self, limit: int = 5) -> list[dict[str, Any]]:
        seen, out = self.explored(), []
        for i in self.items:
            r = BY_RESOURCE.get(i.catalogue_key)
            if r and i.status == "done" and r.versus and not any(x.catalogue_key in r.versus for x in self.items):
                other = BY_RESOURCE[r.versus[0]]
                out.append({"key": other.concepts[0], "name": other.title, "resource": other.key,
                            "why": L(self.lang, f"You finished \"{r.title}\" but have nothing from the other side.", f"Vous avez terminé « {r.title} » sans rien du point de vue opposé.")})
        near = Counter(n for k in seen for n in neighbours(k) if n not in seen)
        for k, n in near.most_common():
            if n < 2 or len(out) >= limit:
                break
            via = [name(s, self.lang) for s in seen if k in neighbours(s)][:3]
            out.append({"key": k, "name": name(k, self.lang), "resource": "", "why": L(self.lang, f"It connects ideas you have explored: {', '.join(via)}.", f"Cela relie des idées que vous avez explorées : {', '.join(via)}.")})
        return out[:limit]

    def progress(self, today: date) -> dict[str, Any]:
        days = {x.date() for x in [*(n.created_at for n in self.notes), *(a.at for a in self.attempts), *(d.created_at for d in self.dialogues), *(i.added_at for i in self.items), *(s.last_at for s in self.states.values())]}
        weeks = [{"start": (today - timedelta(days=today.weekday() + 7 * k)).isoformat(), "days": sum(0 <= (d - (today - timedelta(days=today.weekday() + 7 * k))).days < 7 for d in days)} for k in range(7, -1, -1)]
        seen = self.explored()
        areas = [{"key": k, "name": v[self.lang == "fr"], "concepts": sum(NODES[c][4] == k for c in seen), "of": sum(n[4] == k for n in NODES.values()),
                  "questions": sum(d.dimension == k and d.status == "done" for d in self.dialogues), "questions_of": sum(q.dimension == k for q in QUESTIONS)} for k, v in DIMENSIONS.items()]
        right = [a for a in self.attempts if a.exercise.startswith("f")]
        return {"areas": areas, "weeks": weeks, "books_done": [{"id": i.id, "title": i.title, "finished_on": i.finished_on.isoformat() if i.finished_on else None} for i in self.items if i.status == "done"],
                "understood": [{"key": k, "name": name(k, self.lang)} for k, s in self.states.items() if s.understood], "explored": len(seen),
                "questions_done": sum(d.status == "done" for d in self.dialogues), "exercises": len({a.exercise for a in self.attempts}), "exercises_of": len(ITEMS) + len(ARGUMENTS),
                "fallacies": {"tried": len(right), "right": sum(a.understood == "yes" for a in right)}, "gaps": self.gaps()}

    # ---- recommendations
    def resource_view(self, r: Resource, why: str = "") -> dict[str, Any]:
        fr = self.lang == "fr"
        have = next((i for i in self.items if i.catalogue_key == r.key), None)
        qs = [q for q in QUESTIONS if any(set(x.concepts) & set(r.concepts) for x in q.lenses)]
        known = [c for c in r.concepts if c in self.explored()] or list(r.concepts)
        return {"key": r.key, "kind": r.kind, "title": r.title, "authors": r.authors, "year": r.year, "url": r.url, "level": r.level, "checked": CHECKED,
                "why": why, "learn": r.learn_fr if fr else r.learn_en, "before": r.before_fr if fr else r.before_en,
                "connects": [{"key": c, "name": name(c, self.lang)} for c in known[:4]], "versus": [{"key": v, "title": BY_RESOURCE[v].title, "authors": BY_RESOURCE[v].authors} for v in r.versus],
                "questions": [q.fr if fr else q.en for q in qs[:2]], "item_id": have.id if have else None}

    def recommend(self, limit: int = 6, kind: str = "") -> list[dict[str, Any]]:
        ws = self.weights()
        have = {i.catalogue_key for i in self.items if i.catalogue_key}
        done = {i.catalogue_key for i in self.items if i.status == "done"}
        fmt = {m.text.lower() for m in self.memory if m.category == "formats"} if self.on["formats"] else set()
        scored = []
        for r in RESOURCES:
            if r.key in have or (kind and r.kind != kind):
                continue
            hit = sorted((c for c in r.concepts if c in ws), key=lambda c: -ws[c][0])
            s = sum(ws[c][0] for c in hit) / (len(r.concepts) ** 0.5)
            opp = next((d for d in done if r.key in BY_RESOURCE[d].versus), None) if done else None
            s += (3 if opp else 0) + (0.8 if any(r.kind in f for f in fmt) else 0) - 0.3 * (r.level - 1) * (len(done) < 3) + (0.2 if r.level == 1 else 0)
            if opp:
                why = L(self.lang, f"It argues against \"{BY_RESOURCE[opp].title}\", which you finished.", f"Il s'oppose à « {BY_RESOURCE[opp].title} », que vous avez terminé.")
            elif hit:
                why = L(self.lang, f"It treats {name(hit[0], self.lang)}: {ws[hit[0]][1][0]}.", f"Il traite de {name(hit[0], self.lang)} : {ws[hit[0]][1][0]}.")
            else:
                why = L(self.lang, "A starting point. It is not based on anything about you yet.", "Un point de départ. Il ne s'appuie encore sur rien vous concernant.")
            scored.append((s, r, why))
        scored.sort(key=lambda x: (-x[0], x[1].level, x[1].title))
        # At most two per field, and a rival of the first choice is kept in the list: agreement is not the aim.
        out: list[tuple[Resource, str]] = []
        fields: Counter[str] = Counter()
        for _, r, why in scored:
            f = NODES[r.concepts[0]][4]
            if fields[f] < 2:
                out.append((r, why))
                fields[f] += 1
            if len(out) == limit:
                break
        if out and not kind:
            first = out[0][0]
            rival = next((BY_RESOURCE[v] for v in first.versus if v not in have), None)
            if rival and rival not in [r for r, _ in out]:
                out[-1 if len(out) == limit else len(out):] = [(rival, L(self.lang, f"It argues against \"{first.title}\", suggested above.", f"Il s'oppose à « {first.title} », proposé plus haut."))]
        return [self.resource_view(r, w) for r, w in out]

    def pathway(self, concept: str) -> dict[str, Any]:
        """From the reference article, through easier texts, to a rival view and an exercise."""
        steps: list[dict[str, Any]] = [{"type": "article", "title": name(concept, self.lang), "url": ref_url(NODES[concept][7]), "text": concept_view(concept, self.lang)["summary"]}]
        mine = sorted((r for r in RESOURCES if concept in r.concepts), key=lambda r: r.level)[:3]
        steps += [{"type": "resource", **self.resource_view(r, L(self.lang, "It treats this subject directly.", "Il traite directement ce sujet."))} for r in mine]
        rival = next((BY_RESOURCE[v] for r in mine for v in r.versus if BY_RESOURCE[v] not in mine), None)
        if rival:
            steps.append({"type": "resource", **self.resource_view(rival, L(self.lang, "It argues another way.", "Il défend un autre point de vue."))})
        ex = next((a for a in ARGUMENTS if concept in a.concepts), None)
        if ex:
            steps.append({"type": "exercise", "key": ex.key, "title": ex.title_fr if self.lang == "fr" else ex.title_en})
        q = next((q for q in QUESTIONS if any(concept in x.concepts for x in q.lenses)), None)
        if q:
            steps.append({"type": "question", "key": q.key, "title": q.fr if self.lang == "fr" else q.en})
        return {"concept": concept_view(concept, self.lang), "steps": steps}


# ---------------------------------------------------------------- one index over reference and private texts
def static_docs() -> list[Doc]:
    """Both languages in each document, so that a French query finds an English work."""
    return [Doc(f"concept:{k}", f"{n[5]} {n[6]}", f"{n[1]} {n[2]}") for k, n in NODES.items()] + \
           [Doc(f"resource:{r.key}", f"{r.authors} {r.learn_en} {r.learn_fr} {' '.join(NODES[c][1] + ' ' + NODES[c][2] for c in r.concepts)}", r.title) for r in RESOURCES] + \
           [Doc(f"question:{q.key}", f"{q.en} {q.fr} {' '.join(x.en + ' ' + x.fr for x in q.lenses)}") for q in QUESTIONS]


def private_docs(m: Mind) -> list[Doc]:
    def names(cs: list[str]) -> str:
        return " ".join(f"{NODES[c][1]} {NODES[c][2]}" for c in cs if c in NODES)
    return [Doc(f"note:{n.id}", f"{n.text} {names(n.concepts)}") for n in m.notes] + [Doc(f"position:{p.id}", f"{p.statement} {names(p.concepts)}", p.topic) for p in m.positions] + \
           [Doc(f"item:{i.id}", f"{i.authors} {i.author_argument} {i.reflection} {names(i.concepts)}", i.title) for i in m.items]


def index(m: Mind, extra: list[Doc] | None = None) -> Index:
    return Index(static_docs() + private_docs(m) + (extra or []))


def describe(m: Mind, ref: str) -> dict[str, str]:
    """Title and link for any node of the graph."""
    kind, _, k = ref.partition(":")
    if kind == "concept" and k in NODES:
        return {"ref": ref, "type": NODES[k][0], "title": name(k, m.lang), "text": concept_view(k, m.lang)["summary"], "href": f"/knowledge?concept={k}"}
    if kind == "resource" and k in BY_RESOURCE:
        r = BY_RESOURCE[k]
        return {"ref": ref, "type": r.kind, "title": r.title, "text": f"{r.authors}. {r.learn_fr if m.lang == 'fr' else r.learn_en}", "href": r.url}
    if kind == "question":
        q = next(q for q in QUESTIONS if q.key == k)
        return {"ref": ref, "type": "question", "title": q.fr if m.lang == "fr" else q.en, "text": "", "href": f"/worldview?question={k}"}
    if kind == "note" and (n := next((n for n in m.notes if str(n.id) == k), None)):
        return {"ref": ref, "type": "note", "title": n.text[:90], "text": n.text, "href": f"/library{'?item=' + str(n.item_id) if n.item_id else ''}"}
    if kind == "position" and (p := next((p for p in m.positions if str(p.id) == k), None)):
        return {"ref": ref, "type": "position", "title": p.statement[:90], "text": p.topic, "href": "/worldview?view=profile"}
    if kind == "item" and (i := next((i for i in m.items if str(i.id) == k), None)):
        return {"ref": ref, "type": "library", "title": i.title, "text": i.authors, "href": f"/library?item={i.id}"}
    return {}


def graph(m: Mind, center: str, depth: int, links: list[Any], events: list[dict[str, Any]]) -> dict[str, Any]:
    """Nodes and edges around `center`, or the whole map when it is empty."""
    edges: list[dict[str, Any]] = [{"a": f"concept:{a}", "b": f"concept:{b}", "type": t, "name": EDGE_NAMES[t][m.lang == "fr"], "why": fr if m.lang == "fr" else en, "source": ref_url(ref), "id": None} for a, b, t, en, fr, ref in EDGES]
    own = [("note", n.id, n.concepts) for n in m.notes] + [("position", p.id, p.concepts) for p in m.positions] + [("item", i.id, i.concepts) for i in m.items]
    edges += [{"a": f"{k}:{i}", "b": f"concept:{c}", "type": "about", "name": EDGE_NAMES["about"][m.lang == "fr"], "why": "", "source": "", "id": None} for k, i, cs in own for c in cs if c in NODES]
    edges += [{"a": x.a, "b": x.b, "type": "mine", "name": EDGE_NAMES["mine"][m.lang == "fr"], "why": x.explanation, "source": "", "id": x.id} for x in links]
    ev = {f"event:{e['id']}": {"ref": f"event:{e['id']}", "type": "news", "title": e["title"], "text": e["summary"][:300], "href": f"/observatory?event={e['id']}"} for e in events}
    around: dict[str, set[str]] = defaultdict(set)
    for e in edges:
        around[e["a"]].add(e["b"])
        around[e["b"]].add(e["a"])
    if center:
        keep, front = {center}, {center}
        for _ in range(depth):
            front = {n for f in front for n in around[f]} - keep
            keep |= front
    else:
        keep = {f"concept:{k}" for k in NODES} | set(around)
    group = communities(around)
    seen, nodes = m.explored(), []
    for r in sorted(keep):
        d = ev.get(r) or describe(m, r)
        if d:
            nodes.append({**d, "group": group.get(r, r), "degree": len(around[r]), "explored": r.startswith("concept:") and r[8:] in seen, "own": not r.startswith(("concept:", "event:"))})
    have = {n["ref"] for n in nodes}
    titles = {n["ref"]: n["title"] for n in nodes}
    sizes = Counter(n["group"] for n in nodes)
    return {"nodes": nodes, "edges": [e for e in edges if e["a"] in have and e["b"] in have],
            "clusters": [{"key": g, "name": titles.get(g) or describe(m, g).get("title", ""), "size": n} for g, n in sizes.most_common() if n > 1]}


def communities(around: dict[str, set[str]]) -> dict[str, str]:
    """Label propagation: each node takes the most common label among its neighbours until nothing moves. Clusters are named after their best-connected member."""
    lab = {n: n for n in around}
    order = sorted(around, key=lambda n: (-len(around[n]), n))
    for _ in range(12):
        moved = False
        for n in order:
            c = Counter(lab[x] for x in around[n])
            best = max(c.items(), key=lambda kv: (kv[1], kv[0] == lab[n], kv[0]))[0] if c else lab[n]
            if best != lab[n]:
                lab[n], moved = best, True
        if not moved:
            break
    members: dict[str, list[str]] = defaultdict(list)
    for n, g in lab.items():
        members[g].append(n)
    return {n: max(ns, key=lambda x: (x.startswith("concept:"), len(around[x]), x)) for ns in members.values() for n in ns}


def followed(db: Session, uid: int) -> list[int]:
    return list(db.scalars(select(NewsState.event_id).where(NewsState.user_id == uid, NewsState.state == "following")))
