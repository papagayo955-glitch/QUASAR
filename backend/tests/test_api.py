import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient

from app.main import app

from .conftest import HEADERS, cats, make_client

BANK = """Titulaire;M X
Compte;0001

Date opération;Libellé;Débit;Crédit
05/01/2027;CARTE 04/01 CARREFOUR CITY;-23,45;
05/01/2027;CARTE 04/01 BOULANGERIE;1,20;
05/01/2027;CARTE 04/01 BOULANGERIE;1,20;
06/01/2027;VIR SALAIRE ACME;;2 100,00
99/01/2027;ligne cassée;5,00;
"""


# ---------------------------------------------------------------- access
def test_everything_private_needs_a_session() -> None:
    c = TestClient(app, headers=HEADERS)
    public = {"/api/health", "/api/auth/login", "/api/auth/register", "/api/auth/logout", "/api/auth/config", "/api/openapi.json", "/api/docs"}
    checked = 0
    for path, ops in app.openapi()["paths"].items():
        if path in public:
            continue
        url = path.replace("{id_}", "1").replace("{fmt}", "pdf").replace("{decision}", "confirm")
        for method in ops:
            assert c.request(method, url, json={}).status_code == 401, (method, path)
            checked += 1
    assert checked > 50


def test_cross_site_requests_are_refused(api: TestClient) -> None:
    body = {"name": "X", "opening_date": "2026-01-01"}
    assert api.post("/api/accounts", json=body, headers={"x-requested-with": ""}).status_code == 403
    assert api.post("/api/accounts", json=body, headers={"origin": "https://evil.example"}).status_code == 403
    assert api.post("/api/accounts", json=body, headers={"origin": "http://localhost:3000"}).status_code == 201


def test_login_logout_and_throttle() -> None:
    c = make_client()
    assert "httponly" in c.post("/api/auth/login", json={"email": "A@example.com", "password": "correct horse 9"}).headers["set-cookie"].lower()
    c.post("/api/auth/logout")
    assert c.get("/api/me").status_code == 401
    codes = [c.post("/api/auth/login", json={"email": "a@example.com", "password": "nope"}).status_code for _ in range(9)]
    assert codes == [401] * 8 + [429]


def test_weak_password_and_duplicate_account() -> None:
    c = make_client()
    assert c.post("/api/auth/register", json={"email": "b@example.com", "password": "short"}).status_code == 422
    assert c.post("/api/auth/register", json={"email": "b@example.com", "password": "aaaaaaaaaaaaaa"}).status_code == 422
    assert c.post("/api/auth/register", json={"email": "a@example.com", "password": "correct horse 9"}).status_code == 409


def test_users_cannot_reach_each_other(api: TestClient, account: int) -> None:
    k = cats(api)
    t = api.post("/api/transactions", json={"account_id": account, "date": "2027-01-02", "amount": -5, "description": "x"}).json()["id"]
    g = api.post("/api/goals", json={"name": "G", "target_amount": 100}).json()["id"]
    s = api.post("/api/subscriptions", json={"name": "S", "price": 5}).json()["id"]
    b = make_client("b@example.com")
    own = b.post("/api/accounts", json={"name": "B", "opening_date": "2026-01-01"}).json()["id"]
    assert b.get("/api/transactions").json()["total"] == 0
    for r in (b.delete(f"/api/transactions/{t}"), b.delete(f"/api/accounts/{account}"), b.delete(f"/api/goals/{g}"), b.delete(f"/api/subscriptions/{s}"),
              b.post("/api/transactions", json={"account_id": account, "date": "2027-01-02", "amount": -5}),
              b.post("/api/transactions", json={"account_id": own, "date": "2027-01-02", "amount": -5, "category_id": k["rent"]})):
        assert r.status_code == 404
    assert api.get("/api/transactions").json()["total"] == 1


# ---------------------------------------------------------------- import
def upload(api: TestClient, account: int, text: str, enc: str = "cp1252") -> dict:
    r = api.post("/api/imports", data={"account_id": account}, files={"file": ("bank.csv", text.encode(enc), "text/csv")})
    assert r.status_code == 201, r.text
    return r.json()


