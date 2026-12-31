"""Affordability simulation: what a decision does to the month, the buffer and the goals."""

from datetime import date
from statistics import median
from typing import Any

from pydantic import BaseModel, Field

from .common import ASSUMPTION, ESTIMATE, PROJECTION, L, eur, fig, pct
from .goals import shift
from .ledger import Ledger


class Change(BaseModel):
    category: str = Field("other_expense", max_length=60)
    label: str = Field("", max_length=120)
    monthly: float = Field(0, ge=0, le=1e6)
    replaces: bool = False  # new cost replaces current spending in this category


class Simulation(BaseModel):
    name: str = Field("Scenario", max_length=120)
    upfront: float = Field(0, ge=0, le=1e8)
    changes: list[Change] = Field(default_factory=list, max_length=30)
    income_change: float = Field(0, ge=-1e6, le=1e6)
    loan_amount: float = Field(0, ge=0, le=1e8)
    loan_rate: float = Field(0, ge=0, le=0.3)
    loan_months: int = Field(0, ge=0, le=420)
    save_amount: float = Field(0, ge=0, le=1e8)
    save_months: int = Field(0, ge=0, le=600)
    buffer_months: float = Field(3, ge=0, le=24)
    opportunity_yield: float = Field(0.02, ge=0, le=0.2)
    horizon_years: int = Field(5, ge=1, le=30)
    # Used only when there is no transaction history
    manual_income: float | None = Field(None, ge=0, le=1e6)
    manual_expense: float | None = Field(None, ge=0, le=1e6)


def loan_payment(amount: float, rate: float, months: int) -> float:
    if not amount or not months:
        return 0.0
    r = rate / 12
    return amount / months if r == 0 else amount * r / (1 - (1 + r) ** -months)


