"""Database models. Every private row carries user_id and cascades on account deletion."""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import JSON, Date, DateTime, ForeignKey, Index, Numeric, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base

Json = JSON().with_variant(JSONB(), "postgresql")
Money = Numeric(14, 2)


def now() -> datetime:
    return datetime.now(UTC)


def owner() -> Mapped[int]:
    return mapped_column(ForeignKey("core.users.id", ondelete="CASCADE"), index=True)


# ---------------------------------------------------------------- core
class User(Base):
    __tablename__ = "users"
    __table_args__ = {"schema": "core"}
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(300))
    name: Mapped[str] = mapped_column(String(120), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    settings: Mapped[dict[str, Any]] = mapped_column(Json, default=dict)
    profile: Mapped[dict[str, Any]] = mapped_column(Json, default=dict)


class LoginSession(Base):
    __tablename__ = "sessions"
    __table_args__ = {"schema": "core"}
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = owner()
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    user_agent: Mapped[str] = mapped_column(String(300), default="")


class LoginAttempt(Base):
    __tablename__ = "login_attempts"
    __table_args__ = {"schema": "core"}
    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(64), index=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


# ---------------------------------------------------------------- finance
class Account(Base):
    __tablename__ = "accounts"
    __table_args__ = {"schema": "finance"}
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = owner()
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(20), default="checking")  # checking savings investment loan
    currency: Mapped[str] = mapped_column(String(3), default="EUR")
    opening_balance: Mapped[Decimal] = mapped_column(Money, default=Decimal(0))
    opening_date: Mapped[date] = mapped_column(Date)
    archived: Mapped[bool] = mapped_column(default=False)


class Category(Base):
    __tablename__ = "categories"
    __table_args__ = (UniqueConstraint("user_id", "key"), {"schema": "finance"})
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = owner()
    key: Mapped[str] = mapped_column(String(60))
    name_en: Mapped[str] = mapped_column(String(80))
    name_fr: Mapped[str] = mapped_column(String(80))
    kind: Mapped[str] = mapped_column(String(10))  # income expense transfer
    nature: Mapped[str] = mapped_column(String(10), default="variable")  # fixed variable
    essential: Mapped[bool] = mapped_column(default=False)


class CategoryRule(Base):
    """Learned from the person's own corrections: merchant key -> category."""

    __tablename__ = "category_rules"
    __table_args__ = (UniqueConstraint("user_id", "merchant_key"), {"schema": "finance"})
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = owner()
    merchant_key: Mapped[str] = mapped_column(String(160))
    category_id: Mapped[int] = mapped_column(ForeignKey("finance.categories.id", ondelete="CASCADE"))


class ImportBatch(Base):
    __tablename__ = "import_batches"
    __table_args__ = {"schema": "finance"}
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = owner()
    account_id: Mapped[int] = mapped_column(ForeignKey("finance.accounts.id", ondelete="CASCADE"))
    filename: Mapped[str] = mapped_column(String(200))
    content: Mapped[str] = mapped_column(Text)
    mapping: Mapped[dict[str, Any]] = mapped_column(Json, default=dict)
    status: Mapped[str] = mapped_column(String(12), default="preview")  # preview committed
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    row_count: Mapped[int] = mapped_column(default=0)


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (Index("ix_transactions_user_date", "user_id", "date"), {"schema": "finance"})
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = owner()
    account_id: Mapped[int] = mapped_column(ForeignKey("finance.accounts.id", ondelete="CASCADE"), index=True)
    date: Mapped[date] = mapped_column(Date)
    amount: Mapped[Decimal] = mapped_column(Money)  # signed: negative is money out
    currency: Mapped[str] = mapped_column(String(3), default="EUR")
    description: Mapped[str] = mapped_column(String(500), default="")
    merchant: Mapped[str] = mapped_column(String(160), default="")
    merchant_key: Mapped[str] = mapped_column(String(160), default="", index=True)
    category_id: Mapped[int | None] = mapped_column(ForeignKey("finance.categories.id", ondelete="SET NULL"))
    notes: Mapped[str] = mapped_column(Text, default="")
    source: Mapped[str] = mapped_column(String(10), default="manual")  # manual csv
    import_batch_id: Mapped[int | None] = mapped_column(ForeignKey("finance.import_batches.id", ondelete="SET NULL"))
    original: Mapped[dict[str, Any] | None] = mapped_column(Json)  # untouched CSV row
    dedupe_hash: Mapped[str] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


