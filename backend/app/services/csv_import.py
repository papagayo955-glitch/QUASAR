"""CSV import: detect layout, parse European formats, preview, find duplicates. Nothing is saved here."""

import csv
import io
import re
from collections import Counter
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import Transaction
from .categorize import Suggester
from .common import dedupe_hash, merchant_key, strip_accents

HEADERS = {
    "date": ["date operation", "date de l operation", "date comptable", "date d operation", "dateop", "date", "booking date",
             "transaction date", "completed date", "started date", "buchungstag", "fecha", "date valeur", "dateval"],
    "description": ["libelle", "label", "description", "intitule", "libelle operation", "libelle simplifie", "details",
                    "payee", "narrative", "communication", "reference", "wording", "verwendungszweck", "concepto"],
    "amount": ["montant", "amount", "montant eur", "montant en euros", "valeur", "betrag", "importe", "amount eur"],
    "debit": ["debit", "debit euros", "debit eur", "paid out", "money out", "sortie", "withdrawal"],
    "credit": ["credit", "credit euros", "credit eur", "paid in", "money in", "entree", "deposit"],
    "type": ["type", "sens", "transaction type", "type operation", "debit credit"],
    "merchant": ["merchant", "marchand", "commercant", "supplierfound", "beneficiary", "beneficiaire", "counterparty"],
    "currency": ["currency", "devise", "waehrung", "moneda"],
}
DATE_FORMATS = {
    "dmy": ["%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d/%m/%y", "%d-%m-%y", "%d.%m.%y"],
    "mdy": ["%m/%d/%Y", "%m-%d-%Y", "%m/%d/%y"],
    "ymd": ["%Y-%m-%d", "%Y/%m/%d", "%Y%m%d", "%Y.%m.%d"],
}
DEBIT_WORDS = {"debit", "d", "expense", "depense", "out", "sortie", "withdrawal", "card payment"}


class ImportError_(ValueError):
    pass


def decode(raw: bytes) -> str:
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if "\x00" in text:
        raise ImportError_("This does not look like a CSV text file.")
    return text


