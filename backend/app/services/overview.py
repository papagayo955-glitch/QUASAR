from datetime import date, timedelta
from typing import Any

from .common import ESTIMATE, RECORDED, fig, period_bounds, period_label, shift_period
from .ledger import Ledger


def overview(ledger: Ledger, recurring: list[dict[str, Any]], gran: str, anchor: date, today: date) -> dict[str, Any]:
    start, end = period_bounds(gran, anchor)
    partial = start <= today < end
    upto = today + timedelta(days=1) if partial else end
    cur = ledger.flows(start, upto)
    pstart = shift_period(gran, start, -1)
    pend = min(pstart + (upto - start), start) if partial else start
    prev = ledger.flows(pstart, pend)
    has_prev = bool(ledger.first and ledger.first <= pstart)
    on = min(today, end - timedelta(days=1))
    bal = ledger.balances(on)
    avg = ledger.averages(today)
    rate = cur["net"] / cur["income"] if cur["income"] > 0 else None
    runway = bal["liquid"] / avg["expense"] if avg["expense"] > 0 else None
    active_out = [r for r in recurring if r["active"] and r["direction"] == "out"]
    cats = ledger.by_category(start, upto)
    pcats = ledger.by_category(pstart, pend) if has_prev else {}
    dist = [{"key": k, "amount": v, "previous": pcats.get(k, 0.0),
             "nature": ledger.cats[k].nature if k in ledger.cats else "variable",
             "essential": ledger.cats[k].essential if k in ledger.cats else False}
            for k, v in sorted(cats.items(), key=lambda x: -x[1]) if v > 0]
    return {
        "granularity": gran, "start": start.isoformat(), "end": end.isoformat(), "label": period_label(gran, start), "partial": partial,
        "days_compared": (upto - start).days, "has_previous": has_prev, "currency": ledger.base,
        "figures": {
            "available": fig(bal["checking"], RECORDED, "opening balances of current accounts + all their transactions"),
            "savings_balance": fig(bal["savings"], RECORDED, "opening balances of savings accounts + all their transactions"),
            "net_position": fig(bal["net"], RECORDED, "current + savings + investments − loans"),
            "liquid": fig(bal["liquid"], RECORDED, "current + savings accounts"),
            "income": fig(cur["income"], RECORDED, "sum of income transactions in the period, transfers excluded"),
            "expense": fig(cur["expense"], RECORDED, "sum of expense transactions in the period, refunds deducted, transfers excluded"),
            "net": fig(cur["net"], RECORDED, "income − expenses"),
            "savings_rate": fig(rate, RECORDED, "(income − expenses) ÷ income", "pct"),
            "fixed": fig(cur["fixed"], RECORDED, "expenses in categories marked fixed"),
            "variable": fig(cur["variable"], RECORDED, "expenses in categories marked variable"),
            "essential": fig(cur["essential"], RECORDED, "expenses in categories marked essential"),
            "discretionary": fig(cur["discretionary"], RECORDED, "all other expenses"),
            "recurring_monthly": fig(sum(r["monthly"] for r in active_out), ESTIMATE, "sum of detected active recurring payments, per month"),
            "runway_months": fig(runway, ESTIMATE, f"liquid balance ÷ average monthly spending over {avg['months']} full months", "months"),
        },
        "previous": prev, "averages": avg, "distribution": dist,
    }


def series(ledger: Ledger, gran: str, anchor: date, n: int, today: date) -> list[dict[str, Any]]:
    start, _ = period_bounds(gran, anchor)
    out = []
    for i in range(n - 1, -1, -1):
        s = shift_period(gran, start, -i)
        e = shift_period(gran, s, 1)
        if ledger.first and e <= ledger.first:
            continue
        if s > today:
            continue
        f = ledger.flows(s, e)
        b = ledger.balances(min(e - timedelta(days=1), today))
        out.append({"start": s.isoformat(), "label": period_label(gran, s), "income": f["income"], "expense": f["expense"],
                    "net": f["net"], "fixed": f["fixed"], "variable": f["variable"],
                    "savings_rate": round(f["net"] / f["income"], 4) if f["income"] > 0 else None,
                    "liquid": round(b["liquid"], 2), "savings_balance": round(b["savings"], 2), "net_position": round(b["net"], 2),
                    "partial": s <= today < e})
    return out