class Goal(Base):
    __tablename__ = "goals"
    __table_args__ = {"schema": "finance"}
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = owner()
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(30), default="savings")
    target_amount: Mapped[Decimal] = mapped_column(Money)
    saved_amount: Mapped[Decimal] = mapped_column(Money, default=Decimal(0))
    monthly_contribution: Mapped[Decimal] = mapped_column(Money, default=Decimal(0))
    target_date: Mapped[date | None] = mapped_column(Date)
    priority: Mapped[int] = mapped_column(default=1)
    status: Mapped[str] = mapped_column(String(12), default="active")  # active done paused
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Subscription(Base):
    __tablename__ = "subscriptions"
    __table_args__ = {"schema": "finance"}
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = owner()
    name: Mapped[str] = mapped_column(String(120))
    provider: Mapped[str] = mapped_column(String(120), default="")
    merchant_key: Mapped[str] = mapped_column(String(160), default="")
    price: Mapped[Decimal] = mapped_column(Money)
    currency: Mapped[str] = mapped_column(String(3), default="EUR")
    cadence: Mapped[str] = mapped_column(String(12), default="monthly")
    category_id: Mapped[int | None] = mapped_column(ForeignKey("finance.categories.id", ondelete="SET NULL"))
    next_payment: Mapped[date | None] = mapped_column(Date)
    renewal_date: Mapped[date | None] = mapped_column(Date)
    cancelled_on: Mapped[date | None] = mapped_column(Date)
    payment_method: Mapped[str] = mapped_column(String(60), default="")
    status: Mapped[str] = mapped_column(String(12), default="active")  # active cancelled dismissed
    last_used: Mapped[date | None] = mapped_column(Date)
    notes: Mapped[str] = mapped_column(Text, default="")


class Scenario(Base):
    """Saved lifestyle simulations and forecast assumption sets."""

    __tablename__ = "scenarios"
    __table_args__ = {"schema": "finance"}
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = owner()
    kind: Mapped[str] = mapped_column(String(20))  # lifestyle forecast salary_target
    name: Mapped[str] = mapped_column(String(120))
    data: Mapped[dict[str, Any]] = mapped_column(Json)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class PriceItem(Base):
    """Prices the person has recorded themselves; reference prices live in app/data."""

    __tablename__ = "price_items"
    __table_args__ = {"schema": "finance"}
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = owner()
    name: Mapped[str] = mapped_column(String(120))
    group: Mapped[str] = mapped_column(String(40), default="consumer")
    price: Mapped[Decimal] = mapped_column(Money)
    unit: Mapped[str] = mapped_column(String(40), default="unit")
    place: Mapped[str] = mapped_column(String(80), default="")
    observed_on: Mapped[date] = mapped_column(Date)


