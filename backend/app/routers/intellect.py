"""Worldview, library, exercises, memory, knowledge map and companion. Everything that stores ideas needs the person's consent first."""

from datetime import date
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, select

from ..config import get_settings
from ..db import Base
from ..deps import Ctx
from ..knowledge.concepts import EDGES, NODES, ref_name, ref_url
from ..knowledge.exercises import ARGUMENTS, FALLACIES, ITEMS
from ..knowledge.exercises import BY_KEY as BY_EXERCISE
from ..knowledge.questions import BY_KEY, DIMENSIONS, QUESTIONS, lens
from ..knowledge.resources import BY_KEY as BY_RESOURCE
from ..models import (
    Attempt,
    CompanionMessage,
    ConceptState,
    Dialogue,
    Event,
    GraphLink,
    HiddenInference,
    IntellectState,
    LibraryItem,
    MemoryItem,
    Note,
    Position,
    PositionRevision,
    now,
)
from ..services import companion, lookup, mind, news, reasoning, worldview
from ..services.common import L
from ..services.llm import AIUnavailable
from ..services.reports import zip_files
from .finance import own

router = APIRouter(tags=["intellect"])


class Ideas(Ctx):
    """A private endpoint that also needs consent."""

    def __init__(self, c: Ctx = Depends()):
        self.db, self.user, self.today, self.lang = c.db, c.user, c.today, c.lang
        st = c.db.get(IntellectState, c.user.id)
        if not st or not st.consent_at:
            raise HTTPException(409, "Turn on the Intelligence profile first.")
        self.state = st

    @property
    def ai(self) -> bool:
        return get_settings().ai_configured and bool(self.user.settings.get("ai_intellect"))


def check_concepts(keys: list[str]) -> list[str]:
    return list(dict.fromkeys(k for k in keys if k in NODES))


# ---------------------------------------------------------------- consent, memory
@router.get("/intellect")
def state(c: Ctx = Depends()) -> dict[str, Any]:
    st = c.db.get(IntellectState, c.user.id)
    return {"consent_at": st.consent_at.isoformat() if st and st.consent_at else None, "memory_off": st.memory_off if st else [], "categories": list(mind.CATEGORIES),
            "ai": get_settings().ai_configured and bool(c.user.settings.get("ai_intellect")), "ai_configured": get_settings().ai_configured}


@router.post("/intellect/consent", status_code=204)
def consent(c: Ctx = Depends()) -> None:
    st = c.db.get(IntellectState, c.user.id)
    if not st:
        st = IntellectState(user_id=c.user.id)
        c.db.add(st)
    st.consent_at = st.consent_at or now()
    c.db.commit()


class DeleteAll(BaseModel):
    confirm: Literal["DELETE"]


@router.post("/intellect/delete", status_code=204)
def delete_all(body: DeleteAll, c: Ctx = Depends()) -> None:
    """Erases the whole intellect schema for this person, consent included. Finances are untouched."""
    for t in reversed(Base.metadata.sorted_tables):
        if t.schema == "intellect" and "user_id" in t.c:
            c.db.execute(delete(t).where(t.c.user_id == c.user.id))
    c.db.commit()


