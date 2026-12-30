"""Accounts, categories, transactions, CSV import, goals, subscriptions."""

from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Literal, TypeVar

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from ..config import get_settings
from ..deps import Ctx
from ..models import Account, Category, Goal, ImportBatch, Subscription, Transaction
from ..services import csv_import, recurring
from ..services.categorize import Suggester, learn
from ..services.common import dedupe_hash, merchant_key
from ..services.goals import conflicts, shift, view
from ..services.ledger import Ledger

router = APIRouter(tags=["finance"])
T = TypeVar("T")
Amt = Field(ge=-1e10, le=1e10, decimal_places=2)


def own[T](db: Session, model: type[T], id_: int, user_id: int) -> T:
    """Fetch a row only if it belongs to this person; otherwise it does not exist."""
    row = db.get(model, id_)
    if row is None or row.user_id != user_id:  # type: ignore[attr-defined]
        raise HTTPException(404, "Not found.")
    return row


def patch(row: Any, body: BaseModel) -> None:
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(row, k, v)


# ---------------------------------------------------------------- accounts
class AccountIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    kind: Literal["checking", "savings", "investment", "loan"] = "checking"
    currency: str = Field("EUR", pattern="^[A-Z]{3}$")
    opening_balance: Decimal = Field(Decimal(0), ge=-1e10, le=1e10, decimal_places=2)
    opening_date: date
    archived: bool = False


@router.get("/accounts")
def accounts(c: Ctx = Depends()) -> list[dict[str, Any]]:
    led = Ledger(c.db, c.user)
    n: dict[int, int] = dict(c.db.execute(select(Transaction.account_id, func.count()).where(Transaction.user_id == c.user.id).group_by(Transaction.account_id)).all())  # type: ignore[arg-type]
    return [{"id": a.id, "name": a.name, "kind": a.kind, "currency": a.currency, "opening_balance": float(a.opening_balance), "opening_date": a.opening_date.isoformat(),
             "archived": a.archived, "transactions": n.get(a.id, 0), "balance": None if (b := led.balance(a, c.today)) is None else round(b, 2)} for a in led.accounts]


@router.post("/accounts", status_code=201)
def add_account(body: AccountIn, c: Ctx = Depends()) -> dict[str, int]:
    a = Account(user_id=c.user.id, **body.model_dump())
    c.db.add(a)
    c.db.commit()
    return {"id": a.id}


@router.put("/accounts/{id_}", status_code=204)
def edit_account(id_: int, body: AccountIn, c: Ctx = Depends()) -> None:
    patch(own(c.db, Account, id_, c.user.id), body)
    c.db.commit()


class RealBalance(BaseModel):
    balance: Decimal = Amt


@router.post("/accounts/{id_}/reconcile")
def reconcile(id_: int, body: RealBalance, c: Ctx = Depends()) -> dict[str, float]:
    """Set the opening balance so that today's calculated balance equals what the bank shows."""
    a = own(c.db, Account, id_, c.user.id)
    first = c.db.scalar(select(func.min(Transaction.date)).where(Transaction.account_id == a.id))
    if first and first < a.opening_date:
        a.opening_date = first
    total = c.db.scalar(select(func.coalesce(func.sum(Transaction.amount), 0)).where(Transaction.account_id == a.id, Transaction.date >= a.opening_date, Transaction.date <= c.today))
    a.opening_balance = body.balance - Decimal(total or 0)
    c.db.commit()
    return {"opening_balance": float(a.opening_balance)}


@router.delete("/accounts/{id_}", status_code=204)
def remove_account(id_: int, c: Ctx = Depends()) -> None:
    c.db.delete(own(c.db, Account, id_, c.user.id))
    c.db.commit()


# ---------------------------------------------------------------- categories
def cat_view(x: Category) -> dict[str, Any]:
    return {"id": x.id, "key": x.key, "name_en": x.name_en, "name_fr": x.name_fr, "kind": x.kind, "nature": x.nature, "essential": x.essential}


