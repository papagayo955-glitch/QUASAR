"""Feed ingestion: fetch, clean, deduplicate, classify, cluster into events, keep an audit trail.

This layer records facts about sources. Interpretation lives in impact.py and observatory.py.
"""

import html
import json
import re
from calendar import timegm
from collections import Counter
from datetime import UTC, datetime, timedelta
from math import log, sqrt
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import feedparser
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import Article, Event, EventRevision, Source, now
from .common import load_data
from .http import FetchError, get, many
from .taxonomy import ROUTINE, STAKES, classify, nature, norm

RESEARCH = {"research", "preprint"}
STOP = set(["the", "a", "an", "of", "to", "in", "on", "for", "and", "or", "as", "at", "by", "with", "from", "is", "are", "was", "were", "be", "been", "has", "have", "had", "it", "its", "this", "that", "these", "those", "after", "over", "under", "into", "about", "more", "than", "new", "says", "said", "will", "would", "could", "may", "not", "no", "but", "how", "why", "what", "who", "when", "his", "her", "their", "he", "she", "they", "we", "you", "our", "us", "up", "out", "le", "la", "les", "un", "une", "des", "du", "de", "et", "ou", "en", "au", "aux", "dans", "pour", "par", "sur", "avec", "est", "sont", "a", "ont", "que", "qui", "ne", "pas", "plus", "ce", "cette", "ces", "son", "sa", "ses", "leur", "il", "elle", "apres", "entre", "comme", "d", "l", "s", "n", "c", "qu", "se", "y", "world", "news", "brief", "bbc", "france", "live", "update", "day", "year", "years", "people", "first", "two", "one"])


def seed_sources(db: Session) -> None:
    have = {s.key for s in db.scalars(select(Source))}
    db.add_all(Source(**s) for s in load_data("sources.json") if s["key"] not in have)
    db.commit()


def clean(text: str, limit: int = 1200) -> str:
    text = re.sub(r"(?is)<(script|style).*?</\1>", " ", text or "")
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    text = " ".join(text.split())
    text = re.sub(r"(?<=[a-zé0-9%)])([.!?])(?=[A-ZÀ-Ý][a-zé'’ ])", r"\1 ", text)  # feeds often drop the space between paragraphs
    if text.startswith("arXiv:") and "Abstract:" in text:
        text = text.split("Abstract:", 1)[1].strip()
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"


def canonical(url: str) -> str:
    u = urlparse(url.strip())
    q = [(k, v) for k, v in parse_qsl(u.query) if not k.lower().startswith(("utm_", "at_", "xtor", "fbclid"))]
    return urlunparse((u.scheme, u.netloc.lower(), u.path, "", urlencode(q), ""))[:1000]


def tokens(text: str) -> Counter[str]:
    return Counter(w[:9] for w in re.findall(r"[a-z0-9]{3,}", norm(text)) if w not in STOP)


def parse_feed(body: bytes, source: Source, limit: int) -> list[dict[str, Any]]:
    d = feedparser.parse(body)
    if d.bozo and not d.entries:
        raise FetchError("Not a readable feed.")
    out = []
    for e in d.entries[:limit]:
        link, title = e.get("link", ""), clean(e.get("title", ""), 480)
        if not title or not link.startswith("http"):
            continue
        stamp = e.get("published_parsed") or e.get("updated_parsed")
        when = datetime.fromtimestamp(timegm(stamp), UTC) if stamp else now()
        out.append({"url": canonical(link), "title": title, "summary": clean(e.get("summary", "")),
                    "author": clean(e.get("author", ""), 190), "published_at": min(when, now())})
    return out


