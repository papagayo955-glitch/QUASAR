"""Overview, patterns, reports, analyst."""

from datetime import date
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import delete, select

from ..config import get_settings
from ..deps import Ctx
from ..models import ChatMessage, PendingAction, ReportSchedule, SavedReport
from ..services import analyst, insights, recurring, reports, schedule
from ..services.ledger import Ledger
from ..services.llm import AIUnavailable
from ..services.overview import overview, series
from .finance import goal_views, own

router = APIRouter(tags=["insight"])
Gran = Literal["day", "week", "month", "quarter", "year"]
DEFAULT_N = {"day": 30, "week": 26, "month": 12, "quarter": 8, "year": 5}


@router.get("/overview")
def get_overview(c: Ctx = Depends(), granularity: Gran = "month", anchor: date | None = None) -> dict[str, Any]:
    led = Ledger(c.db, c.user)
    rec = recurring.detect(led, c.today)
    gs = goal_views(c)
    a = anchor or c.today
    active = [g for g in gs if g["status"] == "active"]
    return {**overview(led, rec, granularity, a, c.today), "series": series(led, granularity, a, DEFAULT_N[granularity], c.today),
            "insights": insights.build(led, rec, gs, c.today, c.lang), "upcoming": recurring.upcoming(rec, c.today, 31), "goals": active,
            "first_date": led.first.isoformat() if led.first else None, "last_date": led.last.isoformat() if led.last else None,
            "has_accounts": bool(led.accounts), "has_transactions": bool(led.tx)}


@router.get("/patterns")
def patterns(c: Ctx = Depends()) -> dict[str, Any]:
    led = Ledger(c.db, c.user)
    rec = recurring.detect(led, c.today)
    return {"insights": insights.build(led, rec, goal_views(c), c.today, c.lang), "recurring": rec, "seasonality": insights.seasonality(led, c.today),
            "full_months": len(led.full_months(c.today, 60))}


Kind = Literal["monthly", "quarterly", "annual", "income_expense", "savings", "subscriptions", "forecast", "salary", "lifestyle", "economic"]


class ReportIn(BaseModel):
    kind: Kind
    anchor: date | None = None
    options: dict[str, Any] = Field(default_factory=dict)


@router.post("/reports/preview")
def report_preview(body: ReportIn, c: Ctx = Depends()) -> dict[str, Any]:
    try:
        return reports.build(c, body.kind, body.anchor or c.today, body.options)
    except (TypeError, ValueError) as e:
        raise HTTPException(422, "These report options are not valid.") from e


@router.post("/reports/{fmt}")
def report_file(fmt: Literal["pdf", "csv", "xlsx"], body: ReportIn, c: Ctx = Depends()) -> Response:
    return as_file(report_preview(body, c), fmt)


