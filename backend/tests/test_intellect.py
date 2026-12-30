"""The Intelligence half: consent, conversation, profile, library, exercises, map, observatory, briefing, companion."""

import json
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app.knowledge.concepts import EDGES, NODES
from app.knowledge.exercises import ARGUMENTS, ITEMS
from app.knowledge.mechanisms import DOMAIN_CONCEPTS, LINKS, PRIMERS
from app.knowledge.questions import DIMENSIONS, QUESTIONS
from app.knowledge.resources import BY_KEY, RESOURCES
from app.models import Article, Briefing, Event, EventRevision, IntellectState, Position, now
from app.services import companion, lookup, news, observatory, reasoning
from app.services.search import Doc, Index
from app.services.taxonomy import DOMAINS

from .conftest import make_client


@pytest.fixture
def mindful(api: TestClient) -> TestClient:
    assert api.post("/api/intellect/consent").status_code == 204
    return api


def ask(api: TestClient, question: str) -> int:
    return api.post("/api/worldview/next", json={"question": question}).json()["dialogue"]["id"]


def say(api: TestClient, i: int, words: str) -> dict:
    r = api.post(f"/api/worldview/{i}/answer", json={"text": words})
    assert r.status_code == 200, r.text
    return r.json()["turns"][-1]


@pytest.fixture
def world(db) -> dict[str, int]:
    """Three events: an energy one and a conflict one that share a documented mechanism, and a science one."""
    news.seed_sources(db)
    from app.models import Source
    src = list(db.scalars(select(Source).order_by(Source.id)))[:3]
    out = {}
    for n, (key, title, summary, domain, hours) in enumerate([
            ("energy", "Oil price jumps as crude supply falls", "Crude oil and gas prices rose after shipping was disrupted.", "energy", 3),
            ("war", "Missile attack closes Strait of Hormuz to tankers", "Fighting near the Strait of Hormuz and a missile strike closed it.", "conflict", 5),
            ("science", "New exoplanet study published", "Astronomers report a planet.", "science", 30)]):
        a = Article(source_id=src[n].id, url=f"https://example.com/{key}", title=title, summary=summary, published_at=now() - timedelta(hours=hours), domain=domain, topics=[], scope="global", evidence_type="journalism")
        db.add(a)
        db.flush()
        news.cluster(db, [a], {s.id: s for s in src})
        out[key] = a.event_id
    db.commit()
    return out


# ---------------------------------------------------------------- reference data
def test_reference_data_is_consistent() -> None:
    assert all(a in NODES and b in NODES for a, b, *_ in EDGES)
    assert all(c in NODES for q in QUESTIONS for x in q.lenses for c in x.concepts)
    assert all(c in NODES for r in RESOURCES for c in r.concepts) and all(v in BY_KEY for r in RESOURCES for v in r.versus)
    assert all(r.url.startswith("https://") for r in RESOURCES) and all(k.url.startswith("https://") for k in LINKS)
    assert set(PRIMERS) == set(DOMAINS) == set(DOMAIN_CONCEPTS) and all(k.a in DOMAINS and k.b in DOMAINS for k in LINKS)
    assert {q.dimension for q in QUESTIONS} == set(DIMENSIONS) and all(len(q.lenses) >= 2 for q in QUESTIONS)


def test_reasoning_reads_confidence_and_structure() -> None:
    assert reasoning.confidence("I am absolutely certain that this is true") == "high"
    assert reasoning.confidence("Maybe, I am not sure") == "low"
    s = reasoning.structure("Taxes should fall because high taxes reduce work.")
    assert s["claims"] and s["reasons"]


def test_search_ranks_the_matching_text_first() -> None:
    ix = Index([Doc("a", "The state may tax to fund schools", "Tax"), Doc("b", "Stars burn hydrogen", "Stars"), Doc("c", "Schools teach children", "School")])
    assert ix.search("hydrogen stars", 3)[0][0].ref == "b"
    assert ix.search("zzzz", 3) == []


# ---------------------------------------------------------------- consent and privacy
PRIVATE = ["/memory", "/worldview", "/positions", "/library", "/learning", "/exercises", "/graph", "/companion", "/search?q=kant", "/concepts/kant"]