def parse_pubmed(body: bytes) -> list[dict[str, Any]]:
    """Titles, journals and study types only. Abstracts belong to their publishers and are not copied."""
    r = json.loads(body)["result"]
    out = []
    for uid in r["uids"]:
        d = r[uid]
        title = clean(d.get("title", ""), 480).rstrip(".")
        if not title or "error" in d:
            continue
        added = next((h["date"] for h in d.get("history", []) if h.get("pubstatus") == "entrez"), d.get("sortpubdate", ""))
        try:
            when = datetime.strptime(added[:10], "%Y/%m/%d").replace(tzinfo=UTC)
        except ValueError:
            continue
        people = [a["name"] for a in d.get("authors", []) if a.get("name")]
        kinds = [k for k in d.get("pubtype", []) if k != "Journal Article" and not k.startswith("Research Support")]
        out.append({"url": f"https://pubmed.ncbi.nlm.nih.gov/{uid}/", "title": title, "author": clean(", ".join(people[:3]) + (" et al." if len(people) > 3 else ""), 190),
                    "summary": clean(". ".join(x for x in (d.get("fulljournalname") or d.get("source", ""), ", ".join(kinds)) if x) + "."), "published_at": min(when, now())})
    return out


def fetch_source(s: Source) -> list[dict[str, Any]]:
    if urlparse(s.url).hostname != "eutils.ncbi.nlm.nih.gov":
        return parse_feed(get(s.url), s, 15 if s.source_type == "preprint" else 40)
    ids = json.loads(get(s.url))["esearchresult"]["idlist"]  # two requests an hour, far below the limit of three a second
    return parse_pubmed(get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?" + urlencode({"db": "pubmed", "id": ",".join(ids), "retmode": "json"}))) if ids else []


def _quality(arts: list[Article], srcs: dict[int, Source]) -> tuple[str, str, str]:
    """(status, evidence quality, uncertainty) from who reports it and how the headlines are framed."""
    owners = {urlparse(srcs[a.source_id].homepage).netloc for a in arts}
    kinds = {nature(a.title, srcs[a.source_id].source_type) for a in arts}
    types = {srcs[a.source_id].source_type for a in arts}
    if types <= RESEARCH:
        pre = "preprint" in types and "research" not in types
        return "research", "preprint" if pre else "peer_reviewed", "high" if pre else "medium"
    if "official" in types and any(srcs[a.source_id].reliability == "primary" for a in arts):
        return "confirmed", "primary", "low"
    if len(owners) >= 3 and not kinds <= {"allegation", "speculation"}:
        return "confirmed", "corroborated", "low"
    status = ("allegation" if "allegation" in kinds and "reported" not in kinds else "analysis" if kinds == {"analysis"}
              else "speculation" if kinds == {"speculation"} else "developing")
    return status, "corroborated" if len(owners) >= 2 else "single_source", "medium" if len(owners) >= 2 else "high"


def _assess(db: Session, ev: Event, srcs: dict[int, Source], first: bool = False) -> None:
    arts = list(db.scalars(select(Article).where(Article.event_id == ev.id).order_by(Article.published_at)))
    if not arts:
        return
    before = {"status": ev.status, "evidence_quality": ev.evidence_quality, "uncertainty": ev.uncertainty, "domain": ev.domain}
    ev.status, ev.evidence_quality, ev.uncertainty = _quality(arts, srcs)
    ev.domain = Counter(a.domain for a in arts).most_common(1)[0][0]
    ev.topics = sorted({t for a in arts for t in a.topics})
    ev.scope = Counter(a.scope for a in arts).most_common(1)[0][0]
    ev.first_published, ev.last_published = arts[0].published_at, arts[-1].published_at
    ev.actors = actors(arts)
    owners = len({urlparse(srcs[a.source_id].homepage).netloc for a in arts})
    rel = max({"primary": 3, "high": 2, "medium": 1}.get(srcs[a.source_id].reliability, 0) for a in arts)
    ev.significance = round(min(owners, 5) * 12 + min(len(arts), 6) * 4 + rel * 6 + (6 if ev.topics else 0)
                            - (12 if ev.evidence_quality == "preprint" else 0)
                            + (14 if STAKES.search(norm(ev.title)) else 0) - (20 if ROUTINE.search(norm(ev.title)) else 0), 1)
    after = {"status": ev.status, "evidence_quality": ev.evidence_quality, "uncertainty": ev.uncertainty, "domain": ev.domain}
    if first:
        db.add(EventRevision(event_id=ev.id, change={"created": True, **after}))
    else:
        diff = {k: [before[k], after[k]] for k in after if before[k] != after[k]}
        db.add(EventRevision(event_id=ev.id, change={"reports": len(arts), **diff}))
        ev.report = None  # an AI-written report would now be out of date


_ACTOR = re.compile(r"\b(?:[A-Z][\w'’-]+|[A-Z]{2,})(?:\s+(?:of|de|du|the)\s+[A-Z][\w'’-]+|\s+[A-Z][\w'’-]+)+\b|\b[A-Z]{3,6}\b")
_GENERIC = {"The", "World News", "In Brief", "Live", "BREAKING", "New Year", "Read More", "How", "Why", "What", "After", "But", "And"}


def actors(arts: list[Article]) -> list[str]:
    """Names that appear in the text. A plain pattern match, shown to the reader as such."""
    c: Counter[str] = Counter()
    for a in arts:
        for m in set(_ACTOR.findall(a.summary[:600])) | set(re.findall(r"\b[A-Z]{3,6}\b", a.title)):
            if m not in _GENERIC and m.split()[0] not in _GENERIC and len(m) < 50:
                c[m] += 1
    return [k for k, _ in c.most_common(6)]


def ingest(db: Session, only: list[int] | None = None, budget: int | None = None) -> dict[str, Any]:
    seed_sources(db)
    srcs = {s.id: s for s in db.scalars(select(Source))}
    report: dict[str, Any] = {"new_articles": 0, "new_events": 0, "sources": {}}
    todo = [s for s in srcs.values() if s.enabled and (not only or s.id in only)][:budget]
    fresh: list[Article] = []
    for s, items in many(todo, fetch_source):
        s.last_attempt = now()
        if isinstance(items, Exception):
            s.status, s.error = "error", str(items)[:400]
            report["sources"][s.key] = f"error: {items}"
            db.commit()
            continue
        s.status, s.error, s.last_success = "ok", "", now()
        known = set(db.scalars(select(Article.url).where(Article.url.in_([i["url"] for i in items]))))
        n = 0
        for i in items:
            if i["url"] in known or i["published_at"] < now() - timedelta(days=get_settings().news_retention_days):
                continue
            known.add(i["url"])
            dom, topics, scope = classify(i["title"], i["summary"], s.domains)
            if scope == "global" and s.country in ("FR", "EU", "GB", "US"):
                scope = {"FR": "france", "EU": "europe"}.get(s.country, "country")
            if s.source_type in RESEARCH:
                topics = []  # a paper is not an economic development
            a = Article(source_id=s.id, domain=dom, topics=topics, scope=scope, evidence_type=s.source_type, **i)
            db.add(a)
            fresh.append(a)
            n += 1
        report["sources"][s.key] = n
        db.commit()
    report["new_articles"] = len(fresh)
    report["new_events"] = cluster(db, fresh, srcs)
    db.execute(delete(Article).where(Article.published_at < now() - timedelta(days=get_settings().news_retention_days)))
    db.execute(delete(Event).where(~select(Article.id).where(Article.event_id == Event.id).exists()))
    db.commit()
    return report


def cluster(db: Session, fresh: list[Article], srcs: dict[int, Source]) -> int:
    """Join each article to the closest recent event when TF-IDF cosine is high enough, else open a new event."""
    if not fresh:
        return 0
    since = min(a.published_at for a in fresh) - timedelta(days=4)
    recent = list(db.scalars(select(Article).where(Article.published_at >= since)))
    docs = {a.id: tokens(f"{a.title} {a.title} {a.summary[:300]}") for a in recent}
    df: Counter[str] = Counter(w for d in docs.values() for w in d)
    n = max(len(docs), 1)

    def vec(d: Counter[str]) -> dict[str, float]:
        v = {w: (1 + log(c)) * log(1 + n / df[w]) for w, c in d.items()}
        norm_ = sqrt(sum(x * x for x in v.values())) or 1
        return {w: x / norm_ for w, x in v.items()}

    vecs = {i: vec(d) for i, d in docs.items()}
    members: dict[int, list[Article]] = {}
    for a in recent:
        if a.event_id and srcs[a.source_id].source_type not in RESEARCH:
            members.setdefault(a.event_id, []).append(a)
    touched: dict[int, bool] = {}
    for a in sorted(fresh, key=lambda x: x.published_at):
        best, score = None, 0.0
        if srcs[a.source_id].source_type not in RESEARCH:
            va = vecs[a.id]
            for eid, arts in members.items():
                for b in arts[-6:]:
                    if abs((a.published_at - b.published_at).total_seconds()) > 4 * 86400:
                        continue
                    vb = vecs[b.id]
                    s = sum(x * vb.get(w, 0) for w, x in va.items())
                    if s > score:
                        best, score = eid, s
        if best and score >= 0.38:
            a.event_id = best
            members[best].append(a)
            touched.setdefault(best, False)
        else:
            ev = Event(title=a.title, domain=a.domain, topics=a.topics, scope=a.scope, first_published=a.published_at, last_published=a.published_at)
            db.add(ev)
            db.flush()
            a.event_id = ev.id
            touched[ev.id] = True
            if srcs[a.source_id].source_type not in RESEARCH:
                members[ev.id] = [a]
    db.flush()
    for eid, is_new in touched.items():
        ev = db.get(Event, eid)
        if ev:
            _assess(db, ev, srcs, is_new)
    db.commit()
    return sum(touched.values())


def article_view(a: Article, s: Source) -> dict[str, Any]:
    return {"id": a.id, "title": a.title, "summary": a.summary, "url": a.url, "author": a.author, "published_at": a.published_at.isoformat(),
            "event_date": a.event_date.isoformat() if a.event_date else None, "source": s.name, "source_type": s.source_type,
            "reliability": s.reliability, "language": s.language, "nature": nature(a.title, s.source_type)}


def event_view(db: Session, ev: Event, arts: list[Article] | None = None, srcs: dict[int, Source] | None = None) -> dict[str, Any]:
    if arts is None:
        arts = list(db.scalars(select(Article).where(Article.event_id == ev.id).order_by(Article.published_at.desc())))
    srcs = srcs or {s.id: s for s in db.scalars(select(Source))}
    rank = {"primary": 0, "high": 1, "medium": 2}
    lead = min(arts, key=lambda a: (rank.get(srcs[a.source_id].reliability, 3), -len(a.summary))) if arts else None
    return {"id": ev.id, "title": lead.title if lead else ev.title, "summary": lead.summary if lead else "", "domain": ev.domain,
            "topics": ev.topics, "scope": ev.scope, "status": ev.status, "evidence_quality": ev.evidence_quality,
            "uncertainty": ev.uncertainty, "actors": ev.actors, "significance": ev.significance,
            "first_published": ev.first_published.isoformat(), "last_published": ev.last_published.isoformat(),
            "articles": [article_view(a, srcs[a.source_id]) for a in arts]}


def load_events(db: Session, since: datetime, until: datetime | None = None, domains: list[str] | None = None,
                topics_only: bool = False, limit: int = 400, search: str = "") -> list[dict[str, Any]]:
    q = select(Event).where(Event.last_published >= since)
    if until:
        q = q.where(Event.first_published < until)
    if domains:
        q = q.where(Event.domain.in_(domains))
    if topics_only:
        q = q.where(func.jsonb_array_length(Event.topics) > 0)
    if search:
        like = f"%{search.replace('%', '').replace('_', '')}%"
        q = q.where(Event.id.in_(select(Article.event_id).where(Article.title.ilike(like) | Article.summary.ilike(like))))
    evs = list(db.scalars(q.order_by(Event.last_published.desc()).limit(limit)))
    srcs = {s.id: s for s in db.scalars(select(Source))}
    by: dict[int, list[Article]] = {}
    for a in db.scalars(select(Article).where(Article.event_id.in_([e.id for e in evs])).order_by(Article.published_at.desc())):
        by.setdefault(a.event_id or 0, []).append(a)
    return [event_view(db, e, by.get(e.id, []), srcs) for e in evs]


def freshness(db: Session) -> dict[str, Any]:
    rows = list(db.scalars(select(Source).order_by(Source.name)))
    ok = [s.last_success for s in rows if s.last_success]
    return {"last_success": max(ok).isoformat() if ok else None, "sources": len(rows), "enabled": sum(s.enabled for s in rows),
            "failing": sum(s.enabled and s.status == "error" for s in rows), "articles": db.scalar(select(func.count()).select_from(Article))}
