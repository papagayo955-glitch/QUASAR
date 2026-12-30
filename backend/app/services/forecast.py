"""Month-by-month projection. Deterministic scenarios plus a resampled uncertainty band."""

from datetime import date
from statistics import median
from typing import Any

import numpy as np
from pydantic import BaseModel, Field

from .common import add_months, month_start
from .ledger import Ledger


class Assumptions(BaseModel):
    income_growth: float = Field(0.0, ge=-0.5, le=0.5)  # per year
    expense_growth: float = Field(0.0, ge=-0.5, le=0.5)  # per year
    variable_factor: float = Field(1.0, ge=0, le=3)  # multiplies variable spending
    unexpected_monthly: float = Field(0.0, ge=0, le=100000)
    savings_yield: float = Field(0.0, ge=0, le=0.2)


class Decision(BaseModel):
    label: str = Field(max_length=120)
    month: int = Field(1, ge=1, le=120)  # months from now
    monthly: float = Field(0, ge=-1e6, le=1e6)  # positive improves the balance
    one_off: float = Field(0, ge=-1e7, le=1e7)


def baseline(ledger: Ledger, today: date) -> dict[str, Any]:
    rows = ledger.monthly(today, 12)
    if not rows:
        return {"months": 0, "income": 0.0, "fixed": 0.0, "variable": 0.0, "nets": []}
    # The median resists one-off months; the mean of the last three is not used because it chases noise.
    return {"months": len(rows), "income": round(median(r["income"] for r in rows), 2), "fixed": round(median(r["fixed"] for r in rows), 2),
            "variable": round(median(r["variable"] for r in rows), 2), "nets": [r["net"] for r in rows],
            "from": rows[0]["month"].isoformat(), "to": rows[-1]["month"].isoformat()}


def defaults(base: dict[str, Any], inflation: float) -> dict[str, Assumptions]:
    spend = base["fixed"] + base["variable"]
    return {
        "conservative": Assumptions(income_growth=0.0, expense_growth=round(inflation + 0.015, 4), variable_factor=1.1,
                                    unexpected_monthly=round(spend * 0.04, 2)),
        "realistic": Assumptions(income_growth=round(inflation / 2, 4), expense_growth=round(inflation, 4)),
        "optimistic": Assumptions(income_growth=round(inflation + 0.02, 4), expense_growth=round(max(inflation - 0.005, 0), 4), variable_factor=0.9),
    }


def project(base: dict[str, Any], a: Assumptions, start_balance: float, today: date, months: int,
            decisions: list[Decision]) -> list[dict[str, Any]]:
    bal, out = start_balance, []
    first = month_start(today)
    for i in range(1, months + 1):
        gi, ge = (1 + a.income_growth) ** (i / 12), (1 + a.expense_growth) ** (i / 12)
        inc = base["income"] * gi
        exp = (base["fixed"] + base["variable"] * a.variable_factor) * ge + a.unexpected_monthly
        interest = max(bal, 0) * a.savings_yield / 12
        effect = sum(d.monthly * (i >= d.month) + d.one_off * (i == d.month) for d in decisions)
        bal += inc - exp + interest + effect
        out.append({"month": f"{add_months(first, i):%Y-%m}", "income": round(inc, 2), "expense": round(exp, 2),
                    "decisions": round(effect, 2), "net": round(inc - exp + interest + effect, 2), "balance": round(bal, 2)})
    return out


def band(base: dict[str, Any], path: list[dict[str, Any]], start_balance: float, runs: int = 2000) -> list[dict[str, float]] | None:
    """Resample past monthly surprises (net minus median net). Needs six months; fixed seed so results reproduce."""
    nets = np.array(base["nets"], dtype=float)
    if len(nets) < 6:
        return None
    shocks = nets - np.median(nets)
    rng = np.random.default_rng(20270101)
    draw = rng.choice(shocks, size=(runs, len(path)))
    totals = start_balance + np.cumsum(np.array([p["net"] for p in path]) + draw, axis=1)
    lo, hi = np.percentile(totals, [10, 90], axis=0)
    return [{"low": round(float(a), 2), "high": round(float(b), 2)} for a, b in zip(lo, hi, strict=True)]


def run(ledger: Ledger, today: date, months: int, inflation: float, overrides: dict[str, Assumptions],
        decisions: list[Decision]) -> dict[str, Any]:
    base = baseline(ledger, today)
    bal = ledger.balances(today)["liquid"]
    sets = {**defaults(base, inflation), **overrides}
    out: dict[str, Any] = {"baseline": {k: v for k, v in base.items() if k != "nets"}, "start_balance": round(bal, 2),
                           "inflation": inflation, "scenarios": {}, "enough_history": base["months"] >= 3}
    for name, a in sets.items():
        path = project(base, a, bal, today, months, decisions)
        plain = project(base, a, bal, today, months, []) if decisions else path
        neg = next((p["month"] for p in path if p["balance"] < 0), None)
        yr = path[:12]
        out["scenarios"][name] = {
            "assumptions": a.model_dump(), "path": path, "end_balance": path[-1]["balance"], "goes_negative": neg,
            "year_income": round(sum(p["income"] for p in yr), 2), "year_expense": round(sum(p["expense"] for p in yr), 2),
            "year_net": round(sum(p["net"] for p in yr), 2),
            "decision_effect": round(path[-1]["balance"] - plain[-1]["balance"], 2) if decisions else 0.0,
            "without_decisions": [p["balance"] for p in plain] if decisions else None,
        }
    out["band"] = band(base, out["scenarios"]["realistic"]["path"], bal) if "realistic" in out["scenarios"] else None
    return out


def emergency_fund(ledger: Ledger, today: date, target_months: float) -> dict[str, Any]:
    avg = ledger.averages(today)
    liquid = ledger.balances(today)["liquid"]
    target = avg["essential"] * target_months
    gap = max(target - liquid, 0)
    return {"essential_monthly": avg["essential"], "target_months": target_months, "target": round(target, 2), "liquid": round(liquid, 2),
            "gap": round(gap, 2), "months_covered": round(liquid / avg["essential"], 2) if avg["essential"] > 0 else None,
            "runway_full": round(liquid / avg["expense"], 2) if avg["expense"] > 0 else None,
            "months_to_fill": round(gap / avg["net"], 1) if gap and avg["net"] > 0 else (0 if not gap else None), "basis_months": avg["months"]}