def test_nothing_private_without_consent_or_login(api: TestClient) -> None:
    from app.main import app
    out = TestClient(app)
    for p in PRIVATE:
        assert api.get(f"/api{p}").status_code == 409, p
        assert out.get(f"/api{p}").status_code == 401, p
    assert api.post("/api/worldview/next", json={}).status_code == 409


def test_people_cannot_reach_each_other(mindful: TestClient) -> None:
    b = make_client("b@example.com")
    b.post("/api/intellect/consent")
    d = ask(mindful, "objective_truth")
    item = mindful.post("/api/library", json={"title": "Mine"}).json()["id"]
    pos = mindful.post("/api/positions", json={"dimension": "ethics", "topic": "t", "statement": "s"}).json()["id"]
    note = mindful.post("/api/notes", json={"text": "zorbglub plan"}).json()["id"]
    assert b.post(f"/api/worldview/{d}/answer", json={"text": "x"}).status_code == 404
    assert b.delete(f"/api/library/{item}").status_code == b.delete(f"/api/positions/{pos}").status_code == b.delete(f"/api/notes/{note}").status_code == 404
    assert b.post("/api/notes", json={"text": "x", "item_id": item}).status_code == 404
    assert b.post("/api/graph/links", json={"a": f"note:{note}", "b": "concept:kant"}).status_code == 422
    assert "zorbglub" not in b.get("/api/search?q=zorbglub plan").text and "zorbglub" not in b.get("/api/graph").text


def test_delete_erases_ideas_and_keeps_finances(mindful: TestClient, account: int, db) -> None:
    ask(mindful, "objective_truth")
    mindful.post("/api/notes", json={"text": "n"})
    mindful.post("/api/companion", json={"text": "Tell me about Kant"})
    p = mindful.post("/api/positions", json={"dimension": "ethics", "topic": "t", "statement": "s"}).json()
    mindful.put(f"/api/positions/{p['id']}", json={"dimension": "ethics", "topic": "t", "statement": "s2"})
    assert mindful.post("/api/intellect/delete", json={"confirm": "yes"}).status_code == 422
    assert mindful.post("/api/intellect/delete", json={"confirm": "DELETE"}).status_code == 204
    names = db.execute(text("select table_name from information_schema.columns where table_schema='intellect' and column_name='user_id'")).scalars().all()
    assert len(names) == 13
    for n in names:
        assert db.execute(text(f'select count(*) from intellect."{n}"')).scalar() == 0, n  # noqa: S608
    assert mindful.get("/api/accounts").json() and mindful.get("/api/positions").status_code == 409


def test_export_holds_only_ideas(mindful: TestClient, account: int) -> None:
    import io
    import zipfile
    mindful.post("/api/notes", json={"text": "exported note"})
    z = zipfile.ZipFile(io.BytesIO(mindful.get("/api/intellect/export").content))
    assert all(n.startswith("intellect.") for n in z.namelist())
    assert any("exported note" in z.read(n).decode() for n in z.namelist())


# ---------------------------------------------------------------- worldview
def test_conversation_adapts_and_never_writes_the_profile(mindful: TestClient, db) -> None:
    q = next(q for q in QUESTIONS if q.key == "moral_objective")
    i = ask(mindful, q.key)
    first = say(mindful, i, "Hmm.")
    assert first["kind"] == "clarify"
    second = say(mindful, i, "Slavery was wrong even when everyone accepted it, it is always wrong whatever people think.")
    assert second["lens"] == "still_wrong" and second["kind"] == "challenge" and second["alternatives"]
    kinds = [say(mindful, i, "It is still wrong, whatever anyone thinks.")["kind"] for _ in range(2)]
    assert kinds == ["swap", "close"]
    draft = mindful.post(f"/api/worldview/{i}/close").json()
    assert draft["statement"] == "It is still wrong, whatever anyone thinks." and draft["status"] in ("tentative", "unresolved")
    assert db.scalar(select(Position)) is None
    assert mindful.post(f"/api/worldview/{i}/answer", json={"text": "more"}).status_code == 409