def test_french_bank_file(api: TestClient, account: int) -> None:
    p = upload(api, account, BANK)
    assert p["summary"] == {"total": 5, "importable": 4, "duplicates": 0, "repeats": 1, "problems": 1, "money_in": 2100.0, "money_out": 25.85}
    assert api.get("/api/transactions").json()["total"] == 0  # nothing saved before confirmation
    r = api.post(f"/api/imports/{p['batch_id']}/commit", json={})
    assert r.json()["imported"] == 4
    rows = api.get("/api/transactions").json()["items"]
    assert {x["amount"] for x in rows} == {-23.45, -1.2, 2100.0}
    assert rows[-1]["original"]["Libellé"].startswith("CARTE")
    names = {v: n for n, v in cats(api).items()}
    assert {names[x["category_id"]] for x in rows if "CARREFOUR" in x["description"]} == {"groceries"}
    assert api.post(f"/api/imports/{p['batch_id']}/commit", json={}).status_code == 409
    again = upload(api, account, BANK)
    assert again["summary"]["duplicates"] == 4 and again["summary"]["importable"] == 0
    api.delete(f"/api/imports/{p['batch_id']}")
    assert api.get("/api/transactions").json()["total"] == 0


def test_manual_mapping_and_learning(api: TestClient, account: int) -> None:
    k = cats(api)
    p = upload(api, account, "a,b,c\n2027-01-03,-9.50,Zorblax\n2027-01-04,-9.50,Zorblax\n", "utf-8")
    p = api.post(f"/api/imports/{p['batch_id']}/preview", json={"date": 0, "amount": 1, "description": 2, "date_order": "ymd"}).json()
    row = next(r["row"] for r in p["rows"] if r["date"])
    r = api.post(f"/api/imports/{p['batch_id']}/commit", json={"categories": {row: k["sport"]}})
    assert r.json()["imported"] == 2
    assert upload(api, account, "date;libelle;montant\n09/01/2027;Zorblax;-4,00\n")["rows"][0]["category_id"] == k["sport"]


def test_bad_files(api: TestClient, account: int) -> None:
    for raw in (b"", b"\x00\x01\x02;", b"just one line of words"):
        assert api.post("/api/imports", data={"account_id": account}, files={"file": ("x.csv", raw)}).status_code == 422


# ---------------------------------------------------------------- analysis, checked against hand calculations
def test_overview(api: TestClient, history: dict) -> None:
    o = api.get("/api/overview?granularity=month&anchor=2026-12-10").json()
    f = {k: v["value"] for k, v in o["figures"].items()}
    assert (f["income"], f["expense"], f["net"]) == (2000, 1014.99, 985.01)
    assert f["fixed"] + f["variable"] == pytest.approx(f["expense"])
    assert f["savings_rate"] == pytest.approx(985.01 / 2000, abs=1e-4)
    total = 1000 + 12 * 1000 - 8 * 13.49 - 4 * 14.99
    assert f["available"] == pytest.approx(total)
    y = api.get("/api/overview?granularity=year&anchor=2026-06-01").json()["figures"]
    assert y["income"]["value"] == 24000


def test_transfers_and_refunds(api: TestClient, account: int) -> None:
    k = cats(api)
    for amt, cat in ((-300, "transfer"), (-50, "shopping"), (20, "shopping")):
        api.post("/api/transactions", json={"account_id": account, "date": "2027-01-10", "amount": amt, "description": "t", "category_id": k[cat]})
    f = api.get("/api/overview").json()["figures"]
    assert f["income"]["value"] == 0 and f["expense"]["value"] == 30


def test_recurring_and_price_increase(api: TestClient, history: dict) -> None:
    s = api.get("/api/subscriptions").json()
    n = next(c for c in s["candidates"] if c["name"] == "Netflix")
    assert n["price_change"] == {"from": 13.49, "to": 14.99, "pct": 0.1112, "since": "2026-09-09"}
    assert n["annual"] == pytest.approx(179.88)
    assert not any(c["name"] == "Market" for c in s["candidates"])  # shopping habit, not a commitment
    assert any(f["type"] == "price" and f["name"] == "Netflix" for f in s["flags"])


def test_subscription_flags(api: TestClient, history: dict) -> None:
    api.post("/api/subscriptions", json={"name": "Netflix", "merchant_key": "netflix", "price": 14.99, "status": "cancelled", "cancelled_on": "2026-10-20"})
    api.post("/api/subscriptions", json={"name": "Spotify", "price": 11, "last_used": "2026-09-01", "renewal_date": "2027-02-01"})
    api.post("/api/subscriptions", json={"name": "Deezer", "price": 11})
    types = {f["type"] for f in api.get("/api/subscriptions").json()["flags"]}
    assert {"still_charged", "unused", "renewal", "overlap"} <= types