class PendingAction(Base):
    """A change the analyst proposed. Nothing is written until the person confirms it."""

    __tablename__ = "pending_actions"
    __table_args__ = {"schema": "finance"}
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = owner()
    action: Mapped[str] = mapped_column(String(40))
    payload: Mapped[dict[str, Any]] = mapped_column(Json)
    summary: Mapped[str] = mapped_column(String(400))
    status: Mapped[str] = mapped_column(String(12), default="pending")  # pending done rejected
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class ChatMessage(Base):
    """Financial analyst conversation. The intellectual companion has its own table in `intellect`."""

    __tablename__ = "chat_messages"
    __table_args__ = {"schema": "finance"}
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = owner()
    role: Mapped[str] = mapped_column(String(10))
    text: Mapped[str] = mapped_column(Text)
    meta: Mapped[dict[str, Any]] = mapped_column(Json, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class ReportSchedule(Base):
    """A report the person asked to have prepared regularly."""

    __tablename__ = "report_schedules"
    __table_args__ = {"schema": "finance"}
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = owner()
    kind: Mapped[str] = mapped_column(String(20))
    frequency: Mapped[str] = mapped_column(String(10))  # week month quarter year
    options: Mapped[dict[str, Any]] = mapped_column(Json, default=dict)
    active: Mapped[bool] = mapped_column(default=True)
    last_start: Mapped[date | None] = mapped_column(Date)  # start of the period in which it last ran
    error: Mapped[str] = mapped_column(String(200), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class SavedReport(Base):
    """A prepared report, kept as it was on that day. Later corrections to transactions do not change it."""

    __tablename__ = "saved_reports"
    __table_args__ = {"schema": "finance"}
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = owner()
    schedule_id: Mapped[int | None] = mapped_column(ForeignKey("finance.report_schedules.id", ondelete="SET NULL"))
    content: Mapped[dict[str, Any]] = mapped_column(Json)
    opened: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


# ---------------------------------------------------------------- knowledge (shared, external, factual)
class Indicator(Base):
    __tablename__ = "indicators"
    __table_args__ = {"schema": "knowledge"}
    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    status: Mapped[str] = mapped_column(String(12), default="never")  # never ok error
    last_attempt: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_success: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error: Mapped[str] = mapped_column(String(400), default="")


class Observation(Base):
    __tablename__ = "observations"
    __table_args__ = {"schema": "knowledge"}
    indicator_key: Mapped[str] = mapped_column(
        ForeignKey("knowledge.indicators.key", ondelete="CASCADE"), primary_key=True
    )
    period: Mapped[date] = mapped_column(Date, primary_key=True)
    value: Mapped[float]


class Source(Base):
    __tablename__ = "sources"
    __table_args__ = {"schema": "knowledge"}
    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(60), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    url: Mapped[str] = mapped_column(String(500))
    homepage: Mapped[str] = mapped_column(String(300), default="")
    source_type: Mapped[str] = mapped_column(String(30))  # official research journalism ...
    reliability: Mapped[str] = mapped_column(String(20))  # primary high medium
    domains: Mapped[list[str]] = mapped_column(Json, default=list)
    language: Mapped[str] = mapped_column(String(5), default="en")
    country: Mapped[str] = mapped_column(String(5), default="")
    enabled: Mapped[bool] = mapped_column(default=True)
    status: Mapped[str] = mapped_column(String(12), default="never")
    last_attempt: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_success: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error: Mapped[str] = mapped_column(String(400), default="")


class Event(Base):
    """A cluster of articles about the same development."""

    __tablename__ = "events"
    __table_args__ = {"schema": "knowledge"}
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(500))
    domain: Mapped[str] = mapped_column(String(40), index=True)
    topics: Mapped[list[str]] = mapped_column(Json, default=list)
    scope: Mapped[str] = mapped_column(String(20), default="global")
    status: Mapped[str] = mapped_column(String(20), default="developing")
    evidence_quality: Mapped[str] = mapped_column(String(20), default="limited")
    uncertainty: Mapped[str] = mapped_column(String(10), default="high")
    actors: Mapped[list[str]] = mapped_column(Json, default=list)
    significance: Mapped[float] = mapped_column(default=0)
    first_published: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_published: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    report: Mapped[dict[str, Any] | None] = mapped_column(Json)


class Article(Base):
    __tablename__ = "articles"
    __table_args__ = (Index("ix_articles_published", "published_at"), {"schema": "knowledge"})
    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("knowledge.sources.id", ondelete="CASCADE"), index=True)
    event_id: Mapped[int | None] = mapped_column(ForeignKey("knowledge.events.id", ondelete="SET NULL"), index=True)
    url: Mapped[str] = mapped_column(String(1000), unique=True)
    title: Mapped[str] = mapped_column(String(500))
    summary: Mapped[str] = mapped_column(Text, default="")
    author: Mapped[str] = mapped_column(String(200), default="")
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    event_date: Mapped[date | None] = mapped_column(Date)
    domain: Mapped[str] = mapped_column(String(40), default="", index=True)
    topics: Mapped[list[str]] = mapped_column(Json, default=list)
    scope: Mapped[str] = mapped_column(String(20), default="global")
    evidence_type: Mapped[str] = mapped_column(String(30), default="journalism")