def _norm(h: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", strip_accents(h).lower()).split())


def parse_amount(s: str) -> Decimal | None:
    """1 234,56 / 1.234,56 / 1,234.56 / -12,00 € / (12.00) / 12,00-"""
    t = s.strip().replace("\u2212", "-").replace("\u00a0", "").replace("\u202f", "").replace(" ", "").replace("'", "")
    t = re.sub(r"[€$£]|EUR|USD|GBP|CHF", "", t, flags=re.IGNORECASE)
    if not t:
        return None
    neg = t.startswith("-") or t.endswith("-") or (t.startswith("(") and t.endswith(")"))
    t = t.strip("+-()")
    if "," in t and "." in t:
        t = t.replace(".", "").replace(",", ".") if t.rfind(",") > t.rfind(".") else t.replace(",", "")
    elif "," in t:
        head, _, tail = t.rpartition(",")
        t = t.replace(",", "") if ("," in head) else f"{head}.{tail}"
    elif t.count(".") > 1:
        t = t.replace(".", "")
    if not re.fullmatch(r"\d*\.?\d+|\d+\.", t):
        return None
    try:
        v = Decimal(t).quantize(Decimal("0.01"))
    except InvalidOperation:
        return None
    if abs(v) >= Decimal("1e11"):
        return None
    return -v if neg else v


def parse_date(s: str, order: str) -> date | None:
    t = s.strip().split("T")[0].split(" ")[0]
    for f in DATE_FORMATS[order]:
        try:
            return datetime.strptime(t, f).date()
        except ValueError:
            continue
    return None


def detect_date_order(values: list[str]) -> tuple[str, bool]:
    """Return (order, ambiguous). Day-first is preferred when both readings work, as in France."""
    vals = [v for v in values if v.strip()][:400]
    if not vals:
        return "dmy", False
    score = {o: sum(parse_date(v, o) is not None for v in vals) / len(vals) for o in DATE_FORMATS}
    if score["ymd"] == max(score.values()) and score["ymd"] > 0:
        return "ymd", False
    if score["mdy"] > score["dmy"]:
        return "mdy", False
    return "dmy", score["mdy"] == score["dmy"] and score["dmy"] > 0


def read_table(text: str) -> tuple[list[str], list[list[str]], str]:
    lines = text.splitlines()
    if not any(x.strip() for x in lines):
        raise ImportError_("The file is empty.")
    best, best_delim = -1, ";"
    for d in (";", "\t", ",", "|"):
        rows = list(csv.reader(io.StringIO("\n".join(lines[:60])), delimiter=d))
        widths = Counter(len(r) for r in rows if len(r) > 1)
        if widths:
            w, n = widths.most_common(1)[0]
            score = n * 10 + min(w, 12)
            if score > best:
                best, best_delim = score, d
    if best < 0:
        raise ImportError_("No columns found. The file needs separators such as ; , or tabs.")
    rows = [r for r in csv.reader(io.StringIO(text), delimiter=best_delim) if any(c.strip() for c in r)]
    known = {h for v in HEADERS.values() for h in v}
    # Banks often put account details above the real header row.
    head = max(range(min(len(rows), 25)), key=lambda i: (sum(_norm(c) in known for c in rows[i]), -i))
    if sum(_norm(c) in known for c in rows[head]) == 0:
        width = max(len(r) for r in rows)
        return [f"Column {i + 1}" for i in range(width)], rows, best_delim
    header = [c.strip() or f"Column {i + 1}" for i, c in enumerate(rows[head])]
    return header, rows[head + 1:], best_delim


def detect_mapping(header: list[str], rows: list[list[str]]) -> dict[str, Any]:
    normed = [_norm(h) for h in header]
    m: dict[str, Any] = {k: None for k in HEADERS}
    used: set[int] = set()
    for field, names in HEADERS.items():
        for n in names:
            hit = next((i for i, h in enumerate(normed) if h == n and i not in used), None)
            if hit is not None:
                m[field] = hit
                used.add(hit)
                break
    sample = rows[:50]

    def col(i: int) -> list[str]:
        return [r[i] for r in sample if i < len(r) and r[i].strip()]

    free = [i for i in range(len(header)) if i not in used]
    if m["date"] is None:
        for i in free:
            v = col(i)
            if v and sum(any(parse_date(x, o) for o in DATE_FORMATS) for x in v) / len(v) > 0.8:
                m["date"] = i
                free.remove(i)
                break
    if m["amount"] is None and m["debit"] is None and m["credit"] is None:
        for i in free:
            v = col(i)
            if v and sum(parse_amount(x) is not None for x in v) / len(v) > 0.8:
                m["amount"] = i
                free.remove(i)
                break
    if m["description"] is None and free:
        m["description"] = max(free, key=lambda i: sum(len(x) for x in col(i)) / max(len(col(i)), 1))
    if m["amount"] is not None and (m["debit"] is not None and m["credit"] is not None):
        m["amount"] = None  # separate columns carry the sign explicitly
    m["date_order"], m["date_ambiguous"] = detect_date_order(col(m["date"]) if m["date"] is not None else [])
    m["invert"] = False
    return m


def analyse(db: Session, user_id: int, account_id: int, currency: str, text: str,
            mapping: dict[str, Any] | None = None) -> dict[str, Any]:
    header, rows, delim = read_table(text)
    m = mapping or detect_mapping(header, rows)
    n = len(header)
    for k in HEADERS:
        if m.get(k) is not None and not (isinstance(m[k], int) and 0 <= m[k] < n):
            raise ImportError_(f"Column for {k} does not exist in this file.")
    if len(rows) > 20000:
        raise ImportError_("This file has more than 20,000 rows. Split it and import each part.")
    ready = m.get("date") is not None and (m.get("amount") is not None or m.get("debit") is not None or m.get("credit") is not None)
    out: list[dict[str, Any]] = []
    sug = Suggester(db, user_id)

    def cell(r: list[str], k: str) -> str:
        i = m.get(k)
        return r[i].strip() if i is not None and i < len(r) else ""

    for idx, r in enumerate(rows if ready else []):
        problem = ""
        d = parse_date(cell(r, "date"), m.get("date_order", "dmy"))
        if m.get("amount") is not None:
            amt = parse_amount(cell(r, "amount"))
            if amt is not None and _norm(cell(r, "type")) in DEBIT_WORDS and amt > 0:
                amt = -amt
        else:
            deb, cre = parse_amount(cell(r, "debit")), parse_amount(cell(r, "credit"))
            amt = -abs(deb) if deb else (abs(cre) if cre else None)
        if amt is not None and m.get("invert"):
            amt = -amt
        if d is None:
            problem = "date"
        elif amt is None:
            problem = "amount"
        elif d.year < 1980 or d.year > 2100:
            problem = "date"
        desc = cell(r, "description")[:500] or cell(r, "merchant")[:500]
        merchant = cell(r, "merchant")[:160]
        cur = cell(r, "currency").upper()[:3] or currency
        if not re.fullmatch(r"[A-Z]{3}", cur):
            cur = currency
        key = merchant_key(merchant or desc)
        cat, why = sug.suggest(f"{merchant} {desc}", key, float(amt)) if amt is not None else (None, "none")
        out.append({
            "row": idx, "date": d.isoformat() if d else None, "amount": float(amt) if amt is not None else None,
            "description": desc, "merchant": merchant or key.title(), "merchant_key": key, "currency": cur,
            "category_id": cat, "category_reason": why, "problem": problem, "duplicate": False, "repeat": False,
            "original": {header[i] if i < n else f"Column {i + 1}": v for i, v in enumerate(r)},
            "hash": dedupe_hash(account_id, d, amt, desc) if d and amt is not None else "",
        })
    # The nth identical row in the file is a duplicate only if the ledger already holds n of them,
    # so two genuine identical coffees on one day both survive a first import.
    hashes = {x["hash"] for x in out if x["hash"]}
    existing: dict[str, int] = {}
    if hashes:
        existing = dict(db.execute(  # type: ignore[arg-type]
            select(Transaction.dedupe_hash, func.count()).where(
                Transaction.user_id == user_id, Transaction.dedupe_hash.in_(hashes)).group_by(Transaction.dedupe_hash)).all())
    seen: Counter[str] = Counter()
    for x in out:
        if x["hash"]:
            seen[x["hash"]] += 1
            x["duplicate"] = seen[x["hash"]] <= existing.get(x["hash"], 0)
            x["repeat"] = seen[x["hash"]] > 1 and not x["duplicate"]
    ok = [x for x in out if not x["problem"] and not x["duplicate"]]
    return {
        "header": header, "delimiter": delim, "mapping": m, "ready": ready, "rows": out,
        "summary": {
            "total": len(out) if ready else len(rows), "importable": len(ok),
            "duplicates": sum(x["duplicate"] for x in out), "repeats": sum(x["repeat"] for x in out),
            "problems": sum(bool(x["problem"]) for x in out),
            "money_in": round(sum(x["amount"] for x in ok if x["amount"] > 0), 2),
            "money_out": round(-sum(x["amount"] for x in ok if x["amount"] < 0), 2),
        },
        "sample": rows[:5],
    }
