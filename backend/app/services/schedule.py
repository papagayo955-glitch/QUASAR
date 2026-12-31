"""Prepares the reports a person asked for regularly. Each covers the last complete period."""

import logging
from datetime import date, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..deps import Ctx
from ..models import ReportSchedule, SavedReport, User
from . import reports
from .common import period_bounds

log = logging.getLogger("fi.schedule")

# How often each type makes sense. A monthly report every week would show the same month four times.
FREQUENCIES: dict[str, tuple[str, ...]] = {
    "monthly": ("month",), "quarterly": ("quarter",), "annual": ("year",), "income_expense": ("month", "quarter", "year"),
    **{k: ("week", "month", "quarter", "year") for k in ("savings", "subscriptions", "forecast", "salary", "lifestyle", "economic")},
}


def due(s: ReportSchedule, today: date) -> bool:
    return s.active and (s.last_start is None or s.last_start < period_bounds(s.frequency, today)[0])


def next_date(s: ReportSchedule, today: date) -> date | None:
    """When the next one is prepared. None while paused."""
    return None if not s.active else today if due(s, today) else period_bounds(s.frequency, today)[1]


def prepare(db: Session, user: User, s: ReportSchedule, today: date) -> SavedReport:
    start = period_bounds(s.frequency, today)[0]
    options: dict[str, Any] = {**s.options, "granularity": s.frequency} if s.kind == "income_expense" else s.options
    content = reports.build(Ctx(db, user, today), s.kind, start - timedelta(days=1), options)
    r = SavedReport(user_id=user.id, schedule_id=s.id, content=content)
    s.last_start, s.error = start, ""
    db.add(r)
    db.commit()
    return r


def job(db: Session, today: date | None = None) -> dict[str, int]:
    """One failing report must not hold back the others. It is tried again at the next run, and the reason is shown."""
    today = today or date.today()
    done = failed = 0
    for id_ in [s.id for s in db.scalars(select(ReportSchedule).where(ReportSchedule.active)) if due(s, today)]:
        s = db.get(ReportSchedule, id_)
        user = db.get(User, s.user_id) if s else None
        if not s or not user:
            continue
        try:
            prepare(db, user, s, today)
            done += 1
        except Exception as e:
            log.exception("report schedule %s failed", id_)
            db.rollback()
            if again := db.get(ReportSchedule, id_):
                again.error = type(e).__name__
                db.commit()
            failed += 1
    return {"prepared": done, "failed": failed}