def test_new_answer_against_a_saved_position_is_raised_as_a_question(mindful: TestClient) -> None:
    mindful.post("/api/positions", json={"dimension": "metaphysics", "topic": "Determinism", "statement": "All is caused.", "question_key": "determinism", "lens": "fixed", "status": "confirmed"})
    q = next(q for q in QUESTIONS if q.key == "freedom_responsibility")
    i = ask(mindful, q.key)
    t = say(mindful, i, "We are always responsible for what we choose, there is no excuse.")
    assert t["lens"] == "responsible" and t["kind"] == "tension" and t["tensions"][0]["statement"] == "All is caused."
    assert mindful.get("/api/positions").json()[0]["statement"] == "All is caused."


def test_questions_vary_and_run_out(mindful: TestClient) -> None:
    seen, dims = set(), []
    while (d := mindful.post("/api/worldview/next", json={}).json()["dialogue"]) is not None:
        assert d["question"]["key"] not in seen
        seen.add(d["question"]["key"])
        dims.append(d["question"]["dimension"])
        say(mindful, d["id"], "Maybe.")
    assert len(seen) == len(QUESTIONS) and len(set(dims[:7])) == 7


def test_position_history_is_kept(mindful: TestClient) -> None:
    body = {"dimension": "ethics", "topic": "Lying", "statement": "Never lie.", "status": "confirmed", "confidence": "high"}
    p = mindful.post("/api/positions", json=body).json()
    r = mindful.put(f"/api/positions/{p['id']}", json={**body, "statement": "Lie only to save a life.", "reason": "The murderer at the door"}).json()
    assert r["statement"] == "Lie only to save a life." and r["history"][0]["before"] == {"statement": "Never lie."} and r["history"][0]["reason"] == "The murderer at the door"
    same = mindful.put(f"/api/positions/{p['id']}", json={**body, "statement": "Lie only to save a life."}).json()
    assert len(same["history"]) == 1


# ---------------------------------------------------------------- library, learning
def test_quotes_need_a_work_and_a_page(mindful: TestClient) -> None:
    i = mindful.post("/api/library", json={"catalogue_key": RESOURCES[0].key}).json()
    assert i["verified_by"] == "Catalogue" and i["title"] == RESOURCES[0].title
    assert mindful.post("/api/library", json={"catalogue_key": RESOURCES[0].key}).status_code == 409
    assert mindful.post("/api/notes", json={"kind": "quote", "text": "x", "item_id": i["id"]}).status_code == 422
    assert mindful.post("/api/notes", json={"kind": "quote", "text": "x", "item_id": i["id"], "page": "12"}).status_code == 201
    done = mindful.put(f"/api/library/{i['id']}", json={**{k: i[k] for k in ("kind", "title", "authors", "year", "url")}, "status": "done", "concepts": [c["key"] for c in i["concepts"]]}).json()
    assert done["finished_on"] == "2027-01-20" and done["verified_by"] == "Catalogue" and done["progress"] == 1
    changed = mindful.put(f"/api/library/{i['id']}", json={"title": "Other"}).json()
    assert changed["verified_by"] == ""