@router.get("/categories")
def categories(c: Ctx = Depends()) -> list[dict[str, Any]]:
    return [cat_view(x) for x in c.db.scalars(select(Category).where(Category.user_id == c.user.id).order_by(Category.id))]


class CategoryIn(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=80)
    kind: Literal["income", "expense", "transfer"] = "expense"
    nature: Literal["fixed", "variable"] | None = None
    essential: bool | None = None


@router.post("/categories", status_code=201)
def add_category(body: CategoryIn, c: Ctx = Depends()) -> dict[str, Any]:
    if not body.name:
        raise HTTPException(422, "A category needs a name.")
    key = merchant_key(body.name).replace(" ", "_") or "custom"
    if c.db.scalar(select(Category.id).where(Category.user_id == c.user.id, Category.key == key)):
        raise HTTPException(409, "A category with this name already exists.")
    x = Category(user_id=c.user.id, key=key[:60], name_en=body.name, name_fr=body.name, kind=body.kind, nature=body.nature or "variable", essential=bool(body.essential))
    c.db.add(x)
    c.db.commit()
    return cat_view(x)


@router.patch("/categories/{id_}")
def edit_category(id_: int, body: CategoryIn, c: Ctx = Depends()) -> dict[str, Any]:
    x = own(c.db, Category, id_, c.user.id)
    if body.name:
        setattr(x, "name_fr" if c.lang == "fr" else "name_en", body.name)
    if body.nature:
        x.nature = body.nature
    if body.essential is not None:
        x.essential = body.essential
    c.db.commit()
    return cat_view(x)


# ---------------------------------------------------------------- transactions
class TransactionIn(BaseModel):
    account_id: int
    date: date
    amount: Decimal = Amt
    description: str = Field("", max_length=500)
    merchant: str = Field("", max_length=160)
    category_id: int | None = None
    currency: str | None = Field(None, pattern="^[A-Z]{3}$")
    notes: str = Field("", max_length=5000)
    apply_to_merchant: bool = False  # also recategorise past and future payments to this merchant


def tx_view(t: Transaction) -> dict[str, Any]:
    return {"id": t.id, "date": t.date.isoformat(), "amount": float(t.amount), "currency": t.currency, "description": t.description, "merchant": t.merchant,
            "category_id": t.category_id, "account_id": t.account_id, "notes": t.notes, "source": t.source, "original": t.original, "import_batch_id": t.import_batch_id}


@router.get("/transactions")
def transactions(c: Ctx = Depends(), q: str = "", category_id: int | None = None, account_id: int | None = None, start: date | None = None, end: date | None = None,
                 direction: Literal["", "in", "out"] = "", ids: str = "", page: int = 1, size: int = 50) -> dict[str, Any]:
    f = [Transaction.user_id == c.user.id]
    if q:
        like = f"%{q.replace('%', '').replace('_', '')}%"
        f.append(or_(Transaction.description.ilike(like), Transaction.merchant.ilike(like), Transaction.notes.ilike(like)))
    if category_id:
        f.append(Transaction.category_id == category_id)
    if account_id:
        f.append(Transaction.account_id == account_id)
    if start:
        f.append(Transaction.date >= start)
    if end:
        f.append(Transaction.date <= end)
    if direction:
        f.append(Transaction.amount > 0 if direction == "in" else Transaction.amount < 0)
    if ids:
        f.append(Transaction.id.in_([int(x) for x in ids.split(",")[:200] if x.isdigit()]))
    size = min(max(size, 1), 200)
    total, inn, out = c.db.execute(select(func.count(), func.coalesce(func.sum(Transaction.amount).filter(Transaction.amount > 0), 0),
                                          func.coalesce(func.sum(Transaction.amount).filter(Transaction.amount < 0), 0)).where(*f)).one()
    rows = c.db.scalars(select(Transaction).where(*f).order_by(Transaction.date.desc(), Transaction.id.desc()).offset((max(page, 1) - 1) * size).limit(size))
    return {"total": total, "money_in": float(inn), "money_out": -float(out), "page": page, "size": size, "items": [tx_view(t) for t in rows]}