class EventRevision(Base):
    """Audit trail: what changed in an event assessment, and when."""

    __tablename__ = "event_revisions"
    __table_args__ = {"schema": "knowledge"}
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("knowledge.events.id", ondelete="CASCADE"), index=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    change: Mapped[dict[str, Any]] = mapped_column(Json)


class NewsState(Base):
    """What one person has read, saved or dismissed."""

    __tablename__ = "news_states"
    __table_args__ = {"schema": "core"}
    user_id: Mapped[int] = mapped_column(ForeignKey("core.users.id", ondelete="CASCADE"), primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("knowledge.events.id", ondelete="CASCADE"), primary_key=True)
    state: Mapped[str] = mapped_column(String(12), default="read")  # read following dismissed
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


# ---------------------------------------------------------------- intellect (private ideas; no link to any finance table)
class IntellectState(Base):
    """Consent and choices. Without consent_at no idea, belief, note or conversation may be stored. Briefing choices do not need it."""

    __tablename__ = "states"
    __table_args__ = {"schema": "intellect"}
    user_id: Mapped[int] = mapped_column(ForeignKey("core.users.id", ondelete="CASCADE"), primary_key=True)
    consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    memory_off: Mapped[list[str]] = mapped_column(Json, default=list)
    briefing: Mapped[dict[str, Any]] = mapped_column(Json, default=dict)  # frequency, domains