def test_forecast(api: TestClient, history: dict) -> None:
    flat = {"income_growth": 0, "expense_growth": 0, "variable_factor": 1, "unexpected_monthly": 0, "savings_yield": 0}
    body = {"months": 12, "overrides": {"realistic": flat}, "decisions": [{"label": "car", "month": 3, "monthly": -100, "one_off": -1000}]}
    r = api.post("/api/forecast", json=body).json()
    s = r["scenarios"]
    base = r["baseline"]
    assert s["realistic"]["decision_effect"] == pytest.approx(-1000 - 10 * 100)
    assert s["realistic"]["end_balance"] == pytest.approx(r["start_balance"] + 12 * (base["income"] - base["fixed"] - base["variable"]) - 2000, abs=0.05)
    assert s["conservative"]["end_balance"] < s["realistic"]["end_balance"] < s["optimistic"]["end_balance"]
    assert r == api.post("/api/forecast", json=body).json()  # reproducible, the band included


def test_salary_target_example_from_the_brief(api: TestClient) -> None:
    lines = [{"amount": x} for x in (900, 300, 100, 40, 200, 200, 150)] + [{"amount": 500, "saving": True}]
    r = api.post("/api/salary/target", json={"lines": lines, "current_net": 1700}).json()
    assert r["net_monthly"]["value"] == 2390 and r["gap"]["value"] == 690
    assert r["gross_monthly"]["value"] > 2390


def test_simulation(api: TestClient, history: dict) -> None:
    ok = api.post("/api/simulate", json={"changes": [{"category": "rent", "monthly": 750, "replaces": True}]}).json()
    assert ok["figures"]["monthly_impact"]["value"] == pytest.approx(-50)
    bad = api.post("/api/simulate", json={"changes": [{"category": "rent", "monthly": 2100, "replaces": True}]}).json()
    assert bad["verdict"] == "unsustainable"
    broke = api.post("/api/simulate", json={"upfront": 100000}).json()
    assert broke["verdict"] == "unsustainable" and broke["figures"]["buffer_after"]["value"] < 0


def test_simulation_without_data_does_not_guess(api: TestClient) -> None:
    assert api.post("/api/simulate", json={"upfront": 100}).json()["verdict"] == "unknown"


def test_goals_and_conflicts(api: TestClient, history: dict) -> None:
    api.post("/api/goals", json={"name": "Fund", "target_amount": 3000, "saved_amount": 600, "monthly_contribution": 600, "priority": 1, "target_date": "2027-04-01"})
    api.post("/api/goals", json={"name": "Trip", "target_amount": 2000, "monthly_contribution": 600, "priority": 2})
    r = api.get("/api/goals?extra=500").json()
    fund = r["goals"][0]
    assert fund["required_monthly"]["value"] == 800 and fund["projected_months"] == 4 and fund["progress"] == 0.2
    assert r["conflicts"]["over_planned"] and r["conflicts"]["capacity"] == pytest.approx(985.26, abs=1)
    trip = next(x for x in r["shift"] if x["name"] == "Trip")
    assert trip["stops"] or trip["delay_months"] > 0


def test_economic_scenarios(api: TestClient, history: dict) -> None:
    r = api.post("/api/economy/scenario", json={"kind": "rent", "value": 0.1}).json()
    assert r["monthly_change"] == -70
    r = api.post("/api/economy/scenario", json={"kind": "inflation", "value": 0.05}).json()
    assert r["monthly_change"] == pytest.approx(-(300 + 14.74) * 0.05, abs=0.1)
    assert api.post("/api/economy/scenario", json={"kind": "currency", "value": -0.08}).json()["monthly_change"] < 0  # a weaker euro costs money


def test_purchasing_power_has_sources(api: TestClient) -> None:
    items = api.get("/api/prices").json()["items"]
    assert items and all(i["source"] and i["url"] and i["date"] for i in items)
    assert api.post("/api/compare/countries", json={"a": "FR", "b": "PT", "amount": 100}).json() == {"available": False, "a": "FR", "b": "PT"}
    r = api.post("/api/compare/cities", json={"a": "Paris", "b": "Lyon", "other_monthly": 1000}).json()
    assert r["difference"] < 0 and len(r["sources"]) == 2