def _check(c: Ctx, body: TransactionIn) -> Account:
    if body.category_id:
        own(c.db, Category, body.category_id, c.user.id)
    return own(c.db, Account, body.account_id, c.user.id)


@router.post("/transactions", status_code=201)
def add_transaction(body: TransactionIn, c: Ctx = Depends()) -> dict[str, Any]:
    acc = _check(c, body)
    if body.amount == 0:
        raise HTTPException(422, "The amount cannot be zero.")
    key = merchant_key(body.merchant or body.description)
    cat = body.category_id or Suggester(c.db, c.user.id).suggest(f"{body.merchant} {body.description}", key, float(body.amount))[0]
    t = Transaction(user_id=c.user.id, **body.model_dump(exclude={"apply_to_merchant", "currency", "category_id"}), category_id=cat, currency=body.currency or acc.currency, merchant_key=key,
                    dedupe_hash=dedupe_hash(acc.id, body.date, body.amount, body.description or body.merchant))
    c.db.add(t)
    c.db.commit()
    return tx_view(t)


@router.put("/transactions/{id_}")
def edit_transaction(id_: int, body: TransactionIn, c: Ctx = Depends()) -> dict[str, Any]:
    t = own(c.db, Transaction, id_, c.user.id)
    acc = _check(c, body)
    changed_cat = body.category_id != t.category_id
    for k, v in body.model_dump(exclude={"apply_to_merchant", "currency"}).items():
        setattr(t, k, v)
    t.currency = body.currency or t.currency
    t.merchant_key = merchant_key(body.merchant or body.description)
    if t.source == "manual":  # imported rows keep their hash so a re-import still recognises them
        t.dedupe_hash = dedupe_hash(acc.id, t.date, t.amount, t.description or t.merchant)
    if body.category_id and body.apply_to_merchant and t.merchant_key:
        learn(c.db, c.user.id, t.merchant_key, body.category_id)
        c.db.execute(update(Transaction).where(Transaction.user_id == c.user.id, Transaction.merchant_key == t.merchant_key).values(category_id=body.category_id))
    elif body.category_id and changed_cat:
        learn(c.db, c.user.id, t.merchant_key, body.category_id)
    c.db.commit()
    return tx_view(t)


@router.delete("/transactions/{id_}", status_code=204)
def delete_transaction(id_: int, c: Ctx = Depends()) -> None:
    c.db.delete(own(c.db, Transaction, id_, c.user.id))
    c.db.commit()


# ---------------------------------------------------------------- CSV import
class Mapping(BaseModel):
    date: int | None = None
    description: int | None = None
    amount: int | None = None
    debit: int | None = None
    credit: int | None = None
    type: int | None = None
    merchant: int | None = None
    currency: int | None = None
    date_order: Literal["dmy", "mdy", "ymd"] = "dmy"
    invert: bool = False


class Commit(BaseModel):
    skip: list[int] = Field(default_factory=list, max_length=20000)  # rows the person unticked
    include_duplicates: list[int] = Field(default_factory=list, max_length=20000)
    categories: dict[int, int] = Field(default_factory=dict)  # row -> category chosen by the person


def _preview(c: Ctx, b: ImportBatch, mapping: dict[str, Any] | None) -> dict[str, Any]:
    acc = own(c.db, Account, b.account_id, c.user.id)
    r = csv_import.analyse(c.db, c.user.id, acc.id, acc.currency, b.content, mapping)
    b.mapping = r["mapping"]
    b.row_count = len(r["rows"])
    return {**r, "batch_id": b.id, "filename": b.filename, "account_id": acc.id}


