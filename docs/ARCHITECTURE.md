# Architecture

```
browser ── web (Next.js, :3000) ──/api──> api (FastAPI) ── PostgreSQL
                                              │                 │
                                   AI provider (opt-in)      worker ── public feeds and statistics
```

The browser only talks to the website's own origin. The API, worker and database are not published.

## Backend

- `routers/` validate input, check the session and shape responses. They hold no financial logic.
- `services/` hold the calculations. `Ledger` loads one user's transactions and is the only source for averages, balances and category totals, so every section agrees.
- `data/*.json` hold rates, prices, sources and indicators, each with a date and a link. French payroll and tax rules are data: updating a year means editing `fr_payroll.json`.
- `common.fig()` wraps each calculated number with its kind and its formula. The interface shows them under the number.

### Choices worth knowing

| Choice | Reason |
| --- | --- |
| APScheduler in a worker process instead of Celery and Redis | Two light periodic jobs on one machine. A PostgreSQL advisory lock stops two workers from running the same job. Move to a queue when jobs become per-user or long. |
| Pandas and NumPy only where they help | NumPy runs the forecast resampling. Plain Python over a few thousand rows is fast enough and easier to audit for the rest. |
| Rules, not a model, for news relevance and impact | The result can be explained factor by factor and works without any paid service. |
| Medians for forecasts, averages for current figures | One unusual month should not bend a multi-year projection. |
| Uncertainty band from resampling the person's own months | It needs no assumption about the shape of the distribution. It cannot represent events absent from the history, and the interface says so. |

## Data origins

| Data | Origin | Cadence |
| --- | --- | --- |
| Inflation, unemployment, GDP, house prices, price levels | Eurostat API | monthly to annual |
| Policy rates, exchange rates | ECB data API | on decision, daily |
| World GDP | World Bank API | annual |
| News | 31 public RSS or Atom feeds in `data/sources.json` | fetched hourly |
| Rents | ANIL, local rent observatories | annual |
| Payroll, tax, minimum wage | Service-Public and the sources listed in `fr_payroll.json` | when rules change |

Not integrated: Banque de France (its API needs a registered key), OECD and IMF (no series here that Eurostat, the ECB or the World Bank do not already cover). Feeds can be added from the interface.

If a source fails, the last stored value stays with its date and the failure is shown. Nothing is filled in.

## Security

- Passwords are hashed with Argon2id. Session tokens are random, stored only as hashes, and sent in an `HttpOnly`, `SameSite=Lax` cookie that is `Secure` in production. Changing a password closes other sessions. Eight failed sign-ins in 15 minutes lock that address for the rest of the window.
- Changes need a custom header and an allowed `Origin`, which blocks cross-site requests.
- Every query filters on the session's user. Tests try to read another user's objects on each route.
- SQL goes through SQLAlchemy parameters. React escapes output, and news text is stripped of markup when stored.
- Feed addresses added by a user must be public web addresses on standard ports. Private, loopback and link-local targets are refused, on redirects too.
- Feeds and their on or off state are shared by everyone on the same server. The application is meant for one person or a household, not for strangers.
- Exported cells that could run as spreadsheet formulas are neutralised.
- A content security policy limits scripts, styles, fonts and connections to this origin.

### AI

`services/llm.py` is the only place that contacts a provider. It runs only when a key is configured and the user has turned it on. The model receives the question and the results of the calculation tools it calls. Searching individual transactions is a separate permission. No tool can write: a suggested change is stored as a pending action and applied only when the person confirms it. News text is marked as untrusted in the instructions.

### Bank connections

None are included. A future connection must go through a provider licensed for account information under PSD2, using its redirect flow, so credentials are typed on the bank's page and never reach this application. It would add an adapter that produces the same rows as the CSV importer, so mapping, duplicate detection and preview stay the same.

### Backups

`scripts/backup.sh` writes an AES-256 encrypted dump. Keep copies on another machine and rehearse `scripts/restore.sh`.
