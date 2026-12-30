"""Shared helpers: provenance-tagged figures, periods, text localisation."""

import hashlib
import json
import re
import unicodedata
from calendar import monthrange
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any

DATA = Path(__file__).parent.parent / "data"

# Provenance classes used everywhere a number is shown.
RECORDED = "recorded"  # from the person's transactions, or an official statistic
ASSUMPTION = "assumption"  # typed in or chosen by the person, or a default they can change
ESTIMATE = "estimate"  # calculated from recorded data plus assumptions
PROJECTION = "projection"  # about the future


@lru_cache
def load_data(name: str) -> dict[str, Any]:
    return json.loads((DATA / name).read_text())


def fig(value: float | None, kind: str, how: str = "", unit: str = "eur") -> dict[str, Any]:
    if isinstance(value, float):
        value = round(value, 4 if unit in ("ratio", "pct") else 2)
    return {"value": value, "kind": kind, "how": how, "unit": unit}


def L(lang: str, en: str, fr: str) -> str:
    return fr if lang == "fr" else en


def eur(x: float, lang: str = "en", cents: bool = False) -> str:
    s = f"{abs(x):,.{2 if cents else 0}f}".replace(",", "\u202f").replace(".", ",")
    return f"{'−' if round(x, 2 if cents else 0) < 0 else ''}{s}\u00a0€"


def pct(x: float, digits: int = 0) -> str:
    return f"{x * 100:.{digits}f}".replace(".", ",").replace("-", "−") + "\u00a0%"


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


_NOISE = re.compile(
    r"\b(carte|cb|paiement|achat|prlv|prelevement|sepa|vir|virement|recu|emis|inst|instantane|facture|ref|mandat|"
    r"du|de|le|la|les|par|sarl|sas|sa|eur|fr|fra|france|card|payment|purchase|direct|debit|contactless|sans contact)\b"
)


def merchant_key(text: str) -> str:
    """Stable key for grouping 'CARTE 12/03 NETFLIX.COM 4029' and 'NETFLIX.COM' together."""
    s = strip_accents(text).lower()
    s = re.sub(r"\b\S*\d\S*\b", " ", s)
    s = re.sub(r"[^a-z& ]+", " ", s)
    s = _NOISE.sub(" ", s)
    words = [w for w in s.split() if len(w) > 1]
    return " ".join(words[:3])[:160]


def dedupe_hash(account_id: int, d: date, amount: Any, description: str) -> str:
    text = " ".join(strip_accents(description).lower().split())
    return hashlib.sha256(f"{account_id}|{d.isoformat()}|{amount:.2f}|{text}".encode()).hexdigest()


# ------------------------------------------------------------ periods
def month_start(d: date) -> date:
    return d.replace(day=1)


def add_months(d: date, n: int) -> date:
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return date(y, m + 1, min(d.day, monthrange(y, m + 1)[1]))


def period_bounds(gran: str, anchor: date) -> tuple[date, date]:
    """Inclusive start, exclusive end of the period holding anchor."""
    if gran == "day":
        return anchor, anchor + timedelta(days=1)
    if gran == "week":
        s = anchor - timedelta(days=anchor.weekday())
        return s, s + timedelta(days=7)
    if gran == "quarter":
        s = date(anchor.year, 3 * ((anchor.month - 1) // 3) + 1, 1)
        return s, add_months(s, 3)
    if gran == "year":
        return date(anchor.year, 1, 1), date(anchor.year + 1, 1, 1)
    s = month_start(anchor)
    return s, add_months(s, 1)


def shift_period(gran: str, start: date, n: int) -> date:
    if gran == "day":
        return start + timedelta(days=n)
    if gran == "week":
        return start + timedelta(days=7 * n)
    return add_months(start, n * {"month": 1, "quarter": 3, "year": 12}[gran])


def period_label(gran: str, start: date) -> str:
    return {
        "day": start.isoformat(), "week": f"{start.isocalendar()[0]}-W{start.isocalendar()[1]:02d}",
        "month": f"{start:%Y-%m}", "quarter": f"{start.year}-Q{(start.month - 1) // 3 + 1}", "year": str(start.year),
    }[gran]
