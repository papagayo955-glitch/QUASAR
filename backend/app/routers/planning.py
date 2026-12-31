"""Forecasts, salary, purchasing power, lifestyle simulations."""

from datetime import date
from decimal import Decimal
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select

from ..deps import Ctx
from ..models import PriceItem, Scenario
from ..services import forecast as fc
from ..services import purchasing
from ..services.common import ASSUMPTION, ESTIMATE, fig
from ..services.ledger import Ledger
from ..services.lifestyle import Simulation, simulate
from ..services.salary_fr import SalaryInput, calculate, gross_for_net, params
from .finance import goal_views, own

router = APIRouter(tags=["planning"])


class ForecastIn(BaseModel):
    months: int = Field(24, ge=1, le=120)
    overrides: dict[Literal["conservative", "realistic", "optimistic"], fc.Assumptions] = Field(default_factory=dict)
    decisions: list[fc.Decision] = Field(default_factory=list, max_length=20)
    emergency_months: float = Field(3, ge=0, le=24)


@router.post("/forecast")
def forecast(body: ForecastIn, c: Ctx = Depends()) -> dict[str, Any]:
    led = Ledger(c.db, c.user)
    inf = purchasing.inflation_reference(c.db)
    r = fc.run(led, c.today, body.months, inf["value"], dict(body.overrides), body.decisions)
    return {**r, "inflation_source": inf, "emergency": fc.emergency_fund(led, c.today, body.emergency_months), "today": c.today.isoformat()}


# ---------------------------------------------------------------- salary
@router.get("/salary/parameters")
def salary_parameters(c: Ctx = Depends()) -> dict[str, Any]:
    return params()


class SalaryCalc(SalaryInput):
    other_income_monthly: float = Field(0, ge=0, le=1e6)
    known_net_monthly: float | None = Field(None, ge=0, le=1e6)
    save: bool = False


@router.post("/salary/calculate")
def salary_calculate(body: SalaryCalc, c: Ctx = Depends()) -> dict[str, Any]:
    inp = SalaryInput.model_validate(body.model_dump())
    r = calculate(inp)
    if body.save:
        c.user.profile = {**c.user.profile, "salary": inp.model_dump()}
        c.db.commit()
    led = Ledger(c.db, c.user)
    avg = led.averages(c.today)
    net = body.known_net_monthly if body.known_net_monthly is not None else r["net_after_tax_monthly"]
    income = net + body.other_income_monthly
    has = avg["months"] > 0
    return {**r, "life": {
        "income": fig(income, ASSUMPTION if body.known_net_monthly is not None else ESTIMATE, "net after tax + other income"),
        "disposable": fig(income - avg["fixed"], ESTIMATE, "income − average fixed spending") if has else None,
        "savings_capacity": fig(income - avg["expense"], ESTIMATE, "income − average total spending") if has else None,
        "flexibility": fig((income - avg["essential"]) / income if income else None, ESTIMATE, "(income − average essential spending) ÷ income", "pct") if has else None,
        "housing_max": fig(income / 3, ESTIMATE, "one third of net income, a common rule of French landlords and not a law"),
        "basis_months": avg["months"]}}


class NetTarget(SalaryInput):
    target_net_monthly: float = Field(gt=0, le=1e6)
    after_tax: bool = True


@router.post("/salary/gross-for-net")
def salary_gross(body: NetTarget, c: Ctx = Depends()) -> dict[str, Any]:
    return gross_for_net(body.target_net_monthly, SalaryInput.model_validate(body.model_dump()), body.after_tax)


class TargetLine(BaseModel):
    category: str = Field("other_expense", max_length=60)
    label: str = Field("", max_length=80)
    amount: float = Field(0, ge=0, le=1e6)
    saving: bool = False


class LifeTarget(BaseModel):
    lines: list[TargetLine] = Field(max_length=40)
    buffer_pct: float = Field(0.0, ge=0, le=0.5)
    current_net: float | None = Field(None, ge=0, le=1e6)
    salary: SalaryInput = SalaryInput()


