from datetime import date
from math import ceil
from typing import Any

from ..models import Goal
from .common import ESTIMATE, PROJECTION, add_months, fig, month_start


def months_between(a: date, b: date) -> int:
    return max((b.year - a.year) * 12 + b.month - a.month, 0)


def view(g: Goal, today: date) -> dict[str, Any]:
    target, saved, contrib = float(g.target_amount), float(g.saved_amount), float(g.monthly_contribution)
    remaining = max(target - saved, 0)
    months_left = months_between(today, g.target_date) if g.target_date else None
    required = remaining / max(months_left, 1) if months_left is not None and remaining else (0.0 if not remaining else None)
    n = 0 if remaining == 0 else (ceil(remaining / contrib - 1e-9) if contrib > 0 else None)
    done = add_months(month_start(today), n) if n is not None and n <= 1200 else None
    late = months_between(g.target_date, done) if done and g.target_date and done > g.target_date else 0
    return {
        "id": g.id, "name": g.name, "kind": g.kind, "target_amount": target, "saved_amount": saved, "monthly_contribution": contrib,
        "target_date": g.target_date.isoformat() if g.target_date else None, "priority": g.priority, "status": g.status,
        "remaining": round(remaining, 2), "progress": round(min(saved / target, 1), 4) if target else 0,
        "required_monthly": fig(required, ESTIMATE, "remaining ÷ months until the target date"),
        "projected_months": n, "projected_date": fig(done.isoformat() if done else None, PROJECTION,  # type: ignore[arg-type]
                                                     "remaining ÷ your monthly contribution, rounded up", "date"),
        "months_late": late, "on_track": bool(done and (not g.target_date or late == 0)),
    }


def conflicts(goals: list[dict[str, Any]], capacity: float | None) -> dict[str, Any]:
    """Do the goals fit together in what the person actually saves each month?"""
    act = sorted([g for g in goals if g["status"] == "active" and g["remaining"] > 0], key=lambda g: g["priority"])
    planned = sum(g["monthly_contribution"] for g in act)
    required = sum(g["required_monthly"]["value"] or g["monthly_contribution"] for g in act)
    out: dict[str, Any] = {"planned": round(planned, 2), "required": round(required, 2),
                           "capacity": round(capacity, 2) if capacity is not None else None,
                           "over_planned": capacity is not None and planned > max(capacity, 0) + 0.5,
                           "over_required": capacity is not None and required > max(capacity, 0) + 0.5, "funding": []}
    left = max(capacity or 0, 0)
    for g in act:
        want = g["monthly_contribution"]
        got = min(want, left)
        left -= got
        out["funding"].append({"id": g["id"], "name": g["name"], "wants": want, "gets": round(got, 2),
                               "months": ceil(g["remaining"] / got - 1e-9) if got > 0.01 else None,
                               "months_planned": g["projected_months"]})
    return out


def shift(goals: list[dict[str, Any]], capacity: float, extra_monthly: float) -> list[dict[str, Any]]:
    """Effect on each goal of spending extra_monthly more elsewhere. Lowest priority gives way first."""
    before = {f["id"]: f for f in conflicts(goals, capacity)["funding"]}
    after = {f["id"]: f for f in conflicts(goals, capacity - extra_monthly)["funding"]}
    return [{"id": i, "name": b["name"], "before_months": b["months"], "after_months": after[i]["months"],
             "delay_months": (after[i]["months"] - b["months"]) if b["months"] and after[i]["months"] else None,
             "stops": bool(b["months"] and not after[i]["months"])} for i, b in before.items()]