# ---------------------------------------------------------------- reports, analyst, account
def test_reports_render(api: TestClient, history: dict) -> None:
    for kind in ("monthly", "quarterly", "annual", "income_expense", "savings", "subscriptions", "forecast", "salary", "lifestyle", "economic"):
        body = {"kind": kind, "anchor": "2026-12-15"}
        assert api.post("/api/reports/pdf", json=body).content[:5] == b"%PDF-", kind
        assert zipfile.is_zipfile(io.BytesIO(api.post("/api/reports/xlsx", json=body).content))
        assert api.post("/api/reports/csv", json=body).content.startswith(b"\xef\xbb\xbf")
    assert api.post("/api/reports/pdf", json={"kind": "forecast", "options": {"months": "x"}}).status_code == 422


def test_analyst_uses_recorded_numbers(api: TestClient, history: dict) -> None:
    r = api.post("/api/analyst", json={"text": "How would a 10% rent increase affect me?"}).json()
    m = r["messages"][1]
    assert m["meta"]["mode"] == "local" and "70" in m["text"] and m["meta"]["tools"][0]["tool"] == "economic_scenario"
    api.patch("/api/me", json={"language": "fr"})
    assert "loyer" in api.post("/api/analyst", json={"text": "Et si mon loyer augmente de 10 % ?"}).json()["messages"][1]["text"]


def test_proposals_change_nothing_until_confirmed(api: TestClient, history: dict, db) -> None:
    from datetime import date

    from app.models import User
    from app.services.analyst import Toolbox
    box = Toolbox(db, db.get(User, 1), date(2027, 1, 20), "en")
    assert "search_transactions" not in {s["name"] for s in box.schemas()}  # not offered without consent
    box.call("propose_change", {"action": "add_goal", "summary": "Add a goal", "name": "Laptop", "amount": 1500})
    box.call("propose_change", {"action": "add_goal", "summary": "Add another", "name": "Bike", "amount": 500})
    db.commit()
    a, b = (p["id"] for p in api.get("/api/analyst").json()["pending"])
    assert api.get("/api/goals").json()["goals"] == []
    api.post(f"/api/analyst/actions/{a}/confirm")
    api.post(f"/api/analyst/actions/{b}/reject")
    assert [g["name"] for g in api.get("/api/goals").json()["goals"]] == ["Laptop"]
    assert api.post(f"/api/analyst/actions/{a}/confirm").status_code == 409


def test_export_and_deletion(api: TestClient, history: dict, db) -> None:
    from sqlalchemy import func, select

    from app.db import Base
    z = zipfile.ZipFile(io.BytesIO(api.get("/api/me/export").content))
    assert len(json.loads(z.read("finance.transactions.json"))) == 72
    assert b"password" not in z.read("account.json") and not any("sessions" in n for n in z.namelist())
    assert api.post("/api/me/delete", json={"password": "wrong"}).status_code == 403
    assert api.post("/api/me/delete", json={"password": "correct horse 9"}).status_code == 204
    for t in Base.metadata.sorted_tables:
        if "user_id" in t.c:
            assert db.scalar(select(func.count()).select_from(t)) == 0, t.name


def test_news_and_state(api: TestClient, history: dict, db) -> None:
    from datetime import timedelta

    from app.models import Article, Source, now
    from app.services import news
    news.seed_sources(db)
    s = db.query(Source).limit(2).all()
    arts = [Article(source_id=x.id, url=f"https://example.com/{i}", title="ECB raises deposit rate to 3 percent in surprise decision", summary="The ECB raises its deposit rate.",
                    published_at=now() - timedelta(hours=i), domain="markets", topics=["rates"], scope="europe", evidence_type="official") for i, x in enumerate(s)]
    db.add_all(arts)
    db.flush()
    assert news.cluster(db, arts, {x.id: x for x in s}) == 1  # two outlets, one event
    db.commit()
    r = api.get("/api/economy/news").json()["items"]
    assert len(r) == 1 and len(r[0]["articles"]) == 2
    assert r[0]["impact"]["relevance"]["level"] in ("low", "moderate", "high")
    api.put(f"/api/events/{r[0]['id']}/state", json={"state": "dismissed"})
    assert api.get("/api/economy/news").json()["items"] == []
