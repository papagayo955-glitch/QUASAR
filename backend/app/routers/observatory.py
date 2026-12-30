"""World events, reports, links between domains, the briefing and the Intelligence home page. Usable without the private profile."""

from datetime import UTC, date, datetime, time, timedelta
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from ..config import get_settings
from ..deps import Ctx
from ..knowledge.concepts import NODES
from ..knowledge.exercises import ARGUMENTS
from ..knowledge.questions import QUESTIONS
from ..models import Briefing, Event, EventRevision, IntellectState, NewsState, now
from ..services import mind, news, observatory
from ..services.taxonomy import DOMAINS
from .intellect import unresolved

router = APIRouter(tags=["observatory"])
HOURS = {"24h": 24, "7d": 24 * 7, "30d": 24 * 30, "365d": 24 * 365}


def window(period: str, start: date | None, end: date | None) -> tuple[datetime, datetime | None]:
    if period == "custom":
        if not start or (end and end < start):
            raise HTTPException(422, "Choose a start date, and an end date after it.")
        return datetime.combine(start, time.min, UTC), datetime.combine(end + timedelta(days=1), time.min, UTC) if end else None
    return now() - timedelta(hours=HOURS[period]), None


def slim(e: dict[str, Any], states: dict[int, str]) -> dict[str, Any]:
    return {**e, "state": states.get(e["id"], "new")}


def my_states(c: Ctx) -> dict[int, str]:
    return {s.event_id: s.state for s in c.db.scalars(select(NewsState).where(NewsState.user_id == c.user.id))}


@router.get("/observatory")
def events(c: Ctx = Depends(), period: Literal["24h", "7d", "30d", "365d", "custom"] = "7d", start: date | None = None, end: date | None = None, domain: str = "", status: str = "",
           scope: str = "", following: bool = False, q: str = "", sort: Literal["significance", "date"] = "significance", limit: int = 60) -> dict[str, Any]:
    since, until = window(period, start, end)
    states = my_states(c)
    domains = [d for d in domain.split(",") if d in DOMAINS] or None
    rows = [slim(e, states) for e in news.load_events(c.db, since, until, domains, limit=1500, search=q[:100]) if states.get(e["id"]) != "dismissed" and (not status or e["status"] == status) and (not scope or e["scope"] == scope) and (not following or states.get(e["id"]) == "following")]
    counts: dict[str, int] = {}
    for e in rows:
        counts[e["domain"]] = counts.get(e["domain"], 0) + 1
    rows.sort(key=lambda e: (-e["significance"], e["last_published"]) if sort == "significance" else (0, e["last_published"]), reverse=sort == "date")
    return {"items": rows[:min(max(limit, 1), 300)], "total": len(rows), "counts": counts, "freshness": news.freshness(c.db)}


@router.get("/observatory/timeline")
def timeline(c: Ctx = Depends(), period: Literal["24h", "7d", "30d", "365d", "custom"] = "7d", start: date | None = None, end: date | None = None, domain: str = "", per_day: int = 5) -> dict[str, Any]:
    """The most significant events of each day, with the number left out."""
    since, until = window(period, start, end)
    domains = [d for d in domain.split(",") if d in DOMAINS] or None
    days: dict[str, list[dict[str, Any]]] = {}
    states = my_states(c)
    for e in news.load_events(c.db, since, until, domains, limit=3000):
        days.setdefault(e["first_published"][:10], []).append(slim(e, states))
    out = [{"date": d, "count": len(v), "items": sorted(v, key=lambda e: -e["significance"])[:min(max(per_day, 1), 20)]} for d, v in sorted(days.items(), reverse=True)]
    first = c.db.scalar(select(Event.first_published).order_by(Event.first_published).limit(1))
    return {"days": out, "earliest": first.date().isoformat() if first else None}


@router.get("/observatory/connections")
def connections(c: Ctx = Depends(), period: Literal["24h", "7d", "30d", "365d"] = "7d") -> dict[str, Any]:
    evs = news.load_events(c.db, window(period, None, None)[0], limit=1500)
    return {"items": observatory.connections(evs, c.lang), "library": [observatory.link_view(k, c.lang) for k in observatory.LINKS], "events": len(evs)}


@router.get("/observatory/{id_}")
def event_report(id_: int, c: Ctx = Depends()) -> dict[str, Any]:
    ev = c.db.get(Event, id_)
    if not ev:
        raise HTTPException(404, "This event is no longer stored.")
    return {**observatory.report(c.db, ev, c.lang), "state": my_states(c).get(id_, "new"), "can_ai": get_settings().ai_configured and bool(c.user.settings.get("ai_enabled"))}


@router.post("/observatory/{id_}/analyse")
def ai_report(id_: int, c: Ctx = Depends()) -> dict[str, Any]:
    ev = c.db.get(Event, id_)
    if not ev:
        raise HTTPException(404, "This event is no longer stored.")
    if not (get_settings().ai_configured and c.user.settings.get("ai_enabled")):
        raise HTTPException(409, "AI is not turned on.")
    return {**observatory.report(c.db, ev, c.lang, use_ai=True), "state": my_states(c).get(id_, "new"), "can_ai": True}


# ---------------------------------------------------------------- briefing
class BriefingPrefs(BaseModel):
    frequency: Literal["daily", "weekly", "off"] = "daily"
    domains: list[str] = Field(default_factory=list, max_length=40)


