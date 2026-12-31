"""Official statistics. Each provider has a fetcher that returns {period: value}; failures are stored, never papered over."""

import csv
import io
import json
from datetime import date, timedelta
from typing import Any
from urllib.parse import urlencode

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..models import Indicator, Observation, now
from .common import load_data
from .http import FetchError, get, many

ECB = "https://data-api.ecb.europa.eu/service/data/"
EUROSTAT = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
WB = "https://api.worldbank.org/v2/country/"
OECD = "https://sdmx.oecd.org/public/rest/data/"
IMF = "https://www.imf.org/external/datamapper/api/v1/"
NAMES = {"oecd": "OECD", "imf": "IMF, World Economic Outlook", "eurostat": "Eurostat", "ecb": "European Central Bank", "worldbank": "World Bank"}


def spec(key: str) -> dict[str, Any] | None:
    return next((i for i in load_data("indicators.json")["indicators"] if i["key"] == key), None)


def parse_period(p: str) -> date:
    if "Q" in p:
        y, q = p.replace("-", "").split("Q")
        return date(int(y), int(q) * 3 - 2, 1)
    if "S" in p:
        y, s = p.replace("-", "").split("S")
        return date(int(y), 1 if s == "1" else 7, 1)
    parts = [int(x) for x in p.split("-")]
    return date(parts[0], parts[1] if len(parts) > 1 else 1, parts[2] if len(parts) > 2 else 1)


def parse_ecb(body: bytes) -> dict[date, float]:
    return {parse_period(r["TIME_PERIOD"]): float(r["OBS_VALUE"])
            for r in csv.DictReader(io.StringIO(body.decode())) if r.get("OBS_VALUE") not in (None, "", "NaN")}


def parse_eurostat(body: bytes, split: str | None = None) -> dict[Any, float]:
    """JSON-stat. With split, keys are (category of that dimension, period)."""
    d = json.loads(body)
    if "value" not in d:
        raise FetchError("Unexpected Eurostat response.")
    ids, sizes = d["id"], d["size"]
    cats = [{v: k for k, v in d["dimension"][i]["category"]["index"].items()} for i in ids]
    for i, s in zip(ids, sizes, strict=True):
        if s > 1 and i not in ("time", split):
            raise FetchError(f"Ambiguous series: several values for {i}.")
    out = {}
    for flat, v in d["value"].items():
        n, pos = int(flat), []
        for s in reversed(sizes):
            pos.append(n % s)
            n //= s
        pos.reverse()
        t = parse_period(cats[ids.index("time")][pos[ids.index("time")]])
        out[(cats[ids.index(split)][pos[ids.index(split)]], t) if split else t] = float(v)
    return out


def parse_worldbank(body: bytes) -> dict[date, float]:
    d = json.loads(body)
    if len(d) < 2 or not d[1]:
        raise FetchError("No data from the World Bank.")
    return {date(int(r["date"]), 1, 1): float(r["value"]) for r in d[1] if r["value"] is not None}


def parse_oecd(body: bytes) -> dict[date, float]:
    rows = [r for r in csv.DictReader(io.StringIO(body.decode("utf-8-sig"))) if r.get("OBS_VALUE") not in (None, "", "NaN")]
    out = {parse_period(r["TIME_PERIOD"]): float(r["OBS_VALUE"]) for r in rows}
    if len(out) != len(rows):
        raise FetchError("Ambiguous series: several values for one period.")
    return out


def parse_imf(body: bytes, indicator: str, area: str) -> dict[date, float]:
    """The IMF ignores an unknown area and sends every country, so the area is always checked."""
    v = json.loads(body).get("values", {}).get(indicator, {}).get(area)
    if not v:
        raise FetchError("No data from the IMF for this country.")
    return {date(int(y), 1, 1): float(x) for y, x in v.items() if x is not None}


def fetch(s: dict[str, Any]) -> dict[date, float]:
    start = date.today().replace(day=1) - timedelta(days=365 * 6)
    if s["provider"] == "ecb":
        data = parse_ecb(get(f"{ECB}{s['series']}?format=csvdata&detail=dataonly&startPeriod={start.isoformat()}"))
        if s["frequency"] == "event":  # keep only the days on which the rate changed, plus the latest day
            keep, prev = {}, None
            for d in sorted(data):
                if data[d] != prev:
                    keep[d] = prev = data[d]
            if data:
                keep[max(data)] = data[max(data)]
            return keep
        return data
    if s["provider"] == "eurostat":
        return parse_eurostat(get(f"{EUROSTAT}{s['dataset']}?{urlencode(s['params'])}&sinceTimePeriod={start.year}"))
    if s["provider"] == "worldbank":
        c, i = s["series"].split("/")
        return parse_worldbank(get(f"{WB}{c}/indicator/{i}?format=json&per_page=30"))
    if s["provider"] == "oecd":
        return parse_oecd(get(f"{OECD}{s['series']}?startPeriod={start.year}-01&format=csvfile", 60))
    if s["provider"] == "imf":
        i, area = s["series"].split("/")
        data = parse_imf(get(f"{IMF}{i}/{area}"), i, area)
        return {d: v for d, v in data.items() if date.today().year - 10 <= d.year <= date.today().year + 2}
    raise FetchError("Unknown provider.")


