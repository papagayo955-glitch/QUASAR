"""French gross-to-net and income tax. Parameters live in app/data/fr_payroll.json with their sources.

Calculated on annual amounts, because the social security ceiling is regularised over the year.
"""

from typing import Any, Literal

from pydantic import BaseModel, Field

from .common import load_data

Status = Literal["private", "executive", "civil_servant", "micro_sales", "micro_services_bic", "micro_services_bnc", "micro_cipav"]


class SalaryInput(BaseModel):
    status: Status = "private"
    gross_monthly: float = Field(0, ge=0, le=1_000_000)
    months: float = Field(12, ge=1, le=16)  # 13 for a thirteenth month
    bonus_annual: float = Field(0, ge=0, le=10_000_000)
    monthly_hours: float = Field(151.67, gt=0, le=400)
    health_plan_monthly: float = Field(0, ge=0, le=5000)  # employee share of the company health plan
    civil_bonus_share: float = Field(0.2, ge=0, le=0.9)  # part of civil servant pay that is bonuses
    withholding_rate: float | None = Field(None, ge=0, le=0.6)  # personal rate; None uses the default grid
    parts: float = Field(1, ge=1, le=10)
    couple: bool = False
    other_taxable_annual: float = Field(0, ge=0, le=10_000_000)


def params() -> dict[str, Any]:
    return load_data("fr_payroll.json")


def contributions(gross: float, inp: SalaryInput, p: dict[str, Any]) -> list[dict[str, Any]]:
    """Annual employee contributions, one line per item."""
    out: list[dict[str, Any]] = []

    def add(key: str, base: float, rate: float, deductible: bool = True) -> None:
        if base > 0 and rate:
            out.append({"key": key, "base": round(base, 2), "rate": rate, "amount": round(base * rate, 2), "deductible": deductible})

    if inp.status.startswith("micro_"):
        add("micro", gross, p["micro"][inp.status[6:]])
        return out
    pass_ = p["pass_annual"]
    cap = p["csg_base_ceiling_pass"] * pass_
    csg = min(gross, cap) * p["csg_base"] + max(gross - cap, 0)
    if inp.status == "civil_servant":
        bonus = gross * inp.civil_bonus_share
        index = gross - bonus
        add("civil_pension", index, p["civil_pension"])
        add("civil_rafp", min(bonus, index * p["civil_rafp_cap"]), p["civil_rafp"])
    else:
        t1, t2 = min(gross, pass_), max(min(gross, 8 * pass_) - pass_, 0)
        add("old_age_capped", t1, p["old_age_capped"])
        add("old_age_uncapped", gross, p["old_age_uncapped"])
        add("agirc_t1", t1, p["agirc_t1"])
        add("agirc_t2", t2, p["agirc_t2"])
        add("ceg_t1", t1, p["ceg_t1"])
        add("ceg_t2", t2, p["ceg_t2"])
        if gross > pass_:
            add("cet", t1 + t2, p["cet"])
        if inp.status == "executive":
            add("apec", min(gross, 4 * pass_), p["apec"])
    add("csg_deductible", csg, p["csg_deductible"])
    add("csg_non_deductible", csg, p["csg_non_deductible"], False)
    add("crds", csg, p["crds"], False)
    return out


def income_tax(taxable: float, parts: float, couple: bool, p: dict[str, Any]) -> dict[str, float]:
    """Tax on net taxable household income after allowances, with family-share cap and low-tax reduction."""
    t = p["tax"]

    def scale(per_part: float) -> float:
        tax, low = 0.0, 0.0
        for top, rate in t["brackets"]:
            hi = per_part if top is None else min(per_part, top)
            if hi > low:
                tax += (hi - low) * rate
            if top is None or per_part <= top:
                break
            low = top
        return tax

    base_parts = 2 if couple else 1
    parts = max(parts, base_parts)
    full = scale(taxable / parts) * parts
    plain = scale(taxable / base_parts) * base_parts
    raw = max(full, plain - (parts - base_parts) * 2 * t["half_share_cap"])
    d = t["decote_couple" if couple else "decote_single"]
    relief = max(d["base"] - t["decote_rate"] * raw, 0) if raw <= d["max_tax"] else 0
    tax = max(raw - relief, 0)
    per_part = taxable / parts
    marginal = next(r for top, r in t["brackets"] if top is None or per_part <= top)
    return {"gross_tax": round(raw, 2), "relief": round(min(relief, raw), 2), "tax": round(tax, 2), "marginal_rate": marginal}


