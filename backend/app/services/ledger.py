"""Loads the person's transactions into plain rows, converted to their base currency."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Account, Category, Observation, Transaction, User
from .common import add_months, month_start


@dataclass(slots=True)
class Tx:
    id: int
    date: date
    amount: float
    account_id: int
    description: str
    merchant: str
    key: str
    cat: Category | None
    raw_amount: float
    currency: str

    @property
    def kind(self) -> str:
        if self.cat and self.cat.kind == "transfer":
            return "transfer"
        return "income" if self.amount > 0 and not (self.cat and self.cat.kind == "expense") else "expense"

    @property
    def cat_key(self) -> str:
        return self.cat.key if self.cat else "uncategorised"

    def cat_name(self, lang: str) -> str:
        if not self.cat:
            return "Sans catégorie" if lang == "fr" else "Uncategorised"
        return self.cat.name_fr if lang == "fr" else self.cat.name_en


class Ledger:
    """A refund booked in an expense category reduces that expense instead of counting as income."""

    def __init__(self, db: Session, user: User):
        self.user = user
        self.base = user.profile.get("currency", "EUR")
        self.accounts = list(db.scalars(select(Account).where(Account.user_id == user.id).order_by(Account.id)))
        cats = {c.id: c for c in db.scalars(select(Category).where(Category.user_id == user.id))}
        self.cats = {c.key: c for c in cats.values()}
        self.rates: dict[str, float | None] = {self.base: 1.0}
        self.missing: dict[str, int] = defaultdict(int)
        self.db = db
        self.tx: list[Tx] = []
        acc = {a.id: a for a in self.accounts}
        for t in db.scalars(select(Transaction).where(Transaction.user_id == user.id).order_by(Transaction.date, Transaction.id)):
            r = self.rate(t.currency)
            if r is None:
                self.missing[t.currency] += 1
                continue
            if t.account_id in acc:
                self.tx.append(Tx(t.id, t.date, float(t.amount) * r, t.account_id, t.description, t.merchant,
                                  t.merchant_key, cats.get(t.category_id or 0), float(t.amount), t.currency))
        self.first = self.tx[0].date if self.tx else None
        self.last = self.tx[-1].date if self.tx else None

    def rate(self, cur: str) -> float | None:
        """Units of base currency per unit of cur, from the latest stored ECB rates. None when unknown."""
        if cur not in self.rates:
            def eur_to(c: str) -> float | None:
                if c == "EUR":
                    return 1.0
                return self.db.scalar(select(Observation.value).where(Observation.indicator_key == f"fx_{c.lower()}")
                                      .order_by(Observation.period.desc()).limit(1))
            a, b = eur_to(self.base), eur_to(cur)
            self.rates[cur] = a / b if a and b else None
        return self.rates[cur]

    # ---------------------------------------------------------- balances
    def balance(self, account: Account, on: date) -> float | None:
        r = self.rate(account.currency)
        if r is None:
            return None
        return float(account.opening_balance) * r + sum(
            t.amount for t in self.tx if t.account_id == account.id and account.opening_date <= t.date <= on)

    def balances(self, on: date) -> dict[str, float]:
        out = {"checking": 0.0, "savings": 0.0, "investment": 0.0, "loan": 0.0}
        for a in self.accounts:
            if a.archived or a.opening_date > on:
                continue
            b = self.balance(a, on)
            if b is not None:
                out[a.kind] = out.get(a.kind, 0) + b
        out["liquid"] = out["checking"] + out["savings"]
        out["net"] = out["liquid"] + out["investment"] - abs(out["loan"])
        return out

    # ---------------------------------------------------------- flows
    def between(self, start: date, end: date) -> list[Tx]:
        return [t for t in self.tx if start <= t.date < end]

    def flows(self, start: date, end: date) -> dict[str, float]:
        inc = exp = fixed = var = ess = disc = 0.0
        for t in self.between(start, end):
            k = t.kind
            if k == "income":
                inc += t.amount
            elif k == "expense":
                exp -= t.amount
                if t.cat and t.cat.nature == "fixed":
                    fixed -= t.amount
                else:
                    var -= t.amount
                if t.cat and t.cat.essential:
                    ess -= t.amount
                else:
                    disc -= t.amount
        return {"income": round(inc, 2), "expense": round(exp, 2), "net": round(inc - exp, 2), "fixed": round(fixed, 2),
                "variable": round(var, 2), "essential": round(ess, 2), "discretionary": round(disc, 2)}

    def by_category(self, start: date, end: date) -> dict[str, float]:
        out: dict[str, float] = defaultdict(float)
        for t in self.between(start, end):
            if t.kind == "expense":
                out[t.cat_key] -= t.amount
        return {k: round(v, 2) for k, v in out.items() if abs(v) >= 0.005}

    def full_months(self, today: date, limit: int = 12) -> list[date]:
        """Starts of complete calendar months with data, oldest first. The running month never counts."""
        if not self.first:
            return []
        start = month_start(self.first)
        if self.first.day > 5:  # a first month that begins mid-way would understate everything
            start = add_months(start, 1)
        cur = month_start(today)
        # If the newest import stops before today, months after it are empty, not frugal.
        if self.last and self.last < cur - timedelta(days=1):
            cur = min(cur, month_start(self.last + timedelta(days=4)))
        months = []
        while start < cur:
            months.append(start)
            start = add_months(start, 1)
        return months[-limit:]

    def monthly(self, today: date, limit: int = 12) -> list[dict[str, Any]]:
        return [{"month": m, **self.flows(m, add_months(m, 1))} for m in self.full_months(today, limit)]

    def category_averages(self, today: date, n: int = 6) -> dict[str, float]:
        """Average monthly spending per category over exactly the months that averages() uses."""
        months = self.full_months(today, n)
        if not months:
            return {}
        return {k: v / len(months) for k, v in self.by_category(months[0], add_months(months[-1], 1)).items()}

    def averages(self, today: date, n: int = 6) -> dict[str, Any]:
        rows = self.monthly(today, n)
        if not rows:
            return {"months": 0, "income": 0.0, "expense": 0.0, "net": 0.0, "fixed": 0.0, "variable": 0.0,
                    "essential": 0.0, "discretionary": 0.0}
        k = len(rows)
        return {"months": k, **{f: round(sum(r[f] for r in rows) / k, 2) for f in
                                ("income", "expense", "net", "fixed", "variable", "essential", "discretionary")}}
