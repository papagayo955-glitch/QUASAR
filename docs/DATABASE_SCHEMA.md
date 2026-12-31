# Database schema

Generated from `backend/app/models.py` by `scripts/gen_docs.py`. PostgreSQL 16, migrations in `backend/migrations`.

## core

Accounts, sessions and sign-in throttling.

### core.login_attempts

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| key | varchar(64) | required |
| at | datetime | required |

### core.users

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| email | varchar(254) | required |
| password_hash | varchar(300) | required |
| name | varchar(120) | required |
| created_at | datetime | required |
| settings | json | required |
| profile | json | required |

### core.news_states

| Column | Type | Notes |
| --- | --- | --- |
| user_id | integer | primary key, references core.users.id, on delete cascade |
| event_id | integer | primary key, references knowledge.events.id, on delete cascade |
| state | varchar(12) | required |
| at | datetime | required |

### core.sessions

| Column | Type | Notes |
| --- | --- | --- |
| token_hash | varchar(64) | primary key |
| user_id | integer | required, references core.users.id, on delete cascade |
| created_at | datetime | required |
| expires_at | datetime | required |
| user_agent | varchar(300) | required |

## finance

Everything about the person's money. Every row belongs to one user and is deleted with them.

### finance.accounts

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| user_id | integer | required, references core.users.id, on delete cascade |
| name | varchar(120) | required |
| kind | varchar(20) | required |
| currency | varchar(3) | required |
| opening_balance | numeric(14, 2) | required |
| opening_date | date | required |
| archived | boolean | required |

### finance.categories

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| user_id | integer | required, references core.users.id, on delete cascade |
| key | varchar(60) | required |
| name_en | varchar(80) | required |
| name_fr | varchar(80) | required |
| kind | varchar(10) | required |
| nature | varchar(10) | required |
| essential | boolean | required |

### finance.chat_messages

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| user_id | integer | required, references core.users.id, on delete cascade |
| role | varchar(10) | required |
| text | text | required |
| meta | json | required |
| created_at | datetime | required |

### finance.goals

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| user_id | integer | required, references core.users.id, on delete cascade |
| name | varchar(120) | required |
| kind | varchar(30) | required |
| target_amount | numeric(14, 2) | required |
| saved_amount | numeric(14, 2) | required |
| monthly_contribution | numeric(14, 2) | required |
| target_date | date |  |
| priority | integer | required |
| status | varchar(12) | required |
| created_at | datetime | required |

### finance.pending_actions

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| user_id | integer | required, references core.users.id, on delete cascade |
| action | varchar(40) | required |
| payload | json | required |
| summary | varchar(400) | required |
| status | varchar(12) | required |
| created_at | datetime | required |

### finance.price_items

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| user_id | integer | required, references core.users.id, on delete cascade |
| name | varchar(120) | required |
| group | varchar(40) | required |
| price | numeric(14, 2) | required |
| unit | varchar(40) | required |
| place | varchar(80) | required |
| observed_on | date | required |

### finance.report_schedules

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| user_id | integer | required, references core.users.id, on delete cascade |
| kind | varchar(20) | required |
| frequency | varchar(10) | required |
| options | json | required |
| active | boolean | required |
| last_start | date |  |
| error | varchar(200) | required |
| created_at | datetime | required |

### finance.scenarios

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| user_id | integer | required, references core.users.id, on delete cascade |
| kind | varchar(20) | required |
| name | varchar(120) | required |
| data | json | required |
| created_at | datetime | required |

### finance.category_rules

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| user_id | integer | required, references core.users.id, on delete cascade |
| merchant_key | varchar(160) | required |
| category_id | integer | required, references finance.categories.id, on delete cascade |

### finance.import_batches

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| user_id | integer | required, references core.users.id, on delete cascade |
| account_id | integer | required, references finance.accounts.id, on delete cascade |
| filename | varchar(200) | required |
| content | text | required |
| mapping | json | required |
| status | varchar(12) | required |
| created_at | datetime | required |
| row_count | integer | required |

### finance.saved_reports

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| user_id | integer | required, references core.users.id, on delete cascade |
| schedule_id | integer | references finance.report_schedules.id, on delete set null |
| content | json | required |
| opened | boolean | required |
| created_at | datetime | required |

### finance.subscriptions

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| user_id | integer | required, references core.users.id, on delete cascade |
| name | varchar(120) | required |
| provider | varchar(120) | required |
| merchant_key | varchar(160) | required |
| price | numeric(14, 2) | required |
| currency | varchar(3) | required |
| cadence | varchar(12) | required |
| category_id | integer | references finance.categories.id, on delete set null |
| next_payment | date |  |
| renewal_date | date |  |
| cancelled_on | date |  |
| payment_method | varchar(60) | required |
| status | varchar(12) | required |
| last_used | date |  |
| notes | text | required |

### finance.transactions

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| user_id | integer | required, references core.users.id, on delete cascade |
| account_id | integer | required, references finance.accounts.id, on delete cascade |
| date | date | required |
| amount | numeric(14, 2) | required |
| currency | varchar(3) | required |
| description | varchar(500) | required |
| merchant | varchar(160) | required |
| merchant_key | varchar(160) | required |
| category_id | integer | references finance.categories.id, on delete set null |
| notes | text | required |
| source | varchar(10) | required |
| import_batch_id | integer | references finance.import_batches.id, on delete set null |
| original | json |  |
| dedupe_hash | varchar(64) | required |
| created_at | datetime | required |
| updated_at | datetime | required |

## knowledge

Public information: sources, articles, events, indicators. Holds nothing personal except follow and dismiss marks.