def simulate(ledger: Ledger, sim: Simulation, goals: list[dict[str, Any]], today: date, lang: str) -> dict[str, Any]:
    avg = ledger.averages(today)
    rows = ledger.monthly(today, 12)
    recorded = avg["months"] > 0
    income = avg["income"] if recorded else (sim.manual_income or 0)
    expense = avg["expense"] if recorded else (sim.manual_expense or 0)
    essential = avg["essential"] if recorded else expense * 0.7
    liquid = ledger.balances(today)["liquid"]
    cats = ledger.category_averages(today)
    current_by = {c: round(cats.get(c, 0), 2) for c in {x.category for x in sim.changes}}

    delta = 0.0
    ess_delta = 0.0
    housing = cats.get("rent", 0.0)
    lines = []
    done: set[str] = set()
    for c in sim.changes:
        old = current_by.get(c.category, 0) if c.replaces and c.category not in done else 0
        done.add(c.category) if c.replaces else None
        d = c.monthly - old
        delta += d
        cat = ledger.cats.get(c.category)
        if cat and cat.essential:
            ess_delta += d
        if c.category == "rent":
            housing = c.monthly + (0 if c.replaces else housing)
        lines.append({"category": c.category, "label": c.label, "new": c.monthly, "replaced": round(old, 2), "delta": round(d, 2)})
    loan = loan_payment(sim.loan_amount, sim.loan_rate, sim.loan_months)
    save = sim.save_amount / sim.save_months if sim.save_amount and sim.save_months else 0.0
    loans_now = cats.get("loan", 0.0)
    new_income = income + sim.income_change
    new_expense = expense + delta + loan
    margin_before, margin_after = income - expense, new_income - new_expense
    cash_needed = max(sim.upfront - sim.loan_amount, 0)
    liquid_after = liquid - cash_needed
    new_ess = max(essential + ess_delta + loan, 0)
    cover_before = liquid / essential if essential > 0 else None
    cover_after = liquid_after / new_ess if new_ess > 0 else None
    monthly_cost = new_expense - expense - sim.income_change
    y = sim.opportunity_yield
    n = sim.horizon_years * 12
    m = y / 12
    fv_month = (((1 + m) ** n - 1) / m if m else n) * max(monthly_cost, 0)
    opportunity = cash_needed * (1 + y) ** sim.horizon_years + fv_month
    bad = sum(1 for r in rows if r["net"] - monthly_cost - save < 0)
    share_bad = bad / len(rows) if rows else None

    checks = []

    def check(key: str, ok: bool | None, warn: bool, text: str, weight: int) -> None:
        checks.append({"key": key, "state": "unknown" if ok is None else ("ok" if ok else ("warn" if warn else "fail")), "text": text, "weight": weight})

    after_save = margin_after - save
    check("margin", after_save >= 0.05 * max(new_income, 1), after_save >= 0,
          L(lang, f"{eur(after_save, lang)} left each month after everything{' and the planned saving' if save else ''}.",
            f"Il reste {eur(after_save, lang)} par mois une fois tout payé{' et épargne prévue comprise' if save else ''}."), 3)
    check("buffer", None if cover_after is None else cover_after >= sim.buffer_months, (cover_after or 0) >= sim.buffer_months / 2 and liquid_after >= 0,
          L(lang, f"Your buffer would cover {max(cover_after or 0, 0):.1f} months of essentials; you asked for {sim.buffer_months:g}.",
            f"Votre réserve couvrirait {max(cover_after or 0, 0):.1f} mois de dépenses essentielles ; vous en visez {sim.buffer_months:g}.").replace(".", ",", 1), 3)
    if cash_needed:
        check("cash", liquid_after >= 0, False, L(lang, f"{eur(cash_needed, lang)} needed up front, {eur(liquid, lang)} available.",
                                                  f"{eur(cash_needed, lang)} à débourser au départ, {eur(liquid, lang)} disponibles."), 4)
    if housing and new_income:
        h = housing / new_income
        check("housing", h <= 0.33, h <= 0.40, L(lang, f"Housing would take {pct(h)} of net income. Many French landlords look for about a third or less.",
                                                 f"Le logement absorberait {pct(h)} du revenu net. Beaucoup de bailleurs demandent environ un tiers au plus."), 2)
    if (loan or loans_now) and new_income:
        d = (loan + loans_now + (housing if sim.loan_amount and any(c.category == "rent" for c in sim.changes) else 0)) / new_income
        check("debt", d <= 0.30, d <= 0.35, L(lang, f"Loan repayments would take {pct(d)} of net income. French banks generally stop at 35%.",
                                              f"Les crédits absorberaient {pct(d)} du revenu net. Les banques françaises s'arrêtent en général à 35 %."), 2)
    if share_bad is not None and len(rows) >= 3:
        check("history", share_bad <= 0.2, share_bad <= 0.5,
              L(lang, f"With this change, {bad} of your last {len(rows)} months would have ended in deficit.",
                f"Avec ce changement, {bad} de vos {len(rows)} derniers mois auraient été déficitaires."), 2)
    fails = sum(c["weight"] for c in checks if c["state"] == "fail")
    warns = sum(c["weight"] for c in checks if c["state"] == "warn")
    if not income:
        verdict = "unknown"
    elif any(c["key"] in ("margin", "cash") and c["state"] == "fail" for c in checks) or fails >= 5:
        verdict = "unsustainable"
    elif fails:
        verdict = "strained"
    elif warns:
        verdict = "tight"
    else:
        verdict = "comfortable"
    required = new_expense + save + 0.05 * new_income
    path, bal = [], liquid_after
    base_bal = liquid
    for i in range(min(n, 60) + 1):
        path.append({"month": i, "with": round(bal, 2), "without": round(base_bal, 2)})
        bal += (margin_after if not sim.loan_months or i < sim.loan_months else margin_after + loan)
        base_bal += margin_before
    base_kind = "recorded" if recorded else ASSUMPTION
    return {
        "name": sim.name, "verdict": verdict, "checks": checks, "lines": lines, "current_by_category": current_by,
        "basis": {"recorded": recorded, "months": avg["months"]},
        "figures": {
            "income": fig(new_income, ESTIMATE if sim.income_change else base_kind, "average income + income change"),
            "expense": fig(new_expense, ESTIMATE, "average spending + changes + loan repayment"),
            "upfront": fig(sim.upfront, ASSUMPTION), "cash_needed": fig(cash_needed, ESTIMATE, "up-front cost − loan"),
            "monthly_impact": fig(-monthly_cost, ESTIMATE, "change in what is left each month"),
            "annual_impact": fig(-monthly_cost * 12 - cash_needed, PROJECTION, "12 × monthly impact − cash needed (first year)"),
            "margin_before": fig(margin_before, base_kind, "average income − average spending"),
            "margin_after": fig(margin_after, ESTIMATE, "new income − new spending"),
            "saving_plan": fig(save, ASSUMPTION, "savings target ÷ months"),
            "loan_payment": fig(loan, ESTIMATE, "standard annuity formula"),
            "loan_cost": fig(loan * sim.loan_months - sim.loan_amount if loan else 0, ESTIMATE, "total repayments − amount borrowed"),
            "required_income": fig(required, ESTIMATE, "new spending + savings plan + 5% margin"),
            "buffer_before": fig(cover_before, ESTIMATE, "liquid savings ÷ essential spending", "months"),
            "buffer_after": fig(cover_after, ESTIMATE, "liquid savings after purchase ÷ new essential spending", "months"),
            "opportunity": fig(opportunity, PROJECTION, f"same money kept and growing at {y:.1%} for {sim.horizon_years} years"),
            "savings_rate_before": fig(margin_before / income if income else None, base_kind, "", "pct"),
            "savings_rate_after": fig(margin_after / new_income if new_income else None, ESTIMATE, "", "pct"),
        },
        "goal_effects": shift(goals, margin_before, monthly_cost) if goals and margin_before > 0 else [], "path": path,
        "median_net": round(median(r["net"] for r in rows), 2) if rows else None,
    }
