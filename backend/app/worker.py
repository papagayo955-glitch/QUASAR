"""Scheduled fetching. Run as its own process: python -m app.worker

APScheduler replaces Celery and Redis: there are four light periodic jobs and one instance, so a broker would add
operations work without adding capability. See docs/ARCHITECTURE.md for when to revisit this.
"""

import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.schedulers.blocking import BlockingScheduler
from sqlalchemy import text

from .db import SessionLocal
from .services import indicators, news, observatory, schedule

log = logging.getLogger("fi.worker")


def _locked(lock: int, fn: str) -> None:
    """A PostgreSQL advisory lock keeps two instances from running the same job."""
    with SessionLocal() as gate, SessionLocal() as db:
        if not gate.execute(text("select pg_try_advisory_lock(:k)"), {"k": lock}).scalar():
            return
        try:
            log.info("%s: %s", fn, {"news": news.ingest, "indicators": indicators.refresh, "briefings": observatory.briefing_job, "reports": schedule.job}[fn](db))
        except Exception:
            log.exception("%s failed", fn)
        finally:
            gate.execute(text("select pg_advisory_unlock(:k)"), {"k": lock})


def _add(s: BackgroundScheduler | BlockingScheduler) -> None:
    from datetime import datetime, timedelta
    s.add_job(_locked, "interval", hours=1, args=[7101, "news"], next_run_time=datetime.now(), max_instances=1, coalesce=True)
    s.add_job(_locked, "interval", hours=12, args=[7102, "indicators"], next_run_time=datetime.now(), max_instances=1, coalesce=True)
    s.add_job(_locked, "interval", minutes=30, args=[7103, "briefings"], next_run_time=datetime.now() + timedelta(minutes=5), max_instances=1, coalesce=True)
    s.add_job(_locked, "interval", minutes=30, args=[7104, "reports"], next_run_time=datetime.now() + timedelta(minutes=2), max_instances=1, coalesce=True)


def start() -> BackgroundScheduler:
    s = BackgroundScheduler()
    _add(s)
    s.start()
    return s


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    b = BlockingScheduler()
    _add(b)
    b.start()
