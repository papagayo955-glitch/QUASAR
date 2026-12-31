"""Overview, patterns, reports, analyst."""

from datetime import date
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, select

from ..config import get_settings
from ..deps import Ctx
from ..models import ChatMessage, PendingAction
from ..services import analyst, insights, recurring, reports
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


class ReportIn(BaseModel):
    kind: Literal["monthly", "quarterly", "annual", "income_expense", "savings", "subscriptions", "forecast", "salary", "lifestyle", "economic"]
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
    r = report_preview(body, c)
    data, mime = {"pdf": (reports.to_pdf, "application/pdf"), "csv": (reports.to_csv, "text/csv; charset=utf-8"),
                  "xlsx": (reports.to_xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}[fmt]
    return Response(data(r), media_type=mime, headers={"Content-Disposition": f'attachment; filename="{body.kind}-{r["generated"]}.{fmt}"'})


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