def as_file(content: dict[str, Any], fmt: str) -> Response:
    data, mime = {"pdf": (reports.to_pdf, "application/pdf"), "csv": (reports.to_csv, "text/csv; charset=utf-8"),
                  "xlsx": (reports.to_xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}[fmt]
    return Response(data(content), media_type=mime, headers={"Content-Disposition": f'attachment; filename="{content["kind"]}-{content["generated"]}.{fmt}"'})


# ---------------------------------------------------------------- regular reports
class ScheduleIn(BaseModel):
    kind: Kind
    frequency: Literal["week", "month", "quarter", "year"]
    options: dict[str, Any] = Field(default_factory=dict, max_length=5)

    @model_validator(mode="after")
    def fits(self) -> "ScheduleIn":
        if self.frequency not in schedule.FREQUENCIES[self.kind]:
            raise ValueError("This report cannot be prepared that often.")
        return self


@router.get("/report-schedules")
def schedules(c: Ctx = Depends()) -> dict[str, Any]:
    rows = c.db.scalars(select(ReportSchedule).where(ReportSchedule.user_id == c.user.id).order_by(ReportSchedule.id))
    saved = c.db.execute(select(SavedReport.id, SavedReport.schedule_id, SavedReport.opened, SavedReport.created_at, *(SavedReport.content[k].as_string().label(k) for k in ("kind", "title", "period", "generated")))
                         .where(SavedReport.user_id == c.user.id).order_by(SavedReport.id.desc()).limit(200))
    return {"frequencies": schedule.FREQUENCIES, "schedules": [{"id": s.id, "kind": s.kind, "frequency": s.frequency, "options": s.options, "active": s.active, "error": s.error,
            "next": d.isoformat() if (d := schedule.next_date(s, c.today)) else None} for s in rows],
            "saved": [{**r._mapping, "created_at": r.created_at.isoformat()} for r in saved]}


@router.post("/report-schedules", status_code=201)
def add_schedule(body: ScheduleIn, c: Ctx = Depends()) -> dict[str, int]:
    """The report for the last complete period is prepared at once, so its content can be checked straight away."""
    have = list(c.db.scalars(select(ReportSchedule).where(ReportSchedule.user_id == c.user.id)))
    if any((s.kind, s.frequency, s.options) == (body.kind, body.frequency, body.options) for s in have):
        raise HTTPException(409, "This report is already prepared regularly.")
    if len(have) >= 20:
        raise HTTPException(409, "Twenty regular reports is the limit. Remove one first.")
    s = ReportSchedule(user_id=c.user.id, **body.model_dump())
    c.db.add(s)
    c.db.flush()
    try:
        r = schedule.prepare(c.db, c.user, s, c.today)
    except (TypeError, ValueError) as e:
        c.db.rollback()
        raise HTTPException(422, "These report options are not valid.") from e
    return {"id": s.id, "report": r.id}


@router.patch("/report-schedules/{id_}", status_code=204)
def pause(id_: int, active: bool, c: Ctx = Depends()) -> None:
    own(c.db, ReportSchedule, id_, c.user.id).active = active
    c.db.commit()


@router.delete("/report-schedules/{id_}", status_code=204)
def remove_schedule(id_: int, c: Ctx = Depends()) -> None:
    """Reports already prepared stay."""
    c.db.delete(own(c.db, ReportSchedule, id_, c.user.id))
    c.db.commit()


@router.get("/saved-reports/{id_}")
def saved_report(id_: int, c: Ctx = Depends()) -> dict[str, Any]:
    r = own(c.db, SavedReport, id_, c.user.id)
    r.opened = True
    c.db.commit()
    return r.content


@router.get("/saved-reports/{id_}/{fmt}")
def saved_file(id_: int, fmt: Literal["pdf", "csv", "xlsx"], c: Ctx = Depends()) -> Response:
    return as_file(own(c.db, SavedReport, id_, c.user.id).content, fmt)


@router.delete("/saved-reports/{id_}", status_code=204)
def remove_saved(id_: int, c: Ctx = Depends()) -> None:
    c.db.delete(own(c.db, SavedReport, id_, c.user.id))
    c.db.commit()


# ---------------------------------------------------------------- analyst
class Question(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


def msg_view(m: ChatMessage) -> dict[str, Any]:
    return {"id": m.id, "role": m.role, "text": m.text, "meta": m.meta, "created_at": m.created_at.isoformat()}


def pending(c: Ctx) -> list[dict[str, Any]]:
    return [{"id": p.id, "action": p.action, "summary": p.summary, "payload": p.payload} for p in c.db.scalars(
        select(PendingAction).where(PendingAction.user_id == c.user.id, PendingAction.status == "pending").order_by(PendingAction.id))]


@router.get("/analyst")
def conversation(c: Ctx = Depends()) -> dict[str, Any]:
    rows = list(c.db.scalars(select(ChatMessage).where(ChatMessage.user_id == c.user.id).order_by(ChatMessage.id.desc()).limit(60)))
    return {"messages": [msg_view(m) for m in reversed(rows)], "pending": pending(c),
            "mode": "ai" if get_settings().ai_configured and c.user.settings.get("ai_enabled") else "local", "configured": get_settings().ai_configured}


@router.post("/analyst")
def ask(body: Question, c: Ctx = Depends()) -> dict[str, Any]:
    box = analyst.Toolbox(c.db, c.user, c.today, c.lang)
    use_ai = get_settings().ai_configured and bool(c.user.settings.get("ai_enabled"))
    mode, note = "local", ""
    if use_ai:
        rows = list(c.db.scalars(select(ChatMessage).where(ChatMessage.user_id == c.user.id).order_by(ChatMessage.id.desc()).limit(12)))
        hist = [{"role": m.role, "content": m.text} for m in reversed(rows)]
        while hist and hist[0]["role"] != "user":
            hist.pop(0)
        try:
            text, used = analyst.answer_ai(box, hist, body.text)
            mode = "ai"
        except AIUnavailable as e:
            note = str(e)
            box = analyst.Toolbox(c.db, c.user, c.today, c.lang)
    if mode == "local":
        text, used = analyst.answer_local(box, body.text)
    q = ChatMessage(user_id=c.user.id, role="user", text=body.text)
    c.db.add(q)
    c.db.flush()
    a = ChatMessage(user_id=c.user.id, role="assistant", text=text, meta={"mode": mode, "tools": used, "sources": box.sources[:12], "note": note})
    c.db.add(a)
    c.db.commit()
    return {"messages": [msg_view(q), msg_view(a)], "pending": pending(c)}


@router.delete("/analyst", status_code=204)
def clear(c: Ctx = Depends()) -> None:
    c.db.execute(delete(ChatMessage).where(ChatMessage.user_id == c.user.id))
    c.db.commit()


@router.post("/analyst/actions/{id_}/{decision}")
def decide(id_: int, decision: Literal["confirm", "reject"], c: Ctx = Depends()) -> dict[str, Any]:
    p = own(c.db, PendingAction, id_, c.user.id)
    if p.status != "pending":
        raise HTTPException(409, "This suggestion was already handled.")
    if decision == "confirm":
        try:
            analyst.apply_action(c.db, c.user, p, c.today)
        except ValueError as e:
            raise HTTPException(422, str(e)) from e
    p.status = "done" if decision == "confirm" else "rejected"
    c.db.commit()
    return {"pending": pending(c)}