@router.post("/imports", status_code=201)
def upload(c: Ctx = Depends(), account_id: int = Form(), file: UploadFile = File()) -> dict[str, Any]:
    acc = own(c.db, Account, account_id, c.user.id)
    limit = get_settings().max_upload_bytes
    raw = file.file.read(limit + 1)
    if len(raw) > limit:
        raise HTTPException(413, "This file is too large. The limit is 5 MB.")
    b = ImportBatch(user_id=c.user.id, account_id=acc.id, filename=(file.filename or "import.csv")[:200], content=csv_import.decode(raw))
    c.db.add(b)
    c.db.flush()
    out = _preview(c, b, None)
    c.db.commit()
    return out


@router.post("/imports/{id_}/preview")
def remap(id_: int, body: Mapping, c: Ctx = Depends()) -> dict[str, Any]:
    b = own(c.db, ImportBatch, id_, c.user.id)
    if b.status != "preview":
        raise HTTPException(409, "This file has already been imported.")
    out = _preview(c, b, body.model_dump())
    c.db.commit()
    return out


@router.post("/imports/{id_}/commit")
def commit(id_: int, body: Commit, c: Ctx = Depends()) -> dict[str, Any]:
    b = c.db.scalar(select(ImportBatch).where(ImportBatch.id == id_, ImportBatch.user_id == c.user.id).with_for_update())
    if not b:
        raise HTTPException(404, "Not found.")
    if b.status != "preview":
        raise HTTPException(409, "This file has already been imported.")
    r = _preview(c, b, b.mapping)
    if not r["ready"]:
        raise HTTPException(422, "Choose the date and amount columns first.")
    valid = set(c.db.scalars(select(Category.id).where(Category.user_id == c.user.id)))
    skip, dup, n = set(body.skip), set(body.include_duplicates), 0
    for x in r["rows"]:
        if x["problem"] or x["row"] in skip or (x["duplicate"] and x["row"] not in dup):
            continue
        cat = body.categories.get(x["row"], x["category_id"])
        cat = cat if cat in valid else x["category_id"]
        if x["row"] in body.categories and cat:
            learn(c.db, c.user.id, x["merchant_key"], cat)
            c.db.flush()
        c.db.add(Transaction(user_id=c.user.id, account_id=b.account_id, date=date.fromisoformat(x["date"]), amount=Decimal(str(x["amount"])), currency=x["currency"],
                             description=x["description"], merchant=x["merchant"], merchant_key=x["merchant_key"], category_id=cat, source="csv", import_batch_id=b.id,
                             original=x["original"], dedupe_hash=x["hash"]))
        n += 1
    b.status, b.row_count = "committed", n
    first = c.db.scalar(select(func.min(Transaction.date)).where(Transaction.account_id == b.account_id))
    c.db.commit()
    acc = own(c.db, Account, b.account_id, c.user.id)
    return {"imported": n, "before_opening": bool(first and first < acc.opening_date), "account_id": acc.id}


@router.get("/imports")
def imports(c: Ctx = Depends()) -> list[dict[str, Any]]:
    rows = c.db.scalars(select(ImportBatch).where(ImportBatch.user_id == c.user.id, ImportBatch.status == "committed").order_by(ImportBatch.id.desc()))
    return [{"id": b.id, "filename": b.filename, "created_at": b.created_at.isoformat(), "rows": b.row_count, "account_id": b.account_id} for b in rows]


@router.delete("/imports/{id_}", status_code=204)
def undo_import(id_: int, c: Ctx = Depends()) -> None:
    """Undo: removes the batch and every transaction it created. Also used to cancel a preview."""
    b = own(c.db, ImportBatch, id_, c.user.id)
    for t in c.db.scalars(select(Transaction).where(Transaction.import_batch_id == b.id, Transaction.user_id == c.user.id)):
        c.db.delete(t)
    c.db.flush()
    c.db.delete(b)
    c.db.commit()


