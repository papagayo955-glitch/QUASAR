"""Economic intelligence: indicators, ranked news with personal impact, sources, hypothetical scenarios."""

from datetime import timedelta
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from ..deps import Ctx
from ..models import Event, NewsState, Source, now
from ..services import impact, indicators, news
from ..services.http import FetchError, get
from ..services.ledger import Ledger
from ..services.taxonomy import DOMAINS, TOPICS
from .finance import goal_views

router = APIRouter(tags=["economy"])


@router.get("/indicators")
def get_indicators(c: Ctx = Depends()) -> list[dict[str, Any]]:
    return indicators.dashboard(c.db, c.lang)


@router.post("/indicators/refresh")
def refresh_indicators(c: Ctx = Depends()) -> dict[str, str]:
    return indicators.refresh(c.db)


@router.get("/economy/news")
def economic_news(c: Ctx = Depends(), days: int = 14, level: Literal["", "high", "moderate", "low"] = "", topic: str = "", limit: int = 60) -> dict[str, Any]:
    x = impact.exposures(Ledger(c.db, c.user), c.user.profile, goal_views(c), c.today)
    states = {s.event_id: s.state for s in c.db.scalars(select(NewsState).where(NewsState.user_id == c.user.id))}
    items = []
    for e in news.load_events(c.db, now() - timedelta(days=min(max(days, 1), 365)), topics_only=True, limit=500):
        a = impact.analysis(e, x, c.lang)
        if not a or states.get(e["id"]) == "dismissed" or (topic and topic not in e["topics"]) or (level and a["relevance"]["level"] != level):
            continue
        items.append({**e, "impact": a, "state": states.get(e["id"], "new")})
    items.sort(key=lambda e: (-e["impact"]["relevance"]["score"], e["last_published"]), reverse=False)
    counts = {k: sum(i["impact"]["relevance"]["level"] == k for i in items) for k in ("high", "moderate", "low")}
    i = 1 if c.lang == "fr" else 0
    return {"items": items[:min(limit, 200)], "counts": counts, "freshness": news.freshness(c.db), "topics": {k: v[i] for k, v in TOPICS.items()}}


@router.post("/news/refresh")
def refresh_news(c: Ctx = Depends()) -> dict[str, Any]:
    return news.ingest(c.db)


class StateIn(BaseModel):
    state: Literal["read", "following", "dismissed", "new"]


@router.put("/events/{id_}/state", status_code=204)
def set_state(id_: int, body: StateIn, c: Ctx = Depends()) -> None:
    if not c.db.get(Event, id_):
        raise HTTPException(404, "Not found.")
    s = c.db.get(NewsState, (c.user.id, id_))
    if body.state == "new":
        if s:
            c.db.delete(s)
    elif s:
        s.state, s.at = body.state, now()
    else:
        c.db.add(NewsState(user_id=c.user.id, event_id=id_, state=body.state))
    c.db.commit()


@router.get("/domains")
def domains(c: Ctx = Depends()) -> dict[str, str]:
    return {k: v[1 if c.lang == "fr" else 0] for k, v in DOMAINS.items()}


@router.get("/sources")
def sources(c: Ctx = Depends()) -> list[dict[str, Any]]:
    news.seed_sources(c.db)
    return [{"id": s.id, "name": s.name, "url": s.url, "homepage": s.homepage, "source_type": s.source_type, "reliability": s.reliability, "domains": s.domains, "language": s.language,
             "enabled": s.enabled, "status": s.status, "error": s.error, "last_success": s.last_success.isoformat() if s.last_success else None}
            for s in c.db.scalars(select(Source).order_by(Source.name))]


class SourceIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    url: str = Field(min_length=10, max_length=500, pattern="^https?://")
    source_type: Literal["official", "research", "preprint", "journalism", "investigative", "essay"] = "journalism"
    domain: str
    language: Literal["en", "fr"] = "en"


@router.post("/sources", status_code=201)
def add_source(body: SourceIn, c: Ctx = Depends()) -> dict[str, Any]:
    if body.domain not in DOMAINS:
        raise HTTPException(422, "Unknown category.")
    if c.db.scalar(select(Source.id).where(Source.url == body.url)):
        raise HTTPException(409, "This feed is already in the list.")
    # Added sources start at medium reliability: the app has no evidence for more.
    s = Source(key=f"user_{abs(hash(body.url)) % 10**12}", name=body.name, url=body.url, homepage=body.url, source_type=body.source_type, reliability="medium", domains=[body.domain], language=body.language)
    try:
        n = len(news.parse_feed(get(body.url), s, 40))
    except FetchError as e:
        raise HTTPException(422, f"This feed could not be read: {e}") from e
    if not n:
        raise HTTPException(422, "This feed has no readable items.")
    c.db.add(s)
    c.db.commit()
    return {"id": s.id, "items": n}


class SourceEdit(BaseModel):
    enabled: bool


@router.patch("/sources/{id_}", status_code=204)
def edit_source(id_: int, body: SourceEdit, c: Ctx = Depends()) -> None:
    s = c.db.get(Source, id_)
    if not s:
        raise HTTPException(404, "Not found.")
    s.enabled = body.enabled
    c.db.commit()


class WhatIf(BaseModel):
    kind: Literal["inflation", "rent", "currency", "job_loss", "pay_and_prices"]
    value: float = Field(0, ge=-0.9, le=5)
    expenses: float = Field(0, ge=-0.9, le=5)
    benefit: float = Field(0, ge=0, le=1e6)
    cut: float = Field(0.5, ge=0, le=1)
    import_share: float = Field(0.15, ge=0, le=1)
    pass_through: float = Field(0.4, ge=0, le=1)


@router.post("/economy/scenario")
def what_if(body: WhatIf, c: Ctx = Depends()) -> dict[str, Any]:
    return impact.scenario(Ledger(c.db, c.user), c.today, body.kind, body.value, body.model_dump(exclude={"kind", "value"}), c.lang)