### knowledge.events

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| title | varchar(500) | required |
| domain | varchar(40) | required |
| topics | json | required |
| scope | varchar(20) | required |
| status | varchar(20) | required |
| evidence_quality | varchar(20) | required |
| uncertainty | varchar(10) | required |
| actors | json | required |
| significance | double | required |
| first_published | datetime | required |
| last_published | datetime | required |
| report | json |  |

### knowledge.indicators

| Column | Type | Notes |
| --- | --- | --- |
| key | varchar(60) | primary key |
| status | varchar(12) | required |
| last_attempt | datetime |  |
| last_success | datetime |  |
| error | varchar(400) | required |

### knowledge.sources

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| key | varchar(60) | required |
| name | varchar(120) | required |
| url | varchar(500) | required |
| homepage | varchar(300) | required |
| source_type | varchar(30) | required |
| reliability | varchar(20) | required |
| domains | json | required |
| language | varchar(5) | required |
| country | varchar(5) | required |
| enabled | boolean | required |
| status | varchar(12) | required |
| last_attempt | datetime |  |
| last_success | datetime |  |
| error | varchar(400) | required |

### knowledge.articles

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| source_id | integer | required, references knowledge.sources.id, on delete cascade |
| event_id | integer | references knowledge.events.id, on delete set null |
| url | varchar(1000) | required |
| title | varchar(500) | required |
| summary | text | required |
| author | varchar(200) | required |
| published_at | datetime | required |
| fetched_at | datetime | required |
| event_date | date |  |
| domain | varchar(40) | required |
| topics | json | required |
| scope | varchar(20) | required |
| evidence_type | varchar(30) | required |

### knowledge.event_revisions

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| event_id | integer | required, references knowledge.events.id, on delete cascade |
| at | datetime | required |
| change | json | required |

### knowledge.observations

| Column | Type | Notes |
| --- | --- | --- |
| indicator_key | varchar(60) | primary key, references knowledge.indicators.key, on delete cascade |
| period | date | primary key |
| value | double | required |

## intellect

Worldview, notes, reading, memory and companion conversations. No foreign key leads from here to the finance schema.

### intellect.attempts

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| user_id | integer | required, references core.users.id, on delete cascade |
| exercise | varchar(40) | required |
| answer | json | required |
| understood | varchar(10) | required |
| at | datetime | required |

### intellect.briefings

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| user_id | integer | required, references core.users.id, on delete cascade |
| created_at | datetime | required |
| since | datetime | required |
| content | json | required |

### intellect.companion_messages

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| user_id | integer | required, references core.users.id, on delete cascade |
| mode | varchar(10) | required |
| role | varchar(10) | required |
| text | text | required |
| meta | json | required |
| created_at | datetime | required |

### intellect.concept_states

| Column | Type | Notes |
| --- | --- | --- |
| user_id | integer | primary key, references core.users.id, on delete cascade |
| concept | varchar(60) | primary key |
| views | integer | required |
| understood | boolean | required |
| last_at | datetime | required |

### intellect.dialogues

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| user_id | integer | required, references core.users.id, on delete cascade |
| question_key | varchar(60) | required |
| dimension | varchar(30) | required |
| turns | json | required |
| status | varchar(12) | required |
| created_at | datetime | required |

### intellect.graph_links

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| user_id | integer | required, references core.users.id, on delete cascade |
| a | varchar(80) | required |
| b | varchar(80) | required |
| relation | varchar(20) | required |
| explanation | varchar(600) | required |
| created_at | datetime | required |

### intellect.hidden_inferences

| Column | Type | Notes |
| --- | --- | --- |
| user_id | integer | primary key, references core.users.id, on delete cascade |
| key | varchar(80) | primary key |

### intellect.library_items

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| user_id | integer | required, references core.users.id, on delete cascade |
| kind | varchar(20) | required |
| title | varchar(400) | required |
| authors | varchar(300) | required |
| year | integer |  |
| url | varchar(1000) | required |
| identifier | varchar(120) | required |
| verified_by | varchar(80) | required |
| catalogue_key | varchar(40) | required |
| status | varchar(12) | required |
| lists | json | required |
| page | integer | required |
| pages | integer |  |
| concepts | json | required |
| author_argument | text | required |
| interpretation | text | required |
| context | text | required |
| reflection | text | required |
| added_at | datetime | required |
| finished_on | date |  |

### intellect.memory_items

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| user_id | integer | required, references core.users.id, on delete cascade |
| category | varchar(20) | required |
| basis | varchar(10) | required |
| text | varchar(600) | required |
| created_at | datetime | required |

### intellect.positions

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| user_id | integer | required, references core.users.id, on delete cascade |
| dimension | varchar(30) | required |
| topic | varchar(300) | required |
| statement | text | required |
| status | varchar(12) | required |
| confidence | varchar(10) | required |
| supporting | json | required |
| counter | json | required |
| concepts | json | required |
| open_questions | json | required |
| knowledge_level | varchar(12) | required |
| question_key | varchar(60) | required |
| lens | varchar(40) | required |
| created_at | datetime | required |
| updated_at | datetime | required |

### intellect.states

| Column | Type | Notes |
| --- | --- | --- |
| user_id | integer | primary key, references core.users.id, on delete cascade |
| consent_at | datetime |  |
| memory_off | json | required |
| briefing | json | required |

### intellect.notes

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| user_id | integer | required, references core.users.id, on delete cascade |
| item_id | integer | references intellect.library_items.id, on delete cascade |
| kind | varchar(12) | required |
| text | text | required |
| chapter | varchar(200) | required |
| page | varchar(30) | required |
| concepts | json | required |
| resolved | boolean | required |
| created_at | datetime | required |

### intellect.position_revisions

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| user_id | integer | required, references core.users.id, on delete cascade |
| position_id | integer | required, references intellect.positions.id, on delete cascade |
| at | datetime | required |
| before | json | required |
| reason | varchar(500) | required |