# ---------------------------------------------------------------- goals
class GoalIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    kind: Literal["emergency", "moving", "property", "car", "equipment", "travel", "education", "career", "savings", "independence"] = "savings"
    target_amount: Decimal = Field(gt=0, le=1e10, decimal_places=2)
    saved_amount: Decimal = Field(Decimal(0), ge=0, le=1e10, decimal_places=2)
    monthly_contribution: Decimal = Field(Decimal(0), ge=0, le=1e8, decimal_places=2)
    target_date: date | None = None
    priority: int = Field(1, ge=1, le=99)
    status: Literal["active", "done", "paused"] = "active"


def goal_views(c: Ctx) -> list[dict[str, Any]]:
    return [view(g, c.today) for g in c.db.scalars(select(Goal).where(Goal.user_id == c.user.id).order_by(Goal.priority, Goal.id))]


@router.get("/goals")
def goals(c: Ctx = Depends(), extra: float = 0) -> dict[str, Any]:
    led = Ledger(c.db, c.user)
    avg = led.averages(c.today)
    cap = avg["net"] if avg["months"] else None
    gs = goal_views(c)
    return {"goals": gs, "conflicts": conflicts(gs, cap), "capacity_months": avg["months"], "shift": shift(gs, cap, extra) if extra and cap is not None else []}


@router.post("/goals", status_code=201)
def add_goal(body: GoalIn, c: Ctx = Depends()) -> dict[str, Any]:
    g = Goal(user_id=c.user.id, **body.model_dump())
    c.db.add(g)
    c.db.commit()
    return view(g, c.today)


@router.put("/goals/{id_}")
def edit_goal(id_: int, body: GoalIn, c: Ctx = Depends()) -> dict[str, Any]:
    g = own(c.db, Goal, id_, c.user.id)
    patch(g, body)
    c.db.commit()
    return view(g, c.today)


@router.delete("/goals/{id_}", status_code=204)
def delete_goal(id_: int, c: Ctx = Depends()) -> None:
    c.db.delete(own(c.db, Goal, id_, c.user.id))
    c.db.commit()


# ---------------------------------------------------------------- subscriptions
class SubscriptionIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    provider: str = Field("", max_length=120)
    merchant_key: str = Field("", max_length=160)
    price: Decimal = Field(ge=0, le=1e8, decimal_places=2)
    currency: str = Field("EUR", pattern="^[A-Z]{3}$")
    cadence: Literal["weekly", "monthly", "quarterly", "semiannual", "annual"] = "monthly"
    category_id: int | None = None
    next_payment: date | None = None
    renewal_date: date | None = None
    cancelled_on: date | None = None
    payment_method: str = Field("", max_length=60)
    status: Literal["active", "cancelled", "dismissed"] = "active"
    last_used: date | None = None
    notes: str = Field("", max_length=2000)


