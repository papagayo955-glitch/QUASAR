"""Purchasing power: sourced prices, inflation erosion and place comparisons. Missing data is reported, never filled in."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Observation, PriceItem
from .common import ESTIMATE, L, load_data

TRANSPORT_PASS = {"Paris": "navigo_month", "Paris suburbs": "navigo_month", "Lyon": "tcl_month"}


def inflation_reference(db: Session) -> dict[str, Any]:
    """Latest stored French inflation, or the dated reference figure shipped with the app."""
    o = db.scalars(select(Observation).where(Observation.indicator_key == "hicp_fr").order_by(Observation.period.desc()).limit(1)).first()
    if o:
        return {"value": round(o.value / 100, 4), "period": f"{o.period:%Y-%m}", "source": "Eurostat, HICP annual rate, France",
                "url": "https://ec.europa.eu/eurostat/databrowser/view/prc_hicp_minr/", "live": True}
    r = load_data("prices.json")["inflation_reference"]
    return {k: r[k] for k in ("value", "period", "source", "url", "status")} | {"live": False}


def price_list(db: Session, user_id: int, lang: str) -> list[dict[str, Any]]:
    d = load_data("prices.json")
    out = [{"key": p["key"], "group": p["group"], "name": p[lang], "price": p["price"], "unit": p[f"unit_{lang}"], "place": p["place"],
            "coverage": p["coverage"], "date": p["date"], "source": p["source"], "url": p["url"], "own": False} for p in d["items"]]
    for p in db.scalars(select(PriceItem).where(PriceItem.user_id == user_id).order_by(PriceItem.observed_on.desc())):
        out.append({"key": f"own_{p.id}", "id": p.id, "group": p.group, "name": p.name, "price": float(p.price), "unit": p.unit, "place": p.place,
                    "coverage": p.place, "date": p.observed_on.isoformat(), "source": L(lang, "Recorded by you", "Saisi par vous"), "url": "", "own": True})
    return out


def what_buys(amount: float, prices: list[dict[str, Any]], place: str) -> list[dict[str, Any]]:
    return [{**p, "quantity": round(amount / p["price"], 1)} for p in prices
            if p["price"] > 0 and (not place or not p["place"] or p["place"].lower() == place.lower())]


def erosion(amount: float, inflation: float, years: int) -> list[dict[str, float]]:
    return [{"year": y, "real_value": round(amount / (1 + inflation) ** y, 2), "needed": round(amount * (1 + inflation) ** y, 2)}
            for y in range(years + 1)]


def cities() -> dict[str, Any]:
    r = load_data("prices.json")["rents"]
    return {"cities": {k: {"rent_m2": v[0], "coverage": v[1]} for k, v in r["cities"].items()},
            "source": r["source"], "url": r["url"], "period": r["period"], "what_en": r["what_en"], "what_fr": r["what_fr"]}


def compare_cities(a: str, b: str, surface: float, other_monthly: float, prices: list[dict[str, Any]]) -> dict[str, Any]:
    """Monthly cost of the same life in two French cities.

    Rent uses observed medians. Everything else uses INSEE's Paris/province gap, which says nothing about
    differences between provincial cities, so those are treated as equal and flagged.
    """
    d = load_data("prices.json")
    rents, gap = d["rents"]["cities"], d["spatial"]["paris_vs_province"]["overall_excluding_rent"]
    by_key = {p["key"]: p for p in prices}

    def is_paris(c: str) -> bool:
        return c.startswith("Paris")

    def cost(c: str) -> dict[str, Any]:
        other = other_monthly * (1 if is_paris(a) == is_paris(c) else ((1 + gap) if is_paris(c) else 1 / (1 + gap)))
        tp = by_key.get(TRANSPORT_PASS.get(c, ""))
        return {"city": c, "rent": round(rents[c][0] * surface, 2), "rent_m2": rents[c][0], "coverage": rents[c][1], "other": round(other, 2),
                "transport_pass": tp["price"] if tp else None, "total": round(rents[c][0] * surface + other, 2)}

    ca, cb = cost(a), cost(b)
    return {"a": ca, "b": cb, "difference": round(cb["total"] - ca["total"], 2), "ratio": round(cb["total"] / ca["total"], 4) if ca["total"] else None,
            "same_zone": is_paris(a) == is_paris(b), "kind": ESTIMATE,
            "sources": [{"what": "rent", **{k: d["rents"][k] for k in ("source", "url", "period")}},
                        {"what": "other", **{k: d["spatial"][k] for k in ("source", "url", "period")}}]}


def compare_countries(db: Session, a: str, b: str, amount: float) -> dict[str, Any]:
    """Needs Eurostat price level indices to have been fetched. Returns available=False otherwise."""
    def pli(c: str) -> Observation | None:
        return db.scalars(select(Observation).where(Observation.indicator_key == f"pli_{c.lower()}").order_by(Observation.period.desc()).limit(1)).first()
    x, y = pli(a), pli(b)
    if not x or not y:
        return {"available": False, "a": a, "b": b}
    return {"available": True, "a": a, "b": b, "pli_a": x.value, "pli_b": y.value, "year": x.period.year, "amount": amount,
            "equivalent": round(amount * y.value / x.value, 2), "kind": ESTIMATE, "source": "Eurostat, prc_ppp_ind_1 (household consumption, EU27=100)",
            "url": "https://ec.europa.eu/eurostat/databrowser/view/prc_ppp_ind_1/"}