def view(b: Briefing) -> dict[str, Any]:
    return {"id": b.id, "created_at": b.created_at.isoformat(), "since": b.since.isoformat(), **b.content}


def briefings(c: Ctx, n: int) -> list[Briefing]:
    return list(c.db.scalars(select(Briefing).where(Briefing.user_id == c.user.id).order_by(Briefing.id.desc()).limit(n)))


def current(c: Ctx) -> Briefing | None:
    st, last = c.db.get(IntellectState, c.user.id), next(iter(briefings(c, 1)), None)
    has_news = c.db.scalar(select(Event.id).limit(1)) is not None
    if has_news and observatory.due(st, last, now()):
        return observatory.build_briefing(c.db, c.user.id, c.lang)
    return last


@router.get("/briefing")
def briefing(c: Ctx = Depends(), id: int | None = None) -> dict[str, Any]:
    st = c.db.get(IntellectState, c.user.id)
    prefs = {"frequency": "daily", "domains": [], **(st.briefing if st else {})}
    b = next((x for x in briefings(c, 60) if x.id == id), None) if id else current(c)
    return {"briefing": view(b) if b else None, "prefs": prefs, "past": [{"id": x.id, "created_at": x.created_at.isoformat()} for x in briefings(c, 30)]}


@router.put("/briefing", status_code=204)
def set_prefs(body: BriefingPrefs, c: Ctx = Depends()) -> None:
    st = c.db.get(IntellectState, c.user.id)
    if not st:
        st = IntellectState(user_id=c.user.id)
        c.db.add(st)
    st.briefing = {"frequency": body.frequency, "domains": [d for d in body.domains if d in DOMAINS]}
    c.db.commit()


@router.post("/briefing")
def rebuild(c: Ctx = Depends()) -> dict[str, Any]:
    return view(observatory.build_briefing(c.db, c.user.id, c.lang))


# ---------------------------------------------------------------- home
@router.get("/intelligence")
def home(c: Ctx = Depends(), view_: Literal["world", "global", "philosophy", "science", "economics", "geopolitics", "technology", "society", "history"] = "world") -> dict[str, Any]:
    m = mind.Mind(c.db, c.user.id, c.lang)
    fr = c.lang == "fr"
    states = my_states(c)
    domains = observatory.VIEWS.get(view_)
    evs = [slim(e, states) for e in news.load_events(c.db, now() - timedelta(days=7), domains=list(domains) if domains else None, limit=800) if states.get(e["id"]) != "dismissed"]
    interest = m.domains() if view_ == "world" else {}
    evs.sort(key=lambda e: -(e["significance"] + min(interest.get(e["domain"], 0) * 3, 15) + (25 if e["state"] == "following" else 0)))
    developing = [e for e in evs if e["state"] == "following" or (e["status"] in ("developing", "allegation", "confirmed") and len(e["articles"]) > 1)][:6]
    ids = {e["id"] for e in developing}
    science = [e for e in evs if e["status"] == "research" or (e["domain"] in ("science", "space", "medicine") and e["id"] not in ids)][:5]
    rec = m.recommend(4) if m.consent else []
    recent = sorted((s for s in m.states.values()), key=lambda s: s.last_at, reverse=True)[:8]
    day = c.today.toordinal()
    ex, q = ARGUMENTS[day % len(ARGUMENTS)], QUESTIONS[day % len(QUESTIONS)]
    fields = {"philosophy": ("epistemology", "metaphysics", "ethics", "existential"), "society": ("human_nature", "political"), "science": ("epistemology",), "geopolitics": ("political",), "economics": ("political",), "technology": ("metaphysics",), "history": ("political",)}.get(view_)
    ideas = [mind.concept_view(k, c.lang) for k, n in NODES.items() if n[4] in (fields or ()) and n[0] != "person"]
    b = current(c) if view_ in ("world", "global") else None
    notes = [{"ref": f"note:{n.id}", "title": n.text[:120], "at": n.created_at.isoformat(), "concepts": [mind.name(k, c.lang) for k in n.concepts if k in NODES]} for n in m.notes[:4]]
    changed = [{"event_id": r.event_id, "title": t, "at": r.at.isoformat(), "change": r.change} for r, t in c.db.execute(select(EventRevision, Event.title).join(Event, Event.id == EventRevision.event_id).where(Event.id.in_(mind.followed(c.db, c.user.id))).order_by(EventRevision.id.desc()).limit(5))]
    return {"consent": m.consent, "briefing": view(b) if b else None, "developing": developing, "science": science, "latest": [e for e in evs if e["id"] not in ids][:8], "recommendations": rec, "interests": m.interests(8), "unresolved": unresolved(c, m)[:5],
            "graph": {"notes": notes, "gaps": m.gaps(3)}, "recent": [{"key": s.concept, "name": mind.name(s.concept, c.lang)} for s in recent if s.concept in NODES],
            "challenge": {"key": ex.key, "title": ex.title_fr if fr else ex.title_en, "question": {"key": q.key, "text": q.fr if fr else q.en}}, "ideas": ideas[day % max(len(ideas), 1):][:4] if ideas else [], "followed_changes": changed, "freshness": news.freshness(c.db)}
