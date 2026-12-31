"""Finds payments and income that repeat on a schedule."""

import itertools
from collections import defaultdict
from datetime import date, timedelta
from statistics import median
from typing import Any

from .common import add_months
from .ledger import Ledger, Tx

# name: (days, tolerance, minimum occurrences, months per cycle)
CADENCES = {
    "weekly": (7, 1.5, 5, 0.23), "monthly": (30.4, 4, 3, 1), "quarterly": (91.3, 9, 3, 3),
    "semiannual": (182.6, 14, 3, 6), "annual": (365.2, 20, 2, 12),
}
PER_YEAR = {"weekly": 52, "monthly": 12, "quarterly": 4, "semiannual": 2, "annual": 1}
# Regular visits to these are habits, not commitments, unless the amount never moves.
HABIT = {"groceries", "restaurants", "transport", "cash", "shopping", "health", "uncategorised", "other_expense",
         "entertainment", "travel", "personal_care", "gifts"}


def next_date(d: date, cadence: str, day: int | None = None) -> date:
    if cadence == "weekly":
        return d + timedelta(days=7)
    n = add_months(d, {"monthly": 1, "quarterly": 3, "semiannual": 6, "annual": 12}[cadence])
    if day and cadence != "annual":
        first = n.replace(day=1)
        n = min(add_months(first, 1) - timedelta(days=1), first + timedelta(days=day - 1))
    return n


def detect(ledger: Ledger, today: date) -> list[dict[str, Any]]:
    groups: dict[tuple[str, bool], list[Tx]] = defaultdict(list)
    for t in ledger.tx:
        if t.key and t.kind != "transfer":
            groups[(t.key, t.amount > 0)].append(t)
    horizon = min(today, ledger.last or today)
    found = []
    for (key, is_in), txs in groups.items():
        days = sorted({t.date for t in txs})
        if len(days) < 2:
            continue
        gaps = [(b - a).days for a, b in itertools.pairwise(days)]
        g = median(gaps)
        cadence = next((c for c, (d, tol, _, _) in CADENCES.items() if abs(g - d) <= tol), None)
        if not cadence:
            continue
        d, tol, need, _ = CADENCES[cadence]
        regular = sum(abs(x - d) <= tol * 1.5 for x in gaps) / len(gaps)
        amounts = [abs(t.amount) for t in txs]
        recent = amounts[-6:]
        mid = median(recent)
        spread = (max(recent) - min(recent)) / mid if mid else 1
        if len(days) < need or regular < 0.75 or len(txs) > len(days) * 1.3:
            continue
        if not is_in and txs[-1].cat_key in HABIT and spread > 0.02:
            continue
        if cadence == "annual" and spread > 0.35:
            continue
        last = txs[-1]
        usual_day = int(median([x.day for x in days[-6:]]))
        nxt = next_date(last.date, cadence, usual_day)
        active = (horizon - last.date).days <= d + tol * 2 + 5
        # Price change: compare the latest amount with the amount that held before it.
        change = None
        steady = [round(a, 2) for a in amounts]
        prior = [a for a in steady[:-1] if abs(a - steady[-1]) > 0.005]
        if prior and spread < 0.6 and txs[-1].cat_key not in {"utilities"}:
            i = max(j for j, a in enumerate(steady[:-1]) if abs(a - steady[-1]) > 0.005)
            old = steady[i]
            if i >= 1 and abs(steady[i - 1] - old) < 0.01 and old:  # old price had been stable
                change = {"from": old, "to": steady[-1], "pct": round(steady[-1] / old - 1, 4), "since": txs[i + 1].date.isoformat()}
        found.append({
            "key": key, "name": last.merchant or key.title(), "direction": "in" if is_in else "out", "cadence": cadence,
            "amount": round(mid if spread > 0.1 else amounts[-1], 2), "last_amount": round(amounts[-1], 2),
            "annual": round((mid if spread > 0.1 else amounts[-1]) * PER_YEAR[cadence], 2),
            "monthly": round((mid if spread > 0.1 else amounts[-1]) * PER_YEAR[cadence] / 12, 2),
            "last": last.date.isoformat(), "next": nxt.isoformat(), "active": active, "count": len(days),
            "regularity": round(regular, 2), "category": last.cat_key, "category_id": last.cat.id if last.cat else None,
            "variable": spread > 0.1, "price_change": change, "transaction_ids": [t.id for t in txs[-12:]],
        })
    return sorted(found, key=lambda r: -r["annual"])


def upcoming(items: list[dict[str, Any]], today: date, days: int = 35) -> list[dict[str, Any]]:
    out = []
    for r in items:
        if not r["active"]:
            continue
        d = date.fromisoformat(r["next"])
        while d < today:
            d = next_date(d, r["cadence"], d.day)
        while d <= today + timedelta(days=days):
            out.append({"date": d.isoformat(), "name": r["name"], "amount": r["amount"], "direction": r["direction"],
                        "category": r["category"], "cadence": r["cadence"], "key": r["key"]})
            d = next_date(d, r["cadence"], d.day)
    return sorted(out, key=lambda x: x["date"])