def neutral_rate(monthly_taxable: float, p: dict[str, Any]) -> float:
    return next(r for top, r in p["neutral_grid"]["rows"] if top is None or monthly_taxable < top)


def calculate(inp: SalaryInput) -> dict[str, Any]:
    p = params()
    gross = inp.gross_monthly * inp.months + inp.bonus_annual
    lines = contributions(gross, inp, p)
    social = sum(x["amount"] for x in lines)
    health = inp.health_plan_monthly * 12
    net_before = gross - social - health
    micro = inp.status.startswith("micro_")
    if micro:
        taxable_pay = gross * (1 - p["micro_allowance"][inp.status[6:]])
        allowance = 0.0
    else:
        taxable_pay = gross - sum(x["amount"] for x in lines if x["deductible"]) - health
        t = p["tax"]
        allowance = min(max(taxable_pay * t["allowance_rate"], min(t["allowance_min"], taxable_pay)), t["allowance_max"])
    tax = income_tax(max(taxable_pay - allowance + inp.other_taxable_annual, 0), inp.parts, inp.couple, p)
    monthly_taxable = taxable_pay / 12
    if inp.withholding_rate is not None:
        rate, rate_source = inp.withholding_rate, "personal"
    elif micro:
        rate, rate_source = (tax["tax"] / gross if gross else 0), "estimated"
    else:
        rate, rate_source = neutral_rate(monthly_taxable, p), "neutral"
    withheld = (gross if micro and rate_source == "estimated" else taxable_pay) * rate
    net_after = net_before - withheld
    full_time = p["full_time_monthly_hours"]
    hourly = inp.gross_monthly / inp.monthly_hours
    warnings = []
    if not micro and inp.gross_monthly and hourly < p["smic_hourly_gross"] - 0.005:
        warnings.append("below_minimum_wage")
    if inp.monthly_hours < full_time * 0.98 and gross > p["pass_annual"] * 0.8:
        warnings.append("part_time_ceiling")
    if rate_source == "neutral":
        warnings.append("neutral_rate")
    return {
        "gross_annual": round(gross, 2), "gross_monthly": round(gross / 12, 2), "hourly_gross": round(hourly, 2),
        "contributions": lines, "contributions_annual": round(social, 2), "health_plan_annual": round(health, 2),
        "contribution_rate": round(social / gross, 4) if gross else 0,
        "net_before_tax_annual": round(net_before, 2), "net_before_tax_monthly": round(net_before / 12, 2),
        "taxable_annual": round(taxable_pay, 2), "taxable_monthly": round(monthly_taxable, 2), "allowance": round(allowance, 2),
        "withholding_rate": round(rate, 4), "withholding_source": rate_source,
        "withheld_annual": round(withheld, 2), "net_after_tax_annual": round(net_after, 2), "net_after_tax_monthly": round(net_after / 12, 2),
        "income_tax": tax, "tax_settlement": round(tax["tax"] - withheld, 2), "net_to_gross": round(net_before / gross, 4) if gross else 0,
        "warnings": warnings, "parameters": {"id": p["id"], "label": p["label"], "checked_on": p["checked_on"]},
    }


def gross_for_net(target_monthly: float, inp: SalaryInput, after_tax: bool) -> dict[str, Any]:
    """Smallest gross that reaches the target net. Net after tax can dip at grid steps, so scan then bisect."""
    key = "net_after_tax_monthly" if after_tax else "net_before_tax_monthly"

    def net(g: float) -> float:
        return calculate(inp.model_copy(update={"gross_monthly": g, "bonus_annual": 0, "months": 12}))[key]

    if target_monthly <= 0:
        return calculate(inp.model_copy(update={"gross_monthly": 0, "bonus_annual": 0, "months": 12}))
    lo, hi = 0.0, target_monthly
    step = max(target_monthly * 0.01, 10)
    while net(hi) < target_monthly:
        lo, hi = hi, hi + step
        if hi > target_monthly * 6 + 5000:
            break
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if net(mid) >= target_monthly else (mid, hi)
    return calculate(inp.model_copy(update={"gross_monthly": round(hi + 0.004, 2), "bonus_annual": 0, "months": 12}))
