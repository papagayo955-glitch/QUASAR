# Quasar

A personal finance and knowledge application you run yourself. One half shows where your money goes, projects where it is heading, works out what salary a chosen life requires, and explains which economic news touches your budget. The other half follows world events, helps you work out what you think, and keeps your reading and ideas connected.

Interface in English and French, amounts in euros and European number formats.

## What it does

| Section | What you can do |
| --- | --- |
| Overview | Balance, income, spending, savings rate and runway by day, week, month, quarter or year, with findings you can trace to the transactions behind them |
| Transactions | Add, edit, search; import bank CSV files with column mapping, duplicate detection, category suggestions, preview and undo |
| Financial planning | Three scenarios with editable assumptions, an uncertainty band from your own history, decisions, emergency fund |
| Salary and purchasing power | French gross to net before and after income tax, salary needed for a chosen life, salary comparison, sourced prices, cities, countries |
| Lifestyle simulator | Sliders for a move, a car, a trip or a purchase, with several affordability checks and side-by-side comparison |
| Economic intelligence | News from public feeds ranked by how much it touches your budget, official indicators, what-if calculations |
| Goals, subscriptions, reports | Goal conflicts, price rises and unused subscriptions, ten report types in PDF, Excel and CSV |
| Analyst | Answers questions with the application's own calculations, with or without an AI model |
| Intelligence, observatory | Events in twenty fields plus your own, with status, evidence, report, timeline, sourced links between fields and a daily or weekly briefing |
| Worldview | One question at a time in your own words; a position is recorded only when you save it |
| Library, learning | Books and papers with chapter notes and page references, checked reading suggestions that include opposing views, reasoning exercises |
| Knowledge map | Thinkers, ideas and events with sourced relations, joined to your own notes |
| Companion | A discussion partner for exploring ideas, or an opponent who tests them, with or without an AI model |

Every calculated number carries its origin: recorded, assumption, estimate or projection. Select an underlined number to see how it was obtained.

## Run it

You need Docker.

```sh
cp .env.example .env        # then set POSTGRES_PASSWORD
docker compose up -d --build
```

Open <http://localhost:3000> and create your account. Then set `FI_ALLOW_REGISTRATION=false` in `.env` and run `docker compose up -d` again so nobody else can register.

The site is published on this machine only. To reach it from elsewhere, put an HTTPS reverse proxy in front of it, set `FI_ENVIRONMENT=production` and set `FI_ALLOWED_ORIGINS` to its public address.

### Optional: AI answers

Without a key, the analyst recognises a fixed set of questions and answers from calculations. To have a model write the answers, set `FI_AI_API_KEY` in `.env`, restart, then turn it on in Settings. The provider charges for use. The default model, `claude-opus-5-6`, requires the provider to keep requests for 30 days; choose another with `FI_AI_MODEL` if that does not suit you. Nothing is sent until you turn it on, and individual transactions need a second, separate permission. The parts that hold your ideas have their own switch.

### Backups

```sh
export BACKUP_PASSPHRASE='…'   # keep it somewhere safe: without it a backup is unreadable
scripts/backup.sh
scripts/restore.sh backups/quasar-….dump.enc
```

## Develop

You need Python 3.13 with [uv](https://docs.astral.sh/uv/), Node 22 and PostgreSQL 16.

```sh
cd backend
echo 'FI_DATABASE_URL=postgresql+psycopg://USER:PASSWORD@localhost:5432/fi' > .env
uv sync && uv run alembic upgrade head
uv run uvicorn app.main:app --reload          # API on :8000
uv run python -m app.worker                   # hourly news, indicators twice a day
uv run python -m app.demo you@example.com 'a password'   # optional invented sample data

cd ../frontend
npm install && npm run dev                    # site on :3000
```

### Tests

```sh
cd backend  && FI_TEST_DATABASE_URL=postgresql+psycopg://…/fi_test uv run pytest && uv run ruff check .
cd frontend && npm run typecheck && npm test
cd frontend && API_URL=http://localhost:8100 npm run build && E2E_DATABASE_URL=postgresql+psycopg://…/fi_e2e npm run e2e
```

`scripts/samples` holds small CSV files to try the import with.

## Documentation

[Plan](docs/PROJECT_PLAN.md), [tasks and verification status](docs/TASKS.md), [architecture and security](docs/ARCHITECTURE.md), [database](docs/DATABASE_SCHEMA.md), [API](docs/API_DOCUMENTATION.md), [changelog](docs/CHANGELOG.md).

This software supports decisions. It is not regulated financial advice, and its projections are not guarantees.