class Dialogue(Base):
    """One question of the worldview conversation and everything said about it."""

    __tablename__ = "dialogues"
    __table_args__ = {"schema": "intellect"}
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = owner()
    question_key: Mapped[str] = mapped_column(String(60))
    dimension: Mapped[str] = mapped_column(String(30))
    turns: Mapped[list[dict[str, Any]]] = mapped_column(Json, default=list)
    status: Mapped[str] = mapped_column(String(12), default="open")  # open done skipped
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Position(Base):
    __tablename__ = "positions"
    __table_args__ = {"schema": "intellect"}
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = owner()
    dimension: Mapped[str] = mapped_column(String(30))
    topic: Mapped[str] = mapped_column(String(300))
    statement: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(12), default="tentative")  # confirmed tentative interest hypothetical unresolved
    confidence: Mapped[str] = mapped_column(String(10), default="unstated")  # low medium high unstated
    supporting: Mapped[list[str]] = mapped_column(Json, default=list)
    counter: Mapped[list[str]] = mapped_column(Json, default=list)
    concepts: Mapped[list[str]] = mapped_column(Json, default=list)  # related traditions and ideas
    open_questions: Mapped[list[str]] = mapped_column(Json, default=list)
    knowledge_level: Mapped[str] = mapped_column(String(12), default="exploring")  # exploring familiar studied
    question_key: Mapped[str] = mapped_column(String(60), default="")
    lens: Mapped[str] = mapped_column(String(40), default="")  # the reading the person accepted, if any
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class PositionRevision(Base):
    __tablename__ = "position_revisions"
    __table_args__ = {"schema": "intellect"}
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = owner()
    position_id: Mapped[int] = mapped_column(ForeignKey("intellect.positions.id", ondelete="CASCADE"), index=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    before: Mapped[dict[str, Any]] = mapped_column(Json)
    reason: Mapped[str] = mapped_column(String(500), default="")


class LibraryItem(Base):
    __tablename__ = "library_items"
    __table_args__ = {"schema": "intellect"}
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = owner()
    kind: Mapped[str] = mapped_column(String(20), default="book")
    title: Mapped[str] = mapped_column(String(400))
    authors: Mapped[str] = mapped_column(String(300), default="")
    year: Mapped[int | None]
    url: Mapped[str] = mapped_column(String(1000), default="")
    identifier: Mapped[str] = mapped_column(String(120), default="")
    verified_by: Mapped[str] = mapped_column(String(80), default="")  # empty: typed by the person, not checked
    catalogue_key: Mapped[str] = mapped_column(String(40), default="")
    status: Mapped[str] = mapped_column(String(12), default="want")  # want reading done abandoned
    lists: Mapped[list[str]] = mapped_column(Json, default=list)
    page: Mapped[int] = mapped_column(default=0)
    pages: Mapped[int | None]
    concepts: Mapped[list[str]] = mapped_column(Json, default=list)
    author_argument: Mapped[str] = mapped_column(Text, default="")
    interpretation: Mapped[str] = mapped_column(Text, default="")
    context: Mapped[str] = mapped_column(Text, default="")
    reflection: Mapped[str] = mapped_column(Text, default="")
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    finished_on: Mapped[date | None] = mapped_column(Date)


class Note(Base):
    __tablename__ = "notes"
    __table_args__ = {"schema": "intellect"}
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = owner()
    item_id: Mapped[int | None] = mapped_column(ForeignKey("intellect.library_items.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(12), default="note")  # note quote question reflection
    text: Mapped[str] = mapped_column(Text)
    chapter: Mapped[str] = mapped_column(String(200), default="")
    page: Mapped[str] = mapped_column(String(30), default="")
    concepts: Mapped[list[str]] = mapped_column(Json, default=list)
    resolved: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Attempt(Base):
    """An answer to a reasoning exercise."""

    __tablename__ = "attempts"
    __table_args__ = {"schema": "intellect"}
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = owner()
    exercise: Mapped[str] = mapped_column(String(40))
    answer: Mapped[dict[str, Any]] = mapped_column(Json, default=dict)
    understood: Mapped[str] = mapped_column(String(10), default="")  # yes partly no, as judged by the person or the key
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class ConceptState(Base):
    __tablename__ = "concept_states"
    __table_args__ = {"schema": "intellect"}
    user_id: Mapped[int] = mapped_column(ForeignKey("core.users.id", ondelete="CASCADE"), primary_key=True)
    concept: Mapped[str] = mapped_column(String(60), primary_key=True)
    views: Mapped[int] = mapped_column(default=0)
    understood: Mapped[bool] = mapped_column(default=False)
    last_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class GraphLink(Base):
    """A link the person drew. Nodes are written 'concept:kant', 'note:12', 'item:3', 'position:4' or 'event:9'."""

    __tablename__ = "graph_links"
    __table_args__ = {"schema": "intellect"}
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = owner()
    a: Mapped[str] = mapped_column(String(80))
    b: Mapped[str] = mapped_column(String(80))
    relation: Mapped[str] = mapped_column(String(20))
    explanation: Mapped[str] = mapped_column(String(600), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class MemoryItem(Base):
    __tablename__ = "memory_items"
    __table_args__ = {"schema": "intellect"}
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = owner()
    category: Mapped[str] = mapped_column(String(20))  # interests formats ambitions learning other
    basis: Mapped[str] = mapped_column(String(10), default="stated")  # stated corrected
    text: Mapped[str] = mapped_column(String(600))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class HiddenInference(Base):
    """An inferred interest the person removed. Kept so that it is not inferred again."""

    __tablename__ = "hidden_inferences"
    __table_args__ = {"schema": "intellect"}
    user_id: Mapped[int] = mapped_column(ForeignKey("core.users.id", ondelete="CASCADE"), primary_key=True)
    key: Mapped[str] = mapped_column(String(80), primary_key=True)


class Briefing(Base):
    __tablename__ = "briefings"
    __table_args__ = {"schema": "intellect"}
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = owner()
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    since: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    content: Mapped[dict[str, Any]] = mapped_column(Json)


class CompanionMessage(Base):
    __tablename__ = "companion_messages"
    __table_args__ = {"schema": "intellect"}
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = owner()
    mode: Mapped[str] = mapped_column(String(10), default="explore")  # explore challenge
    role: Mapped[str] = mapped_column(String(10))
    text: Mapped[str] = mapped_column(Text)
    meta: Mapped[dict[str, Any]] = mapped_column(Json, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
