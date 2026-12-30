"""Fills an account with invented sample data so the app can be explored: python -m app.demo email password

Merchants, amounts and salary are made up. Every row says "sample" in its source, and the account name says so too.
"""

import random
import sys
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select

from .db import SessionLocal
from .models import Account, Category, Goal, Subscription, Transaction, User
from .security import hash_password
from .services.categorize import create_defaults
from .services.common import add_months, dedupe_hash, merchant_key, month_start

MONTHS = 14


def seed(email: str, password: str, today: date | None = None) -> int:
    today, rnd = today or date.today(), random.Random(7)
    with SessionLocal() as db:
        if db.scalar(select(User.id).where(User.email == email)):
            raise SystemExit("This account already exists.")
        u = User(email=email, password_hash=hash_password(password), name="Sample", settings={"language": "en"},
                 profile={"country": "FR", "city": "Lyon", "currency": "EUR", "housing": "tenant", "employment": "employed", "contract": "cdi",
                          "salary": {"status": "private", "gross_monthly": 2650}})
        db.add(u)
        db.flush()
        create_defaults(db, u.id)
        db.flush()
        cats = {c.key: c.id for c in db.scalars(select(Category).where(Category.user_id == u.id))}
        start = add_months(month_start(today), -MONTHS)
        cur = Account(user_id=u.id, name="Current account (sample)", kind="checking", currency="EUR", opening_balance=Decimal("1450"), opening_date=start)
        sav = Account(user_id=u.id, name="Livret A (sample)", kind="savings", currency="EUR", opening_balance=Decimal("2300"), opening_date=start)
        db.add_all([cur, sav])
        db.flush()

        def add(acc: Account, d: date, amount: float, merchant: str, cat: str) -> None:
            if d > today:
                return
            amt = Decimal(str(round(amount, 2)))
            db.add(Transaction(user_id=u.id, account_id=acc.id, date=d, amount=amt, currency="EUR", description=merchant, merchant=merchant, merchant_key=merchant_key(merchant),
                               category_id=cats[cat], source="sample", dedupe_hash=dedupe_hash(acc.id, d, amt, merchant)))

        for i in range(MONTHS + 1):
            m = add_months(start, i)

            def on(day: int, m: date = m) -> date:
                return m + timedelta(days=day - 1)
            add(cur, on(28), 2065 if i < 9 else 2110, "Atelier Nord Salaire", "salary")
            add(cur, on(3), -720, "Agence Bellecour Loyer", "rent")
            add(cur, on(5), -62 - 28 * (m.month in (12, 1, 2)) + rnd.uniform(-4, 4), "EDF", "utilities")
            add(cur, on(6), -29.99, "Free Internet", "telecom")
            add(cur, on(8), -13.49 if i < 8 else -14.99, "Netflix", "subscriptions")
            add(cur, on(11), -11.12, "Spotify", "subscriptions")
            add(cur, on(12), -34.90, "Basic Fit", "sport")
            add(cur, on(2), -75.90, "TCL Abonnement", "transport")
            if i % 12 == 4:
                add(cur, on(17), -186, "MAIF Assurance", "insurance")
            add(cur, on(29), -250, "Virement Livret A", "transfer")
            add(sav, on(29), 250, "Virement Livret A", "transfer")
            for _ in range(rnd.randint(7, 9)):
                add(cur, on(rnd.randint(1, 28)), -rnd.uniform(18, 62), rnd.choice(["Carrefour City", "Monoprix", "Lidl", "Marché"]), "groceries")
            for _ in range(rnd.randint(4, 6) + (4 if i >= MONTHS - 3 else 0)):
                add(cur, on(rnd.randint(1, 28)), -rnd.uniform(11, 34), rnd.choice(["Le Bouchon", "Pizzeria Roma", "Café Vert", "Sushi Bar"]), "restaurants")
            for _ in range(rnd.randint(1, 3)):
                add(cur, on(rnd.randint(1, 28)), -rnd.uniform(9, 45), rnd.choice(["Cinéma Lumière", "Librairie", "Fnac"]), "entertainment")
            if rnd.random() < 0.5:
                add(cur, on(rnd.randint(1, 28)), -rnd.uniform(20, 90), "Décathlon", "shopping")
            if i in (3, 9):
                add(cur, on(14), -rnd.uniform(230, 340), "SNCF Voyageurs", "travel")
        add(cur, today - timedelta(days=9), -489, "Fnac Appareil photo", "entertainment")
        db.add_all([
            Goal(user_id=u.id, name="Emergency fund", kind="emergency", target_amount=Decimal(8000), saved_amount=Decimal(5800), monthly_contribution=Decimal(150), priority=1, target_date=add_months(today, 14)),
            Goal(user_id=u.id, name="Japan trip", kind="travel", target_amount=Decimal(3200), saved_amount=Decimal(400), monthly_contribution=Decimal(150), priority=2, target_date=add_months(today, 12)),
            Subscription(user_id=u.id, name="Netflix", merchant_key=merchant_key("Netflix"), price=Decimal("13.49"), cadence="monthly", last_used=today - timedelta(days=80)),
        ])
        db.commit()
        return u.id


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python -m app.demo email password")
    seed(sys.argv[1], sys.argv[2])
    print("Sample account created.")