@router.post("/salary/target")
def salary_target(body: LifeTarget, c: Ctx = Depends()) -> dict[str, Any]:
    spend = sum(x.amount for x in body.lines if not x.saving)
    save = sum(x.amount for x in body.lines if x.saving)
    buffer = spend * body.buffer_pct
    net = spend + save + buffer
    avg = Ledger(c.db, c.user).averages(c.today)
    current = body.current_net if body.current_net is not None else (avg["income"] if avg["months"] else None)
    pay = gross_for_net(net, body.salary, True)
    return {"spending": fig(spend, ASSUMPTION, "sum of your spending lines"), "savings": fig(save, ASSUMPTION, "sum of your savings lines"),
            "buffer": fig(buffer, ESTIMATE, f"{body.buffer_pct:.0%} of spending"), "net_monthly": fig(net, ESTIMATE, "spending + savings + buffer"),
            "gross_monthly": fig(pay["gross_monthly"], ESTIMATE, "smallest French gross that yields this net after withholding"),
            "gross_annual": fig(pay["gross_annual"], ESTIMATE, "12 × gross per month"), "net_annual": fig(net * 12, ESTIMATE, "12 × net per month"),
            "current_net": fig(current, ASSUMPTION if body.current_net is not None else "recorded", "entered by you" if body.current_net is not None else f"average income over {avg['months']} full months"),
            "gap": fig(net - current if current is not None else None, ESTIMATE, "required net − current net"), "pay": pay}


class CompareIn(BaseModel):
    a: float = Field(gt=0, le=1e6)
    b: float = Field(gt=0, le=1e6)
    goal_amount: float = Field(0, ge=0, le=1e8)
    spend_share: float = Field(0.0, ge=0, le=1)  # part of the difference that goes to a better daily life
    expenses: float | None = Field(None, ge=0, le=1e6)
    salary: SalaryInput = SalaryInput()