def source_url(s: dict[str, Any]) -> str:
    if s["provider"] == "ecb":
        flow, key = s["series"].split("/")
        return f"https://data.ecb.europa.eu/data/datasets/{flow}/{flow}.{key}"
    if s["provider"] == "eurostat":
        return f"https://ec.europa.eu/eurostat/databrowser/view/{s['dataset']}/default/table"
    if s["provider"] == "oecd":
        return "https://data-explorer.oecd.org/vis?df[ds]=dsDisseminateFinalDMZ&df[id]=DSD_STES%40DF_CLI&df[ag]=OECD.SDD.STES"
    if s["provider"] == "imf":
        return f"https://www.imf.org/external/datamapper/{s['series'].split('/')[0]}@WEO"
    return f"https://data.worldbank.org/indicator/{s['series'].split('/')[1]}"


def store(db: Session, key: str, data: dict[date, float]) -> None:
    if not data:
        raise FetchError("The provider returned no data.")
    db.execute(delete(Observation).where(Observation.indicator_key == key))
    db.execute(insert(Observation), [{"indicator_key": key, "period": p, "value": v} for p, v in data.items()])


def _row(db: Session, key: str) -> Indicator:
    row = db.get(Indicator, key)
    if not row:
        row = Indicator(key=key)
        db.add(row)
        db.flush()
    row.last_attempt = now()
    return row


def refresh(db: Session, keys: list[str] | None = None) -> dict[str, str]:
    """Old values stay in place when a fetch fails; the status shows the failure and the date of the last good fetch."""
    result: dict[str, str] = {}
    specs = [s for s in load_data("indicators.json")["indicators"] if not keys or s["key"] in keys]
    for s, data in many(specs, fetch):
        row = _row(db, s["key"])
        if isinstance(data, Exception):
            row.status, row.error = "error", str(data)[:400] or type(data).__name__
        else:
            store(db, s["key"], data)
            row.status, row.error, row.last_success = "ok", "", now()
        result[s["key"]] = row.status
        db.commit()
    if not keys:
        codes = load_data("indicators.json")["price_levels"]
        q = "&".join(f"geo={c}" for c in codes)
        url = f"{EUROSTAT}prc_ppp_ind_1?{q}&indic_ppp=PLI_EU27_2020&ppp_cat18=A01&lastTimePeriod=5"
        try:
            data, err = parse_eurostat(get(url), "geo"), ""
        except (FetchError, ValueError, KeyError) as e:
            data, err = {}, str(e)[:400]
        for c in codes:
            row = _row(db, f"pli_{c.lower()}")
            mine = {t: v for (g, t), v in data.items() if g == c}
            if mine:
                store(db, row.key, mine)
                row.status, row.error, row.last_success = "ok", "", now()
            else:
                row.status, row.error = "error", err or "No data for this country."
        result["price_levels"] = "ok" if data else "error"
        db.commit()
    return result


def dashboard(db: Session, lang: str) -> list[dict[str, Any]]:
    rows = {r.key: r for r in db.scalars(select(Indicator))}
    obs: dict[str, list[Observation]] = {}
    for o in db.scalars(select(Observation).order_by(Observation.period)):
        obs.setdefault(o.indicator_key, []).append(o)
    out = []
    for s in load_data("indicators.json")["indicators"]:
        r, pts = rows.get(s["key"]), obs.get(s["key"], [])
        # IMF figures from the current year on are projections. The headline stops at this year and says so.
        known = [p for p in pts if p.period.year <= now().year] if s["provider"] == "imf" else pts
        last = known[-1] if known else None
        prev = known[-2] if len(known) > 1 else None
        if s["frequency"] == "event" and last:  # compare with the previous rate, not the previous day
            prev = next((p for p in reversed(pts) if p.value != last.value), None)
        elif s["frequency"] == "daily" and last:
            prev = next((p for p in reversed(pts) if (last.period - p.period).days >= 30), None)
        out.append({"key": s["key"], "group": s["group"], "name": s[lang], "unit": s["unit"], "frequency": s["frequency"], "projected_from": now().year if s["provider"] == "imf" else None,
                    "source": NAMES[s["provider"]], "url": source_url(s), "status": r.status if r else "never", "error": r.error if r else "",
                    "last_success": r.last_success.isoformat() if r and r.last_success else None,
                    "last_attempt": r.last_attempt.isoformat() if r and r.last_attempt else None,
                    "latest": {"period": last.period.isoformat(), "value": last.value, "projection": s["provider"] == "imf" and last.period.year >= now().year} if last else None,
                    "previous": {"period": prev.period.isoformat(), "value": prev.value} if prev else None,
                    "points": [[p.period.isoformat(), p.value] for p in (pts if s["frequency"] != "daily" else pts[::5] + pts[-1:])]})
    return out