@router.get("/subscriptions")
def subscriptions(c: Ctx = Depends()) -> dict[str, Any]:
    led = Ledger(c.db, c.user)
    rec = recurring.detect(led, c.today)
    rows = list(c.db.scalars(select(Subscription).where(Subscription.user_id == c.user.id).order_by(Subscription.name)))
    known = {s.merchant_key: s for s in rows if s.merchant_key}
    by_key = {r["key"]: r for r in rec if r["direction"] == "out"}
    items, flags = [], []
    for s in rows:
        if s.status == "dismissed":
            continue
        r = by_key.get(s.merchant_key)
        annual = float(s.price) * recurring.PER_YEAR[s.cadence]
        nxt = s.next_payment or (date.fromisoformat(r["next"]) if r else None)
        while nxt and nxt < c.today and s.status == "active":
            nxt = recurring.next_date(nxt, s.cadence, nxt.day)
        items.append({"id": s.id, "name": s.name, "provider": s.provider, "price": float(s.price), "currency": s.currency, "cadence": s.cadence, "annual": round(annual, 2),
                      "category_id": s.category_id, "next_payment": nxt.isoformat() if nxt else None, "renewal_date": s.renewal_date.isoformat() if s.renewal_date else None,
                      "cancelled_on": s.cancelled_on.isoformat() if s.cancelled_on else None, "payment_method": s.payment_method, "status": s.status, "merchant_key": s.merchant_key,
                      "last_used": s.last_used.isoformat() if s.last_used else None, "notes": s.notes, "detected": r})
        if s.status == "active":
            if s.last_used and (c.today - s.last_used).days > 60:
                flags.append({"type": "unused", "name": s.name, "id": s.id, "days": (c.today - s.last_used).days, "annual": round(annual, 2)})
            if s.renewal_date and 0 <= (s.renewal_date - c.today).days <= 45:
                flags.append({"type": "renewal", "name": s.name, "id": s.id, "days": (s.renewal_date - c.today).days, "annual": round(annual, 2)})
            if r and abs(r["last_amount"] - float(s.price)) > 0.01 and s.currency == led.base:
                flags.append({"type": "price", "name": s.name, "id": s.id, "from": float(s.price), "to": r["last_amount"]})
        elif s.status == "cancelled" and s.cancelled_on and r and date.fromisoformat(r["last"]) > s.cancelled_on + timedelta(days=5):
            flags.append({"type": "still_charged", "name": s.name, "id": s.id, "last": r["last"], "to": r["last_amount"]})
    candidates = []
    for r in rec:
        if r["direction"] != "out" or not r["active"] or r["key"] in known:
            continue
        candidates.append(r)
        if r["price_change"] and r["price_change"]["pct"] > 0.01:
            flags.append({"type": "price", "name": r["name"], "key": r["key"], "from": r["price_change"]["from"], "to": r["price_change"]["to"]})
        if (c.today - date.fromisoformat(r["last"])).days < 40 and r["category"] == "subscriptions" and r["count"] >= 6:
            flags.append({"type": "review", "name": r["name"], "key": r["key"], "annual": r["annual"], "count": r["count"]})
    groups: dict[str, list[str]] = {}
    video = ("netflix", "disney", "prime video", "canal", "paramount", "max", "apple tv", "ocs")
    music = ("spotify", "deezer", "apple music", "youtube music", "tidal", "qobuz")
    gym = ("basic fit", "fitness", "neoness", "gym", "on air")
    cloud = ("icloud", "google one", "dropbox", "onedrive")
    active_names = [i["name"] for i in items if i["status"] == "active"] + [r["name"] for r in candidates]
    for label, words in (("video", video), ("music", music), ("gym", gym), ("cloud", cloud)):
        hit = [n for n in active_names if any(w in n.lower() for w in words)]
        if len(hit) > 1:
            groups[label] = hit
    flags += [{"type": "overlap", "group": k, "names": v} for k, v in groups.items()]
    tracked = sum(i["annual"] for i in items if i["status"] == "active")
    # A detected payment already tracked is counted once, through the tracked entry.
    return {"items": items, "candidates": candidates, "flags": flags, "annual_tracked": round(tracked, 2), "annual_detected": round(sum(r["annual"] for r in candidates), 2),
            "upcoming": [u for u in recurring.upcoming(rec, c.today, 45) if u["direction"] == "out"]}


@router.post("/subscriptions", status_code=201)
def add_subscription(body: SubscriptionIn, c: Ctx = Depends()) -> dict[str, int]:
    if body.category_id:
        own(c.db, Category, body.category_id, c.user.id)
    s = Subscription(user_id=c.user.id, **body.model_dump())
    c.db.add(s)
    c.db.commit()
    return {"id": s.id}


@router.put("/subscriptions/{id_}", status_code=204)
def edit_subscription(id_: int, body: SubscriptionIn, c: Ctx = Depends()) -> None:
    s = own(c.db, Subscription, id_, c.user.id)
    if body.category_id:
        own(c.db, Category, body.category_id, c.user.id)
    patch(s, body)
    if s.status == "cancelled" and not s.cancelled_on:
        s.cancelled_on = c.today
    c.db.commit()


@router.delete("/subscriptions/{id_}", status_code=204)
def delete_subscription(id_: int, c: Ctx = Depends()) -> None:
    c.db.delete(own(c.db, Subscription, id_, c.user.id))
    c.db.commit()