@router.post("/salary/compare")
def salary_compare(body: CompareIn, c: Ctx = Depends()) -> dict[str, Any]:
    avg = Ledger(c.db, c.user).averages(c.today)
    exp = body.expenses if body.expenses is not None else (avg["expense"] if avg["months"] else None)
    low = min(body.a, body.b)

    def side(net: float) -> dict[str, Any]:
        g = gross_for_net(net, body.salary, True)
        spend = exp + (net - low) * body.spend_share if exp is not None else None
        kept = net - spend if spend is not None else None
        return {"net": net, "annual_net": round(net * 12, 2), "gross_monthly": g["gross_monthly"], "gross_annual": g["gross_annual"], "withholding_rate": g["withholding_rate"],
                "spending": spend, "saved_monthly": round(kept, 2) if kept is not None else None, "saved_annual": round(kept * 12, 2) if kept is not None else None,
                "savings_rate": round(kept / net, 4) if kept is not None else None, "housing_max": round(net / 3, 2),
                "goal_months": None if not body.goal_amount or not kept or kept <= 0 else -(-body.goal_amount // kept)}
    a, b = side(body.a), side(body.b)
    return {"a": a, "b": b, "difference_net": round(body.b - body.a, 2), "difference_gross": round(b["gross_monthly"] - a["gross_monthly"], 2),
            "expenses_basis": "entered" if body.expenses is not None else ("recorded" if avg["months"] else None), "months": avg["months"]}


# ---------------------------------------------------------------- purchasing power
@router.get("/prices")
def prices(c: Ctx = Depends()) -> dict[str, Any]:
    return {"items": purchasing.price_list(c.db, c.user.id, c.lang), "rents": purchasing.cities(), "inflation": purchasing.inflation_reference(c.db)}


class PriceIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    group: Literal["housing", "groceries", "transport", "entertainment", "travel", "consumer"] = "consumer"
    price: Decimal = Field(gt=0, le=1e8, decimal_places=2)
    unit: str = Field("unit", max_length=40)
    place: str = Field("", max_length=80)
    observed_on: date


@router.post("/prices", status_code=201)
def add_price(body: PriceIn, c: Ctx = Depends()) -> dict[str, int]:
    p = PriceItem(user_id=c.user.id, **body.model_dump())
    c.db.add(p)
    c.db.commit()
    return {"id": p.id}


@router.delete("/prices/{id_}", status_code=204)
def delete_price(id_: int, c: Ctx = Depends()) -> None:
    c.db.delete(own(c.db, PriceItem, id_, c.user.id))
    c.db.commit()


class PowerIn(BaseModel):
    amount: float = Field(gt=0, le=1e7)
    place: str = Field("", max_length=80)
    inflation: float | None = Field(None, ge=-0.1, le=1)
    years: int = Field(5, ge=1, le=40)
    surface: float = Field(35, ge=9, le=300)


@router.post("/purchasing-power")
def purchasing_power(body: PowerIn, c: Ctx = Depends()) -> dict[str, Any]:
    ref = purchasing.inflation_reference(c.db)
    inf = body.inflation if body.inflation is not None else ref["value"]
    items = purchasing.price_list(c.db, c.user.id, c.lang)
    rents = purchasing.cities()
    city = rents["cities"].get(body.place)
    avg = Ledger(c.db, c.user).averages(c.today)
    months_essential = body.amount / avg["essential"] if avg["months"] and avg["essential"] else None
    return {"buys": purchasing.what_buys(body.amount, items, body.place), "erosion": purchasing.erosion(body.amount, inf, body.years), "inflation": inf, "inflation_reference": ref,
            "rent": {"city": body.place, "surface": body.surface, "monthly": round(city["rent_m2"] * body.surface, 2), "m2_for_amount": round(body.amount / city["rent_m2"], 1), **city,
                     "source": rents["source"], "url": rents["url"], "period": rents["period"]} if city else None,
            "essential_months": round(months_essential, 2) if months_essential else None, "annual": round(body.amount * 12, 2)}


class CitiesIn(BaseModel):
    a: str = Field(max_length=40)
    b: str = Field(max_length=40)
    surface: float = Field(35, ge=9, le=300)
    other_monthly: float | None = Field(None, ge=0, le=1e6)
    net_salary: float | None = Field(None, ge=0, le=1e6)


@router.post("/compare/cities")
def compare_cities(body: CitiesIn, c: Ctx = Depends()) -> dict[str, Any]:
    known = purchasing.cities()["cities"]
    if body.a not in known or body.b not in known:
        raise HTTPException(422, "There is no sourced rent figure for this city.")
    other, basis = body.other_monthly, "entered"
    if other is None:
        led = Ledger(c.db, c.user)
        avg = led.averages(c.today)
        rent = led.category_averages(c.today).get("rent", 0)
        other, basis = max(avg["expense"] - rent, 0), "recorded"
    r = purchasing.compare_cities(body.a, body.b, body.surface, other, purchasing.price_list(c.db, c.user.id, c.lang))
    if body.net_salary:
        need = body.net_salary + r["difference"]
        inp = SalaryInput.model_validate(c.user.profile.get("salary") or {})
        r["salary"] = {"net_a": body.net_salary, "net_b": round(need, 2), "gross_b": gross_for_net(need, inp, True)["gross_monthly"] if need > 0 else 0}
    return {**r, "other_basis": basis, "other_input": round(other, 2)}


class CountriesIn(BaseModel):
    a: str = Field(pattern="^[A-Z]{2}$")
    b: str = Field(pattern="^[A-Z]{2}$")
    amount: float = Field(gt=0, le=1e7)


@router.post("/compare/countries")
def compare_countries(body: CountriesIn, c: Ctx = Depends()) -> dict[str, Any]:
    return purchasing.compare_countries(c.db, body.a, body.b, body.amount)


# ---------------------------------------------------------------- lifestyle and saved scenarios
@router.post("/simulate")
def run_simulation(body: Simulation, c: Ctx = Depends()) -> dict[str, Any]:
    return simulate(Ledger(c.db, c.user), body, goal_views(c), c.today, c.lang)


class ScenarioIn(BaseModel):
    kind: Literal["lifestyle", "forecast", "salary_target"]
    name: str = Field(min_length=1, max_length=120)
    data: dict[str, Any]


MODELS: dict[str, type[BaseModel]] = {"lifestyle": Simulation, "forecast": ForecastIn, "salary_target": LifeTarget}


@router.get("/scenarios")
def scenarios(kind: Literal["lifestyle", "forecast", "salary_target"], c: Ctx = Depends()) -> list[dict[str, Any]]:
    rows = list(c.db.scalars(select(Scenario).where(Scenario.user_id == c.user.id, Scenario.kind == kind).order_by(Scenario.id)))
    out = [{"id": s.id, "name": s.name, "data": s.data} for s in rows]
    if kind == "lifestyle" and rows:
        led, gs = Ledger(c.db, c.user), goal_views(c)
        for s in out:
            s["result"] = simulate(led, Simulation.model_validate(s["data"]), gs, c.today, c.lang)
    return out


@router.post("/scenarios", status_code=201)
def save_scenario(body: ScenarioIn, c: Ctx = Depends()) -> dict[str, int]:
    try:
        data = MODELS[body.kind].model_validate(body.data).model_dump(mode="json")
    except ValidationError as e:
        raise HTTPException(422, "This scenario is not valid.") from e
    s = Scenario(user_id=c.user.id, kind=body.kind, name=body.name, data=data)
    c.db.add(s)
    c.db.commit()
    return {"id": s.id}


@router.delete("/scenarios/{id_}", status_code=204)
def delete_scenario(id_: int, c: Ctx = Depends()) -> None:
    c.db.delete(own(c.db, Scenario, id_, c.user.id))
    c.db.commit()