@router.get("/intellect/export")
def export(c: Ctx = Depends()) -> Response:
    import json

    from .auth import export_all
    data = {k: v for k, v in export_all(c.db, c.user).items() if k.startswith("intellect.")}
    return Response(zip_files({f"{k}.json": json.dumps(v, default=str, ensure_ascii=False, indent=1).encode() for k, v in data.items()}), media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="intellectual-profile-{date.today()}.zip"'})


@router.get("/memory")
def memory(c: Ideas = Depends()) -> dict[str, Any]:
    m = mind.Mind(c.db, c.user.id, c.lang)
    return {"items": [{"id": i.id, "category": i.category, "basis": i.basis, "text": i.text, "created_at": i.created_at.isoformat()} for i in sorted(m.memory, key=lambda i: i.id)],
            "interests": m.interests(20), "hidden": [{"key": h[8:], "name": mind.name(h[8:], c.lang)} for h in m.hidden if h[8:] in NODES], "switches": m.on,
            "counts": {"positions": len(m.positions), "questions": len(m.dialogues), "reading": len(m.items), "notes": len(m.notes),
                       "conversations": len(list(c.db.scalars(select(CompanionMessage.id).where(CompanionMessage.user_id == c.user.id))))}}


class MemoryIn(BaseModel):
    category: Literal["interests", "formats", "ambitions", "learning", "other"]
    text: str = Field(min_length=1, max_length=600)


@router.post("/memory", status_code=201)
def add_memory(body: MemoryIn, c: Ideas = Depends()) -> dict[str, int]:
    i = MemoryItem(user_id=c.user.id, **body.model_dump())
    c.db.add(i)
    c.db.commit()
    return {"id": i.id}


@router.put("/memory/{id_}", status_code=204)
def edit_memory(id_: int, body: MemoryIn, c: Ideas = Depends()) -> None:
    i = own(c.db, MemoryItem, id_, c.user.id)
    i.category, i.text, i.basis = body.category, body.text, "corrected"
    c.db.commit()


@router.delete("/memory/{id_}", status_code=204)
def delete_memory(id_: int, c: Ideas = Depends()) -> None:
    c.db.delete(own(c.db, MemoryItem, id_, c.user.id))
    c.db.commit()


class HideIn(BaseModel):
    concept: str
    hidden: bool


@router.put("/memory-inferred", status_code=204)
def hide_interest(body: HideIn, c: Ideas = Depends()) -> None:
    if body.concept not in NODES:
        raise HTTPException(404, "Not found.")
    k = (c.user.id, f"concept:{body.concept}")
    have = c.db.get(HiddenInference, k)
    if body.hidden and not have:
        c.db.add(HiddenInference(user_id=k[0], key=k[1]))
    elif have and not body.hidden:
        c.db.delete(have)
    c.db.commit()


class SwitchIn(BaseModel):
    category: str
    on: bool


@router.put("/memory-switch", status_code=204)
def switch(body: SwitchIn, c: Ideas = Depends()) -> None:
    if body.category not in mind.CATEGORIES:
        raise HTTPException(422, "Unknown category.")
    c.state.memory_off = sorted({*c.state.memory_off} - {body.category} if body.on else {*c.state.memory_off, body.category})
    c.db.commit()


# ---------------------------------------------------------------- worldview conversation
@router.get("/worldview")
def overview(c: Ideas = Depends()) -> dict[str, Any]:
    rows = list(c.db.scalars(select(Dialogue).where(Dialogue.user_id == c.user.id).order_by(Dialogue.id.desc())))
    current = next((d for d in rows if d.status == "open"), None)
    i = c.lang == "fr"
    return {"current": worldview.dialogue_view(current, c.lang) if current else None, "past": [worldview.dialogue_view(d, c.lang) for d in rows if d is not current],
            "dimensions": [{"key": k, "name": v[i], "done": sum(d.dimension == k and d.status == "done" for d in rows), "of": sum(q.dimension == k for q in QUESTIONS)} for k, v in DIMENSIONS.items()], "mode": "ai" if c.ai else "local"}


class NextIn(BaseModel):
    dimension: str = ""
    question: str = ""


@router.post("/worldview/next")
def next_question(body: NextIn, c: Ideas = Depends()) -> dict[str, Any]:
    """Opens a question. An unanswered open one is dropped; an answered one is kept as done."""
    for d in c.db.scalars(select(Dialogue).where(Dialogue.user_id == c.user.id, Dialogue.status == "open")):
        if d.turns:
            d.status = "done"
        else:
            d.status = "skipped"
    c.db.flush()
    q = BY_KEY.get(body.question) if body.question else worldview.pick(c.db, c.user.id, body.dimension if body.dimension in DIMENSIONS else "", c.today.toordinal())
    if not q:
        c.db.commit()
        return {"dialogue": None}
    d = Dialogue(user_id=c.user.id, question_key=q.key, dimension=q.dimension, turns=[])
    c.db.add(d)
    c.db.commit()
    return {"dialogue": worldview.dialogue_view(d, c.lang)}


class AnswerIn(BaseModel):
    text: str = Field(min_length=1, max_length=6000)


@router.post("/worldview/{id_}/answer")
def answer(id_: int, body: AnswerIn, c: Ideas = Depends()) -> dict[str, Any]:
    d = own(c.db, Dialogue, id_, c.user.id)
    if d.status != "open":
        raise HTTPException(409, "This question is closed. Open it again to continue.")
    turn = worldview.respond(c.db, d, body.text, c.lang, c.ai)
    stamp = now().isoformat()
    d.turns = [*d.turns, {"role": "user", "text": body.text, "at": stamp}, {**turn, "at": stamp}]
    c.db.commit()
    return worldview.dialogue_view(d, c.lang)


@router.post("/worldview/{id_}/close")
def close(id_: int, c: Ideas = Depends()) -> dict[str, Any]:
    d = own(c.db, Dialogue, id_, c.user.id)
    if not d.turns:
        raise HTTPException(409, "Nothing has been answered yet.")
    d.status = "done"
    c.db.commit()
    return worldview.draft(d, c.lang)


@router.delete("/worldview/{id_}", status_code=204)
def delete_dialogue(id_: int, c: Ideas = Depends()) -> None:
    c.db.delete(own(c.db, Dialogue, id_, c.user.id))
    c.db.commit()


# ---------------------------------------------------------------- profile
class PositionIn(BaseModel):
    dimension: str
    topic: str = Field(min_length=1, max_length=300)
    statement: str = Field(min_length=1, max_length=4000)
    status: Literal["confirmed", "tentative", "interest", "hypothetical", "unresolved"] = "tentative"
    confidence: Literal["low", "medium", "high", "unstated"] = "unstated"
    supporting: list[str] = Field(default_factory=list, max_length=12)
    counter: list[str] = Field(default_factory=list, max_length=12)
    concepts: list[str] = Field(default_factory=list, max_length=12)
    open_questions: list[str] = Field(default_factory=list, max_length=12)
    knowledge_level: Literal["exploring", "familiar", "studied"] = "exploring"
    question_key: str = ""
    lens: str = ""
    reason: str = Field("", max_length=500)


FIELDS = ("dimension", "topic", "statement", "status", "confidence", "supporting", "counter", "concepts", "open_questions", "knowledge_level")


def position_view(c: Ctx, p: Position) -> dict[str, Any]:
    revs = c.db.scalars(select(PositionRevision).where(PositionRevision.position_id == p.id).order_by(PositionRevision.id.desc()))
    x = lens(BY_KEY[p.question_key], p.lens) if p.question_key in BY_KEY and p.lens else None
    return {"id": p.id, **{f: getattr(p, f) for f in FIELDS}, "dimension_name": DIMENSIONS[p.dimension][c.lang == "fr"], "question_key": p.question_key, "lens": p.lens, "reading": worldview.label(x, c.lang) if x else "",
            "traditions": [{"key": k, "name": mind.name(k, c.lang)} for k in p.concepts if k in NODES], "created_at": p.created_at.isoformat(), "updated_at": p.updated_at.isoformat(),
            "history": [{"at": r.at.isoformat(), "before": r.before, "reason": r.reason} for r in revs]}


@router.get("/positions")
def positions(c: Ideas = Depends()) -> list[dict[str, Any]]:
    return [position_view(c, p) for p in c.db.scalars(select(Position).where(Position.user_id == c.user.id).order_by(Position.updated_at.desc()))]


def _clean(body: PositionIn) -> dict[str, Any]:
    if body.dimension not in DIMENSIONS:
        raise HTTPException(422, "Unknown area.")
    return {**body.model_dump(include=set(FIELDS)), "concepts": check_concepts(body.concepts)}


@router.post("/positions", status_code=201)
def add_position(body: PositionIn, c: Ideas = Depends()) -> dict[str, Any]:
    p = Position(user_id=c.user.id, **_clean(body), question_key=body.question_key if body.question_key in BY_KEY else "", lens=body.lens[:40])
    c.db.add(p)
    c.db.commit()
    return position_view(c, p)


@router.put("/positions/{id_}")
def edit_position(id_: int, body: PositionIn, c: Ideas = Depends()) -> dict[str, Any]:
    p = own(c.db, Position, id_, c.user.id)
    new = _clean(body)
    before = {f: getattr(p, f) for f in FIELDS if getattr(p, f) != new[f]}
    if before:
        c.db.add(PositionRevision(user_id=c.user.id, position_id=p.id, before=before, reason=body.reason))
        for f, v in new.items():
            setattr(p, f, v)
        p.lens = body.lens[:40]
        p.updated_at = now()
        c.db.commit()
    return position_view(c, p)


@router.delete("/positions/{id_}", status_code=204)
def delete_position(id_: int, c: Ideas = Depends()) -> None:
    c.db.delete(own(c.db, Position, id_, c.user.id))
    c.db.commit()


# ---------------------------------------------------------------- library
class ItemIn(BaseModel):
    kind: Literal["book", "paper", "essay", "course", "podcast", "documentary", "lecture", "article", "report"] = "book"
    title: str = Field(min_length=1, max_length=400)
    authors: str = Field("", max_length=300)
    year: int | None = Field(None, ge=-3000, le=2200)
    url: str = Field("", max_length=1000, pattern="^(https?://.*)?$")
    status: Literal["want", "reading", "done", "abandoned"] = "want"
    lists: list[str] = Field(default_factory=list, max_length=10)
    page: int = Field(0, ge=0, le=100000)
    pages: int | None = Field(None, ge=1, le=100000)
    concepts: list[str] = Field(default_factory=list, max_length=12)
    author_argument: str = Field("", max_length=20000)
    interpretation: str = Field("", max_length=20000)
    context: str = Field("", max_length=20000)
    reflection: str = Field("", max_length=20000)
    finished_on: date | None = None


def note_view(n: Note, lang: str) -> dict[str, Any]:
    return {"id": n.id, "item_id": n.item_id, "kind": n.kind, "text": n.text, "chapter": n.chapter, "page": n.page, "concepts": [{"key": k, "name": mind.name(k, lang)} for k in n.concepts if k in NODES], "resolved": n.resolved, "created_at": n.created_at.isoformat()}


def item_view(i: LibraryItem, lang: str, notes: list[Note] | None = None) -> dict[str, Any]:
    v = {f: getattr(i, f) for f in ("id", "kind", "title", "authors", "year", "url", "identifier", "verified_by", "catalogue_key", "status", "lists", "page", "pages", "author_argument", "interpretation", "context", "reflection")}
    return {**v, "concepts": [{"key": k, "name": mind.name(k, lang)} for k in i.concepts if k in NODES], "added_at": i.added_at.isoformat(), "finished_on": i.finished_on.isoformat() if i.finished_on else None,
            "progress": 1 if i.status == "done" else min(i.page / i.pages, 1) if i.pages else None, "notes": [note_view(n, lang) for n in notes or []]}


@router.get("/library")
def library(c: Ideas = Depends()) -> dict[str, Any]:
    m = mind.Mind(c.db, c.user.id, c.lang)
    by: dict[int | None, list[Note]] = {}
    for n in m.notes:
        by.setdefault(n.item_id, []).append(n)
    related = {}
    for i in m.items:
        r = BY_RESOURCE.get(i.catalogue_key)
        related[i.id] = [{"key": o.key, "title": o.title, "authors": o.authors, "url": o.url} for o in BY_RESOURCE.values() if o.key != i.catalogue_key and (o.key in (r.versus if r else ()) or set(o.concepts) & set(i.concepts))][:4]
    return {"items": [{**item_view(i, c.lang, by.get(i.id)), "related": related[i.id]} for i in m.items], "notes": [note_view(n, c.lang) for n in by.get(None, [])],
            "lists": sorted({x for i in m.items for x in i.lists}), "concepts": sorted(({"key": k, "name": mind.name(k, c.lang)} for k in NODES), key=lambda x: x["name"])}


class AddIn(ItemIn):
    title: str = Field("", max_length=400)
    catalogue_key: str = ""
    identifier: str = Field("", max_length=120)
    verified_by: Literal["", "Open Library", "Crossref"] = ""


@router.post("/library", status_code=201)
def add_item(body: AddIn, c: Ideas = Depends()) -> dict[str, Any]:
    d = body.model_dump()
    d["concepts"] = check_concepts(body.concepts)
    if body.catalogue_key:
        r = BY_RESOURCE.get(body.catalogue_key)
        if not r:
            raise HTTPException(404, "Not found.")
        if c.db.scalar(select(LibraryItem.id).where(LibraryItem.user_id == c.user.id, LibraryItem.catalogue_key == r.key)):
            raise HTTPException(409, "This is already in your library.")
        d |= {"kind": r.kind, "title": r.title, "authors": r.authors, "year": r.year, "url": r.url, "concepts": list(r.concepts), "verified_by": "Catalogue"}
    elif not body.title.strip():
        raise HTTPException(422, "Enter a title.")
    i = LibraryItem(user_id=c.user.id, **d)
    c.db.add(i)
    c.db.commit()
    return item_view(i, c.lang)


@router.put("/library/{id_}")
def edit_item(id_: int, body: ItemIn, c: Ideas = Depends()) -> dict[str, Any]:
    i = own(c.db, LibraryItem, id_, c.user.id)
    d = body.model_dump()
    d["concepts"] = check_concepts(body.concepts)
    if (d["title"], d["authors"], d["year"], d["url"]) != (i.title, i.authors, i.year, i.url):
        i.verified_by = ""  # the reference was changed by hand
    if d["status"] == "done" and not d["finished_on"]:
        d["finished_on"] = i.finished_on or c.today
    if d["status"] != "done":
        d["finished_on"] = None
    for k, v in d.items():
        setattr(i, k, v)
    c.db.commit()
    return item_view(i, c.lang)


@router.delete("/library/{id_}", status_code=204)
def delete_item(id_: int, c: Ideas = Depends()) -> None:
    c.db.delete(own(c.db, LibraryItem, id_, c.user.id))
    c.db.commit()


@router.get("/library/lookup")
def find(q: str, c: Ideas = Depends()) -> dict[str, Any]:
    if len(q.strip()) < 3:
        return {"items": [], "failed": []}
    return lookup.search(q.strip()[:200])


class NoteIn(BaseModel):
    item_id: int | None = None
    kind: Literal["note", "quote", "question", "reflection"] = "note"
    text: str = Field(min_length=1, max_length=10000)
    chapter: str = Field("", max_length=200)
    page: str = Field("", max_length=30)
    concepts: list[str] = Field(default_factory=list, max_length=12)
    resolved: bool = False


def _note(body: NoteIn, c: Ideas) -> dict[str, Any]:
    if body.item_id:
        own(c.db, LibraryItem, body.item_id, c.user.id)
    if body.kind == "quote" and (not body.item_id or not body.page.strip()):
        raise HTTPException(422, "A quotation needs a work and a page number.")
    return {**body.model_dump(), "concepts": check_concepts(body.concepts)}


@router.post("/notes", status_code=201)
def add_note(body: NoteIn, c: Ideas = Depends()) -> dict[str, Any]:
    n = Note(user_id=c.user.id, **_note(body, c))
    c.db.add(n)
    c.db.commit()
    return note_view(n, c.lang)


@router.put("/notes/{id_}")
def edit_note(id_: int, body: NoteIn, c: Ideas = Depends()) -> dict[str, Any]:
    n = own(c.db, Note, id_, c.user.id)
    for k, v in _note(body, c).items():
        setattr(n, k, v)
    c.db.commit()
    return note_view(n, c.lang)


@router.delete("/notes/{id_}", status_code=204)
def delete_note(id_: int, c: Ideas = Depends()) -> None:
    c.db.delete(own(c.db, Note, id_, c.user.id))
    c.db.commit()


# ---------------------------------------------------------------- learning
@router.get("/learning")
def learning(c: Ideas = Depends(), kind: str = "") -> dict[str, Any]:
    m = mind.Mind(c.db, c.user.id, c.lang)
    return {"recommendations": m.recommend(8, kind), "progress": m.progress(c.today), "interests": m.interests(8)}


@router.get("/learning/pathway/{concept}")
def pathway(concept: str, c: Ideas = Depends()) -> dict[str, Any]:
    if concept not in NODES:
        raise HTTPException(404, "Not found.")
    return mind.Mind(c.db, c.user.id, c.lang).pathway(concept)


@router.get("/exercises")
def exercises(c: Ideas = Depends()) -> dict[str, Any]:
    fr = c.lang == "fr"
    mine: dict[str, Attempt] = {}
    for a in c.db.scalars(select(Attempt).where(Attempt.user_id == c.user.id).order_by(Attempt.id)):
        mine[a.exercise] = a

    def st(k: str) -> dict[str, Any]:
        return {"tried": k in mine, "understood": mine[k].understood if k in mine else ""}
    return {"fallacies": [{"key": f.key, "text": f.text_fr if fr else f.text_en, **st(f.key)} for f in ITEMS], "options": {k: v[fr] for k, v in FALLACIES.items()},
            "arguments": [{"key": a.key, "title": a.title_fr if fr else a.title_en, "passage": a.passage_fr if fr else a.passage_en, "hints": len(a.hints_en), **st(a.key)} for a in ARGUMENTS]}


@router.get("/exercises/{key}/hint/{n}")
def hint(key: str, n: int, c: Ideas = Depends()) -> dict[str, str]:
    a = next((a for a in ARGUMENTS if a.key == key), None)
    if not a or not 0 <= n < len(a.hints_en):
        raise HTTPException(404, "Not found.")
    return {"hint": (a.hints_fr if c.lang == "fr" else a.hints_en)[n]}


class AttemptIn(BaseModel):
    answer: str = Field("", max_length=40)
    premises: list[str] = Field(default_factory=list, max_length=8)
    conclusion: str = Field("", max_length=2000)
    weak: str = Field("", max_length=2000)


@router.post("/exercises/{key}")
def attempt(key: str, body: AttemptIn, c: Ideas = Depends()) -> dict[str, Any]:
    """Records the attempt first. The analysis comes back only with it."""
    x = BY_EXERCISE.get(key)
    fr = c.lang == "fr"
    if not x:
        raise HTTPException(404, "Not found.")
    out: dict[str, Any]
    if hasattr(x, "answer"):
        if body.answer not in FALLACIES:
            raise HTTPException(422, "Choose an answer.")
        right = body.answer == x.answer
        out = {"right": right, "answer": FALLACIES[x.answer][fr], "why": x.why_fr if fr else x.why_en}
        a = Attempt(user_id=c.user.id, exercise=key, answer={"answer": body.answer}, understood="yes" if right else "no")
    else:
        mine = [p for p in body.premises if p.strip()]
        if not mine or len(body.conclusion.strip()) < 5:
            raise HTTPException(422, "Write at least one premise and the conclusion before seeing the analysis.")
        out = {"premises": x.premises_fr if fr else x.premises_en, "conclusion": x.conclusion_fr if fr else x.conclusion_en, "weak": x.weak_fr if fr else x.weak_en,
               "concepts": [{"key": k, "name": mind.name(k, c.lang)} for k in x.concepts], "found": len(mine), "expected": len(x.premises_en)}
        a = Attempt(user_id=c.user.id, exercise=key, answer={"premises": mine, "conclusion": body.conclusion, "weak": body.weak})
    c.db.add(a)
    c.db.commit()
    return {**out, "attempt_id": a.id}


class SelfCheck(BaseModel):
    understood: Literal["yes", "partly", "no"]


@router.put("/attempts/{id_}", status_code=204)
def self_check(id_: int, body: SelfCheck, c: Ideas = Depends()) -> None:
    a = own(c.db, Attempt, id_, c.user.id)
    if a.exercise.startswith("f"):
        raise HTTPException(409, "This answer was already marked.")
    a.understood = body.understood
    c.db.commit()


# ---------------------------------------------------------------- knowledge map
def _links(c: Ideas) -> list[GraphLink]:
    return list(c.db.scalars(select(GraphLink).where(GraphLink.user_id == c.user.id)))


@router.get("/graph")
def graph(c: Ideas = Depends(), center: str = "", depth: int = 1) -> dict[str, Any]:
    m, links = mind.Mind(c.db, c.user.id, c.lang), _links(c)
    ids = {int(r[6:]) for x in links for r in (x.a, x.b) if r.startswith("event:") and r[6:].isdigit()}
    evs = [news.event_view(c.db, e) for e in c.db.scalars(select(Event).where(Event.id.in_(ids)))] if ids else []
    return mind.graph(m, center, min(max(depth, 1), 3), links, evs)


@router.get("/concepts/{key}")
def concept(key: str, c: Ideas = Depends()) -> dict[str, Any]:
    if key not in NODES:
        raise HTTPException(404, "Not found.")
    s = c.db.get(ConceptState, (c.user.id, key))
    if not s:
        s = ConceptState(user_id=c.user.id, concept=key, views=0)
        c.db.add(s)
    s.views, s.last_at = (s.views or 0) + 1, now()
    c.db.commit()
    m = mind.Mind(c.db, c.user.id, c.lang)
    fr = c.lang == "fr"
    rel = [{"key": b if a == key else a, "name": mind.name(b if a == key else a, c.lang), "type": t, "type_name": mind.EDGE_NAMES[t][fr], "outgoing": a == key, "why": wfr if fr else wen, "source": ref_url(r), "source_name": ref_name(r)} for a, b, t, wen, wfr, r in EDGES if key in (a, b)]
    near = [mind.describe(m, d.ref) for d, _ in mind.index(m).near(f"concept:{key}", 8, 0.3) if d.ref not in {f"concept:{x['key']}" for x in rel} and not d.ref.startswith("question:")]
    return {**mind.concept_view(key, c.lang), "source_name": ref_name(NODES[key][7]), "understood": s.understood, "views": s.views, "relations": rel, "near": [n for n in near if n][:5],
            "resources": [m.resource_view(r) for r in BY_RESOURCE.values() if key in r.concepts][:4], "notes": [note_view(n, c.lang) for n in m.notes if key in n.concepts][:10],
            "questions": [{"key": q.key, "text": q.fr if fr else q.en} for q in QUESTIONS if any(key in x.concepts for x in q.lenses)][:3]}


class Understood(BaseModel):
    understood: bool


@router.put("/concepts/{key}", status_code=204)
def mark(key: str, body: Understood, c: Ideas = Depends()) -> None:
    s = c.db.get(ConceptState, (c.user.id, key))
    if not s:
        raise HTTPException(404, "Not found.")
    s.understood = body.understood
    c.db.commit()


@router.get("/search")
def search(q: str, c: Ideas = Depends()) -> list[dict[str, Any]]:
    from datetime import timedelta

    from ..services.search import Doc
    m = mind.Mind(c.db, c.user.id, c.lang)
    evs = {f"event:{e['id']}": e for e in news.load_events(c.db, now() - timedelta(days=60), limit=300)}
    out = []
    for d, s in mind.index(m, [Doc(k, e["summary"][:300], e["title"]) for k, e in evs.items()]).search(q[:300], 24):
        v = {"ref": d.ref, "type": "news", "title": evs[d.ref]["title"], "text": evs[d.ref]["summary"][:240], "href": f"/observatory?event={d.ref[6:]}"} if d.ref in evs else mind.describe(m, d.ref)
        if v:
            out.append({**v, "score": round(s, 3)})
    return out


class LinkIn(BaseModel):
    a: str = Field(max_length=80)
    b: str = Field(max_length=80)
    explanation: str = Field("", max_length=600)


@router.post("/graph/links", status_code=201)
def add_link(body: LinkIn, c: Ideas = Depends()) -> dict[str, int]:
    m = mind.Mind(c.db, c.user.id, c.lang)
    for r in (body.a, body.b):
        k = r[6:]
        if not (mind.describe(m, r) if not r.startswith("event:") else k.isdigit() and c.db.get(Event, int(k))):
            raise HTTPException(422, "One of these does not exist.")
    if body.a == body.b:
        raise HTTPException(422, "Choose two different things.")
    x = GraphLink(user_id=c.user.id, a=body.a, b=body.b, relation="mine", explanation=body.explanation)
    c.db.add(x)
    c.db.commit()
    return {"id": x.id}


@router.delete("/graph/links/{id_}", status_code=204)
def delete_link(id_: int, c: Ideas = Depends()) -> None:
    c.db.delete(own(c.db, GraphLink, id_, c.user.id))
    c.db.commit()


# ---------------------------------------------------------------- companion
class Say(BaseModel):
    text: str = Field(min_length=1, max_length=6000)
    mode: Literal["explore", "challenge"] = "explore"


def say_view(x: CompanionMessage) -> dict[str, Any]:
    return {"id": x.id, "role": x.role, "mode": x.mode, "text": x.text, "meta": x.meta, "created_at": x.created_at.isoformat()}


@router.get("/companion")
def talk(c: Ideas = Depends()) -> dict[str, Any]:
    rows = list(c.db.scalars(select(CompanionMessage).where(CompanionMessage.user_id == c.user.id).order_by(CompanionMessage.id.desc()).limit(60)))
    return {"messages": [say_view(x) for x in reversed(rows)], "mode": "ai" if c.ai else "local", "configured": get_settings().ai_configured, "remembers": "conversations" not in c.state.memory_off}


@router.post("/companion")
def say(body: Say, c: Ideas = Depends()) -> dict[str, Any]:
    m = mind.Mind(c.db, c.user.id, c.lang)
    keep, note, mode, r = m.on["conversations"], "", "local", None
    if c.ai:
        rows = list(c.db.scalars(select(CompanionMessage).where(CompanionMessage.user_id == c.user.id).order_by(CompanionMessage.id.desc()).limit(16))) if keep else []
        hist = [{"role": x.role, "content": x.text} for x in reversed(rows)]
        while hist and hist[0]["role"] != "user":
            hist.pop(0)
        try:
            r, mode = companion.answer_ai(c.db, m, body.mode, hist, body.text), "ai"
        except AIUnavailable as e:
            note = str(e)
    r = r or companion.answer_local(c.db, m, body.mode, body.text)
    q = CompanionMessage(user_id=c.user.id, role="user", mode=body.mode, text=body.text, created_at=now())
    a = CompanionMessage(user_id=c.user.id, role="assistant", mode=body.mode, text=r["text"], created_at=now(), meta={"mode": mode, "note": note, "sources": r["sources"], "concepts": [{"key": k, "name": mind.name(k, c.lang)} for k in r["concepts"]], "confidence": reasoning.confidence(body.text)})
    if keep:  # with conversation memory off, the exchange is answered and forgotten
        c.db.add(q)
        c.db.flush()
        c.db.add(a)
        c.db.commit()
        return {"messages": [say_view(q), say_view(a)], "stored": True}
    q.id, a.id = -2, -1
    return {"messages": [say_view(q), say_view(a)], "stored": False}


@router.delete("/companion", status_code=204)
def forget(c: Ideas = Depends()) -> None:
    c.db.execute(delete(CompanionMessage).where(CompanionMessage.user_id == c.user.id))
    c.db.commit()


def unresolved(c: Ctx, m: mind.Mind) -> list[dict[str, Any]]:
    """Questions the person left open: their own notes, unresolved positions and unfinished conversations."""
    out = [{"text": n.text, "href": f"/library{'?item=' + str(n.item_id) if n.item_id else '?view=notes'}", "from": L(c.lang, "your notes", "vos notes")} for n in m.notes if n.kind == "question" and not n.resolved]
    out += [{"text": p.topic, "href": "/worldview?view=profile", "from": L(c.lang, "your profile", "votre profil")} for p in m.positions if p.status == "unresolved"]
    out += [{"text": worldview.text_of(BY_KEY[d.question_key], c.lang), "href": "/worldview", "from": L(c.lang, "your open conversation", "votre conversation en cours")} for d in m.dialogues if d.status == "open"]
    return out
