"""Regular reports: which period they cover, when they are due, and that one failure stays alone."""
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.models import ReportSchedule, SavedReport
from app.services import reports, schedule

from .conftest import make_client


def add(api: TestClient, kind: str = "monthly", frequency: str = "month", want: int = 201) -> dict:
    r = api.post("/api/report-schedules", json={"kind": kind, "frequency": frequency})
    assert r.status_code == want, r.text
    return r.json()


def test_first_report_covers_the_last_complete_month(api: TestClient, history: dict) -> None:
    made = add(api)
    r = api.get(f"/api/saved-reports/{made['report']}").json()
    assert r == api.post("/api/reports/preview", json={"kind": "monthly", "anchor": "2026-12-31"}).json()
    d = api.get("/api/report-schedules").json()
    assert d["schedules"][0]["next"] == "2027-02-01"
    assert (d["saved"][0]["title"], d["saved"][0]["opened"]) == (r["title"], True)
    add(api, want=409)


@pytest.mark.parametrize("kind", list(schedule.FREQUENCIES))
def test_every_type_can_be_prepared_and_exported(api: TestClient, history: dict, kind: str) -> None:
    i = add(api, kind, schedule.FREQUENCIES[kind][0])["report"]
    assert api.get(f"/api/saved-reports/{i}/pdf").content[:5] == b"%PDF-"
    assert api.get(f"/api/saved-reports/{i}/xlsx").content[:2] == b"PK"
    assert api.get(f"/api/saved-reports/{i}/csv").status_code == 200


def test_a_monthly_report_cannot_be_weekly(api: TestClient, history: dict) -> None:
    add(api, "monthly", "week", 422)
    add(api, "unknown", "month", 422)


def test_job_waits_for_the_period_to_end_and_runs_once(api: TestClient, db, history: dict) -> None:
    add(api)
    assert schedule.job(db, date(2027, 1, 31)) == {"prepared": 0, "failed": 0}
    assert schedule.job(db, date(2027, 2, 1)) == {"prepared": 1, "failed": 0}
    assert schedule.job(db, date(2027, 2, 1)) == {"prepared": 0, "failed": 0}
    assert schedule.job(db, date(2027, 6, 9)) == {"prepared": 1, "failed": 0}  # only the latest complete month, not every missed one
    assert [r.content["period"] for r in db.scalars(select(SavedReport).order_by(SavedReport.id))][1:] == ["2027-01", "2027-05"]


def test_one_failure_does_not_stop_the_others(api: TestClient, db, history: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    add(api, "savings")
    add(api, "forecast")
    real = reports.build

    def broken(ctx, kind, *a):
        if kind == "savings":
            raise RuntimeError("private detail")
        return real(ctx, kind, *a)
    monkeypatch.setattr(reports, "build", broken)
    assert schedule.job(db, date(2027, 2, 1)) == {"prepared": 1, "failed": 1}
    assert [s["error"] for s in api.get("/api/report-schedules").json()["schedules"]] == ["RuntimeError", ""]
    monkeypatch.setattr(reports, "build", real)
    assert schedule.job(db, date(2027, 2, 2)) == {"prepared": 1, "failed": 0}
    assert api.get("/api/report-schedules").json()["schedules"][0]["error"] == ""


def test_pause_stop_and_delete(api: TestClient, db, history: dict) -> None:
    made = add(api)
    assert api.patch(f"/api/report-schedules/{made['id']}?active=false").status_code == 204
    assert api.get("/api/report-schedules").json()["schedules"][0]["next"] is None
    assert schedule.job(db, date(2027, 3, 1)) == {"prepared": 0, "failed": 0}
    assert api.delete(f"/api/report-schedules/{made['id']}").status_code == 204
    assert api.get(f"/api/saved-reports/{made['report']}").status_code == 200
    assert api.delete(f"/api/saved-reports/{made['report']}").status_code == 204
    assert api.get(f"/api/saved-reports/{made['report']}").status_code == 404


def test_nobody_else_can_reach_them(api: TestClient, db, history: dict) -> None:
    made = add(api)
    other = make_client("b@example.com")
    assert other.get("/api/report-schedules").json()["saved"] == []
    for call in (other.get(f"/api/saved-reports/{made['report']}"), other.get(f"/api/saved-reports/{made['report']}/pdf"), other.delete(f"/api/saved-reports/{made['report']}"),
                 other.patch(f"/api/report-schedules/{made['id']}?active=false"), other.delete(f"/api/report-schedules/{made['id']}")):
        assert call.status_code == 404
    assert db.scalar(select(ReportSchedule)).active