def test_catalogue_lookup_reads_both_services_and_survives_one_failing(mindful: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    ol = {"docs": [{"key": "/works/OL1W", "title": "Critique of Pure Reason", "author_name": ["Immanuel Kant"], "first_publish_year": 1781}, {"title": "no key"}]}
    cr = {"message": {"items": [{"DOI": "10.1/x", "title": ["On Kant"], "author": [{"given": "A", "family": "B"}], "issued": {"date-parts": [[2001]]}, "type": "journal-article"}, {"DOI": "10.1/y"}]}}
    monkeypatch.setattr(lookup, "get", lambda url, *_: json.dumps(ol if "openlibrary" in url else cr).encode())
    r = mindful.get("/api/library/lookup?q=kant reason").json()
    assert [(x["title"], x["verified_by"], x["year"]) for x in r["items"]] == [("Critique of Pure Reason", "Open Library", 1781), ("On Kant", "Crossref", 2001)] and r["failed"] == []

    def half(url: str, *_: object) -> bytes:
        if "crossref" in url:
            raise lookup_error
        return json.dumps(ol).encode()
    from app.services.http import FetchError
    lookup_error = FetchError("down")
    monkeypatch.setattr(lookup, "get", half)
    r = mindful.get("/api/library/lookup?q=kant reason").json()
    assert len(r["items"]) == 1 and r["failed"] == ["Crossref"]


def test_recommendations_explain_themselves_and_include_a_rival(mindful: TestClient) -> None:
    first = mindful.get("/api/learning").json()["recommendations"]
    assert len(first) == 8 and all(r["why"] and r["learn"] and r["before"] and r["questions"] and r["url"] for r in first)
    r = next(r for r in RESOURCES if r.versus)
    i = mindful.post("/api/library", json={"catalogue_key": r.key}).json()
    mindful.put(f"/api/library/{i['id']}", json={**{k: i[k] for k in ("kind", "title", "authors", "year", "url")}, "status": "done", "concepts": list(r.concepts)})
    got = mindful.get("/api/learning").json()
    assert any(x["key"] in r.versus for x in got["recommendations"]) and r.key not in [x["key"] for x in got["recommendations"]]
    assert any(g["resource"] in r.versus for g in got["progress"]["gaps"])
    for k in NODES:
        assert mindful.get(f"/api/learning/pathway/{k}").json()["steps"], k


def test_exercises_do_not_show_the_answer_first(mindful: TestClient) -> None:
    body = mindful.get("/api/exercises").text
    assert ITEMS[0].why_en not in body and ARGUMENTS[0].weak_en not in body
    r = mindful.post(f"/api/exercises/{ITEMS[0].key}", json={"answer": ITEMS[0].answer}).json()
    assert r["right"] and r["why"]
    k = ARGUMENTS[0].key
    assert mindful.post(f"/api/exercises/{k}", json={}).status_code == 422
    r = mindful.post(f"/api/exercises/{k}", json={"premises": ["One premise"], "conclusion": "A conclusion"}).json()
    assert r["weak"] and mindful.put(f"/api/attempts/{r['attempt_id']}", json={"understood": "partly"}).status_code == 204
    assert mindful.get(f"/api/exercises/{k}/hint/0").json()["hint"] and mindful.get(f"/api/exercises/{k}/hint/99").status_code == 404


# ---------------------------------------------------------------- memory and map
def test_memory_is_visible_correctable_and_can_be_switched_off(mindful: TestClient) -> None:
    mindful.get("/api/concepts/kant")
    m = mindful.get("/api/memory").json()
    assert m["interests"][0]["key"] == "kant" and m["interests"][0]["basis"] == "inferred" and m["interests"][0]["reasons"]
    mindful.put("/api/memory-inferred", json={"concept": "kant", "hidden": True})
    m = mindful.get("/api/memory").json()
    assert not m["interests"] and m["hidden"][0]["key"] == "kant"
    mindful.put("/api/memory-inferred", json={"concept": "kant", "hidden": False})
    mindful.put("/api/memory-switch", json={"category": "interests", "on": False})
    assert not mindful.get("/api/memory").json()["interests"]
    i = mindful.post("/api/memory", json={"category": "ambitions", "text": "Teach"}).json()["id"]
    mindful.put(f"/api/memory/{i}", json={"category": "ambitions", "text": "Teach history"})
    assert mindful.get("/api/memory").json()["items"][0]["basis"] == "corrected"
    mindful.post("/api/memory", json={"category": "learning", "text": "I want to understand Spinoza"})
    assert [x["key"] for x in mindful.get("/api/memory").json()["interests"]] == ["spinoza"]
    mindful.put("/api/memory-switch", json={"category": "learning", "on": False})
    assert not mindful.get("/api/memory").json()["interests"]


def test_conversation_memory_off_stores_nothing(mindful: TestClient) -> None:
    mindful.put("/api/memory-switch", json={"category": "conversations", "on": False})
    r = mindful.post("/api/companion", json={"text": "Tell me about Kant"}).json()
    assert not r["stored"] and "Kant" in r["messages"][1]["text"] and mindful.get("/api/companion").json()["messages"] == []


def test_map_links_own_notes_and_keeps_influence_apart_from_similarity(mindful: TestClient, world: dict[str, int]) -> None:
    n = mindful.post("/api/notes", json={"text": "Duty and rules", "concepts": ["kant", "nonsense"]}).json()
    assert [c["key"] for c in n["concepts"]] == ["kant"]
    mindful.post("/api/graph/links", json={"a": f"note:{n['id']}", "b": f"event:{world['war']}", "explanation": "Duty in war"})
    g = mindful.get("/api/graph").json()
    refs = {x["ref"] for x in g["nodes"]}
    assert {"concept:kant", f"note:{n['id']}", f"event:{world['war']}"} <= refs
    assert {"influence", "similar", "mine"} <= {e["type"] for e in g["edges"]}
    assert all(e["a"] in refs and e["b"] in refs for e in g["edges"])
    small = mindful.get("/api/graph?center=concept:kant&depth=1").json()
    assert 1 < len(small["nodes"]) < len(g["nodes"])
    hits = mindful.get("/api/search?q=missile attack strait").json()
    assert hits[0]["ref"] == f"event:{world['war']}"


# ---------------------------------------------------------------- observatory
def test_events_filter_and_timeline(api: TestClient, world: dict[str, int]) -> None:
    assert api.get("/api/observatory?period=24h").json()["total"] == 2
    assert api.get("/api/observatory?domain=science").json()["total"] == 1
    assert api.get("/api/observatory?period=custom").status_code == 422
    day = (now() - timedelta(hours=30)).date().isoformat()
    assert [e["id"] for e in api.get(f"/api/observatory?period=custom&start={day}&end={day}").json()["items"]].count(world["science"]) == 1
    t = api.get("/api/observatory/timeline?period=30d").json()
    assert sum(d["count"] for d in t["days"]) == 3 and t["earliest"]
    api.put(f"/api/events/{world['war']}/state", json={"state": "following"})
    assert [e["id"] for e in api.get("/api/observatory?following=true").json()["items"]] == [world["war"]]


def test_report_has_every_part_and_marks_its_basis(api: TestClient, world: dict[str, int]) -> None:
    r = api.get(f"/api/observatory/{world['energy']}").json()
    assert r["what"] and r["background"]["text"] and r["mechanisms"]["text"] and r["interpretations"]["items"] and r["monitor"]["items"] and r["reading"]
    assert r["background"]["basis"] == "general" and r["ai"] is None and "Only one source" in r["interpretations"]["items"][0]
    assert api.post(f"/api/observatory/{world['energy']}/analyse").status_code == 409
    assert api.get("/api/observatory/99999").status_code == 404


def test_connections_are_typed_sourced_and_limited(api: TestClient, world: dict[str, int]) -> None:
    items = api.get("/api/observatory/connections").json()["items"]
    assert items, "the energy and conflict events share a mechanism"
    x = items[0]
    assert {x["a"], x["b"]} == {"energy", "conflict"} and x["type"] and x["url"].startswith("https://") and x["limit"]


def test_fields_can_be_removed_and_added(api: TestClient, world: dict[str, int]) -> None:
    before = api.get("/api/observatory").json()["items"]
    gone = before[0]["domain"]
    assert next(f for f in api.put(f"/api/observatory/fields/{gone}?removed=true").json() if f["key"] == gone)["removed"]
    left = api.get("/api/observatory").json()["items"]
    assert left and gone not in {e["domain"] for e in left}
    assert api.post("/api/observatory/fields", json={"name": "Mine", "words": ["a", " "]}).status_code == 422
    word = max(before[0]["title"].split(), key=len)
    own = api.post("/api/observatory/fields", json={"name": "Mine", "words": [word]}).json()[-1]
    back = api.get(f"/api/observatory?domain={own['key']}").json()["items"]
    assert before[0]["id"] in {e["id"] for e in back} and all("Mine" in e["own_fields"] for e in back)
    api.put("/api/briefing", json={"frequency": "daily", "domains": [own["key"], gone]})  # saving the briefing keeps the fields
    assert api.get("/api/briefing").json()["prefs"]["domains"] == [own["key"]]
    b = api.post("/api/briefing").json()
    assert {i["id"] for s in b["sections"] for i in s["items"]} == {e["id"] for e in back}
    assert own["key"] not in {f["key"] for f in api.put(f"/api/observatory/fields/{own['key']}?removed=true").json()}
    api.put(f"/api/observatory/fields/{gone}?removed=false")
    assert len(api.get("/api/observatory").json()["items"]) == len(before)
    assert api.put("/api/observatory/fields/nonsense?removed=true").status_code == 404


def test_briefing_respects_preferences_and_schedule(api: TestClient, world: dict[str, int], db) -> None:
    b = api.get("/api/briefing").json()["briefing"]
    ids = [i["id"] for s in b["sections"] for i in s["items"]]
    assert sorted(ids) == sorted(world.values()) and all(i["why"] is not None and i["url"] for s in b["sections"] for i in s["items"])
    assert api.get("/api/briefing").json()["briefing"]["id"] == b["id"]  # not rebuilt the same day
    api.put("/api/briefing", json={"frequency": "daily", "domains": ["science", "nonsense"]})
    only = api.post("/api/briefing").json()
    assert {i["domain"] for s in only["sections"] for i in s["items"]} == {"science"}
    assert observatory.briefing_job(db) == {"briefings": 0}
    for x in db.scalars(select(Briefing)):
        x.created_at = now() - timedelta(hours=25)
    db.commit()
    assert observatory.briefing_job(db) == {"briefings": 1}
    st = db.scalar(select(IntellectState))
    assert st.consent_at is None  # choosing a briefing is not consent
    api.put("/api/briefing", json={"frequency": "off", "domains": []})
    db.expire_all()
    assert observatory.due(db.scalar(select(IntellectState)), None, now()) is False


def test_followed_event_shows_how_the_assessment_changed(api: TestClient, world: dict[str, int], db) -> None:
    from app.models import Source
    api.put(f"/api/events/{world['war']}/state", json={"state": "following"})
    src = list(db.scalars(select(Source).order_by(Source.id)))
    ev = db.get(Event, world["war"])
    a = Article(source_id=src[5].id, url="https://example.com/2", title="Missile attack closes Strait of Hormuz to tankers, officials confirm", summary="Fighting near the Strait of Hormuz and a missile strike closed it.", published_at=now(), domain="conflict", topics=[], scope="global", evidence_type="official")
    db.add(a)
    db.flush()
    news.cluster(db, [a], {s.id: s for s in src})
    db.commit()
    assert a.event_id == ev.id and db.scalar(select(EventRevision).where(EventRevision.event_id == ev.id).limit(1))
    assert len(api.get(f"/api/observatory/{ev.id}").json()["history"]) >= 1
    assert api.get("/api/intelligence").json()["followed_changes"]


def test_home_works_for_every_view_with_and_without_consent(api: TestClient, world: dict[str, int]) -> None:
    views = ["world", "global", *observatory.VIEWS]
    for v in views:
        r = api.get(f"/api/intelligence?view_={v}")
        assert r.status_code == 200 and not r.json()["consent"] and r.json()["interests"] == []
    api.post("/api/intellect/consent")
    api.post("/api/notes", json={"kind": "question", "text": "Is duty enough?", "concepts": ["kant"]})
    h = api.get("/api/intelligence").json()
    assert h["recommendations"] and h["unresolved"][0]["text"] == "Is duty enough?" and h["challenge"]["question"]["text"] and h["briefing"] and h["science"]


# ---------------------------------------------------------------- companion
def test_companion_answers_from_the_map_with_sources(mindful: TestClient) -> None:
    r = mindful.post("/api/companion", json={"text": "Compare Kant and Hume"}).json()["messages"][1]
    assert "Kant" in r["text"] and "Hume" in r["text"] and len(r["meta"]["sources"]) >= 2 and r["meta"]["mode"] == "local"
    c = mindful.post("/api/companion", json={"mode": "challenge", "text": "Morality is only what society agrees on, because every culture has its own rules and nobody can prove one right."}).json()["messages"][1]
    assert "objection" in c["text"].lower()
    n = mindful.post("/api/companion", json={"text": "xyzzy plugh"}).json()["messages"][1]
    assert "nothing on this" in n["text"]


def test_companion_speaks_french(mindful: TestClient) -> None:
    mindful.patch("/api/me", json={"language": "fr"})
    r = mindful.post("/api/companion", json={"text": "Parle-moi de Kant"}).json()["messages"][1]["text"]
    assert "Pour aller plus loin" in r and "Ses liens" in r


def test_every_concept_is_found_by_its_name() -> None:
    missed = [k for k, n in NODES.items() if k not in companion.mentioned(f"What about {n[1]}?") or k not in companion.mentioned(f"Que dire de {n[2]} ?")]
    assert missed == []
