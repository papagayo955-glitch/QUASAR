# API

Generated from the running application by `scripts/gen_docs.py`. In development, interactive documentation is at `/api/docs`.

All routes except `/api/health` and `/api/auth/*` need a session cookie. Every request that changes something must send the header `X-Requested-With: fi` from an allowed origin. Errors are `{"detail": "…"}`.

Calculated amounts are objects: `{value, kind, how, unit}`. `kind` is `recorded`, `assumption`, `estimate` or `projection`, and `how` states the calculation.

## health

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/health` | Health |  |  |

## auth

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/auth/config` | Auth Config |  |  |
| POST | `/api/auth/register` | Register |  | Registration |
| POST | `/api/auth/login` | Login |  | Credentials |
| POST | `/api/auth/logout` | Logout |  |  |

## me

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/me` | Me |  |  |
| PATCH | `/api/me` | Update Me |  | SettingsIn |
| POST | `/api/me/password` | Change Password |  | PasswordIn |
| GET | `/api/me/export` | Export |  |  |
| POST | `/api/me/delete` | Delete Account |  | DeleteIn |

## accounts

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/accounts` | Accounts |  |  |
| POST | `/api/accounts` | Add Account |  | AccountIn |
| PUT | `/api/accounts/{id_}` | Edit Account |  | AccountIn |
| DELETE | `/api/accounts/{id_}` | Remove Account |  |  |
| POST | `/api/accounts/{id_}/reconcile` | Set the opening balance so that today's calculated balance equals what the bank shows. |  | RealBalance |

## categories

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/categories` | Categories |  |  |
| POST | `/api/categories` | Add Category |  | CategoryIn |
| PATCH | `/api/categories/{id_}` | Edit Category |  | CategoryIn |

## transactions

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/transactions` | Transactions | q, category_id, account_id, start, end, direction, ids, page, size |  |
| POST | `/api/transactions` | Add Transaction |  | TransactionIn |
| PUT | `/api/transactions/{id_}` | Edit Transaction |  | TransactionIn |
| DELETE | `/api/transactions/{id_}` | Delete Transaction |  |  |

## imports

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/imports` | Imports |  |  |
| POST | `/api/imports` | Upload |  | Body_upload_api_imports_post |
| POST | `/api/imports/{id_}/preview` | Remap |  | Mapping |
| POST | `/api/imports/{id_}/commit` | Commit |  | Commit |
| DELETE | `/api/imports/{id_}` | Undo: removes the batch and every transaction it created. Also used to cancel a preview. |  |  |

## goals

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/goals` | Goals | extra |  |
| POST | `/api/goals` | Add Goal |  | GoalIn |
| PUT | `/api/goals/{id_}` | Edit Goal |  | GoalIn |
| DELETE | `/api/goals/{id_}` | Delete Goal |  |  |

## subscriptions

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/subscriptions` | Subscriptions |  |  |
| POST | `/api/subscriptions` | Add Subscription |  | SubscriptionIn |
| PUT | `/api/subscriptions/{id_}` | Edit Subscription |  | SubscriptionIn |
| DELETE | `/api/subscriptions/{id_}` | Delete Subscription |  |  |

## overview

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/overview` | Get Overview | granularity, anchor |  |

## patterns

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/patterns` | Patterns |  |  |

## reports

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| POST | `/api/reports/preview` | Report Preview |  | ReportIn |
| POST | `/api/reports/{fmt}` | Report File |  | ReportIn |

## report-schedules

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/report-schedules` | Schedules |  |  |
| POST | `/api/report-schedules` | The report for the last complete period is prepared at once, so its content can be checked straight away. |  | ScheduleIn |
| PATCH | `/api/report-schedules/{id_}` | Pause | active |  |
| DELETE | `/api/report-schedules/{id_}` | Reports already prepared stay. |  |  |

## saved-reports

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/saved-reports/{id_}` | Saved Report |  |  |
| DELETE | `/api/saved-reports/{id_}` | Remove Saved |  |  |
| GET | `/api/saved-reports/{id_}/{fmt}` | Saved File |  |  |

## analyst

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/analyst` | Conversation |  |  |
| POST | `/api/analyst` | Ask |  | Question |
| DELETE | `/api/analyst` | Clear |  |  |
| POST | `/api/analyst/actions/{id_}/{decision}` | Decide |  |  |

## forecast

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| POST | `/api/forecast` | Forecast |  | ForecastIn |

## salary

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/salary/parameters` | Salary Parameters |  |  |
| POST | `/api/salary/calculate` | Salary Calculate |  | SalaryCalc |
| POST | `/api/salary/gross-for-net` | Salary Gross |  | NetTarget |
| POST | `/api/salary/target` | Salary Target |  | LifeTarget |
| POST | `/api/salary/compare` | Salary Compare |  | CompareIn |

## prices

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/prices` | Prices |  |  |
| POST | `/api/prices` | Add Price |  | PriceIn |
| DELETE | `/api/prices/{id_}` | Delete Price |  |  |

## purchasing-power

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| POST | `/api/purchasing-power` | Purchasing Power |  | PowerIn |

## compare

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| POST | `/api/compare/cities` | Compare Cities |  | CitiesIn |
| POST | `/api/compare/countries` | Compare Countries |  | CountriesIn |

## simulate

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| POST | `/api/simulate` | Run Simulation |  | Simulation |

## scenarios

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/scenarios` | Scenarios | kind |  |
| POST | `/api/scenarios` | Save Scenario |  | ScenarioIn |
| DELETE | `/api/scenarios/{id_}` | Delete Scenario |  |  |

## indicators

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/indicators` | Get Indicators |  |  |
| POST | `/api/indicators/refresh` | Refresh Indicators |  |  |

## economy

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/economy/news` | Economic News | days, level, topic, limit |  |
| POST | `/api/economy/scenario` | What If |  | WhatIf |

## news

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| POST | `/api/news/refresh` | Refresh News |  |  |

## events

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| PUT | `/api/events/{id_}/state` | Set State |  | StateIn |

## domains

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/domains` | Domains |  |  |

## sources

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/sources` | Sources |  |  |
| POST | `/api/sources` | Add Source |  | SourceIn |
| PATCH | `/api/sources/{id_}` | Edit Source |  | SourceEdit |

## intellect

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/intellect` | State |  |  |
| POST | `/api/intellect/consent` | Consent |  |  |
| POST | `/api/intellect/delete` | Erases the whole intellect schema for this person, consent included. Finances are untouched. |  | DeleteAll |
| GET | `/api/intellect/export` | Export |  |  |

## memory

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/memory` | Memory |  |  |
| POST | `/api/memory` | Add Memory |  | MemoryIn |
| PUT | `/api/memory/{id_}` | Edit Memory |  | MemoryIn |
| DELETE | `/api/memory/{id_}` | Delete Memory |  |  |

## memory-inferred

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| PUT | `/api/memory-inferred` | Hide Interest |  | HideIn |

## memory-switch

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| PUT | `/api/memory-switch` | Switch |  | SwitchIn |

## worldview

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/worldview` | Overview |  |  |
| POST | `/api/worldview/next` | Opens a question. An unanswered open one is dropped; an answered one is kept as done. |  | NextIn |
| POST | `/api/worldview/{id_}/answer` | Answer |  | AnswerIn |
| POST | `/api/worldview/{id_}/close` | Close |  |  |
| DELETE | `/api/worldview/{id_}` | Delete Dialogue |  |  |

## positions

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/positions` | Positions |  |  |
| POST | `/api/positions` | Add Position |  | PositionIn |
| PUT | `/api/positions/{id_}` | Edit Position |  | PositionIn |
| DELETE | `/api/positions/{id_}` | Delete Position |  |  |

## library

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/library` | Library |  |  |
| POST | `/api/library` | Add Item |  | AddIn |
| PUT | `/api/library/{id_}` | Edit Item |  | ItemIn |
| DELETE | `/api/library/{id_}` | Delete Item |  |  |
| GET | `/api/library/lookup` | Find | q |  |

## notes

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| POST | `/api/notes` | Add Note |  | NoteIn |
| PUT | `/api/notes/{id_}` | Edit Note |  | NoteIn |
| DELETE | `/api/notes/{id_}` | Delete Note |  |  |

## learning

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/learning` | Learning | kind |  |
| GET | `/api/learning/pathway/{concept}` | Pathway |  |  |

## exercises

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/exercises` | Exercises |  |  |
| GET | `/api/exercises/{key}/hint/{n}` | Hint |  |  |
| POST | `/api/exercises/{key}` | Records the attempt first. The analysis comes back only with it. |  | AttemptIn |

## attempts

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| PUT | `/api/attempts/{id_}` | Self Check |  | SelfCheck |

## graph

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/graph` | Graph | center, depth |  |
| POST | `/api/graph/links` | Add Link |  | LinkIn |
| DELETE | `/api/graph/links/{id_}` | Delete Link |  |  |

## concepts

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/concepts/{key}` | Concept |  |  |
| PUT | `/api/concepts/{key}` | Mark |  | Understood |

## search

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/search` | Search | q |  |

## companion

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/companion` | Talk |  |  |
| POST | `/api/companion` | Say |  | Say |
| DELETE | `/api/companion` | Forget |  |  |

## observatory

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/observatory` | Events | period, start, end, domain, status, scope, following, q, sort, limit |  |
| GET | `/api/observatory/timeline` | The most significant events of each day, with the number left out. | period, start, end, domain, per_day |  |
| GET | `/api/observatory/connections` | Connections | period |  |
| GET | `/api/observatory/fields` | Fields |  |  |
| POST | `/api/observatory/fields` | Add Field |  | OwnField |
| PUT | `/api/observatory/fields/{key}` | Removes a field from this person's observatory, or puts it back. Their own fields are deleted. | removed |  |
| GET | `/api/observatory/{id_}` | Event Report |  |  |
| POST | `/api/observatory/{id_}/analyse` | Ai Report |  |  |

## briefing

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/briefing` | Briefing | id |  |
| PUT | `/api/briefing` | Set Prefs |  | BriefingPrefs |
| POST | `/api/briefing` | Rebuild |  |  |

## intelligence

| Method | Path | Purpose | Query | Body |
| --- | --- | --- | --- | --- |
| GET | `/api/intelligence` | Home | view_ |  |

## Request bodies

**AccountIn**: `name`, `kind`?, `currency`?, `opening_balance`?, `opening_date`, `archived`?

**AddIn**: `kind`?, `title`?, `authors`?, `year`?, `url`?, `status`?, `lists`?, `page`?, `pages`?, `concepts`?, `author_argument`?, `interpretation`?, `context`?, `reflection`?, `finished_on`?, `catalogue_key`?, `identifier`?, `verified_by`?

**AnswerIn**: `text`

**Assumptions**: `income_growth`?, `expense_growth`?, `variable_factor`?, `unexpected_monthly`?, `savings_yield`?

**AttemptIn**: `answer`?, `premises`?, `conclusion`?, `weak`?

**BriefingPrefs**: `frequency`?, `domains`?

**CategoryIn**: `name`?, `kind`?, `nature`?, `essential`?

**Change**: `category`?, `label`?, `monthly`?, `replaces`?

**CitiesIn**: `a`, `b`, `surface`?, `other_monthly`?, `net_salary`?

**Commit**: `skip`?, `include_duplicates`?, `categories`?

**CompareIn**: `a`, `b`, `goal_amount`?, `spend_share`?, `expenses`?, `salary`?

**CountriesIn**: `a`, `b`, `amount`

**Credentials**: `email`, `password`

**Decision**: `label`, `month`?, `monthly`?, `one_off`?

**DeleteAll**: `confirm`

**DeleteIn**: `password`

**ForecastIn**: `months`?, `overrides`?, `decisions`?, `emergency_months`?

**GoalIn**: `name`, `kind`?, `target_amount`, `saved_amount`?, `monthly_contribution`?, `target_date`?, `priority`?, `status`?

**HideIn**: `concept`, `hidden`

**ItemIn**: `kind`?, `title`, `authors`?, `year`?, `url`?, `status`?, `lists`?, `page`?, `pages`?, `concepts`?, `author_argument`?, `interpretation`?, `context`?, `reflection`?, `finished_on`?

**LifeTarget**: `lines`, `buffer_pct`?, `current_net`?, `salary`?

**LinkIn**: `a`, `b`, `explanation`?

**Mapping**: `date`?, `description`?, `amount`?, `debit`?, `credit`?, `type`?, `merchant`?, `currency`?, `date_order`?, `invert`?

**MemoryIn**: `category`, `text`

**NetTarget**: `status`?, `gross_monthly`?, `months`?, `bonus_annual`?, `monthly_hours`?, `health_plan_monthly`?, `civil_bonus_share`?, `withholding_rate`?, `parts`?, `couple`?, `other_taxable_annual`?, `target_net_monthly`, `after_tax`?

**NextIn**: `dimension`?, `question`?

**NoteIn**: `item_id`?, `kind`?, `text`, `chapter`?, `page`?, `concepts`?, `resolved`?

**OwnField**: `name`, `words`

**PasswordIn**: `current`, `new`

**PositionIn**: `dimension`, `topic`, `statement`, `status`?, `confidence`?, `supporting`?, `counter`?, `concepts`?, `open_questions`?, `knowledge_level`?, `question_key`?, `lens`?, `reason`?

**PowerIn**: `amount`, `place`?, `inflation`?, `years`?, `surface`?

**PriceIn**: `name`, `group`?, `price`, `unit`?, `place`?, `observed_on`

**ProfileIn**: `country`?, `city`?, `currency`?, `housing`?, `employment`?, `contract`?, `currencies`?, `salary`?

**Question**: `text`

**RealBalance**: `balance`

**Registration**: `email`, `password`, `name`?, `language`?

**ReportIn**: `kind`, `anchor`?, `options`?

**SalaryCalc**: `status`?, `gross_monthly`?, `months`?, `bonus_annual`?, `monthly_hours`?, `health_plan_monthly`?, `civil_bonus_share`?, `withholding_rate`?, `parts`?, `couple`?, `other_taxable_annual`?, `other_income_monthly`?, `known_net_monthly`?, `save`?

**SalaryInput**: `status`?, `gross_monthly`?, `months`?, `bonus_annual`?, `monthly_hours`?, `health_plan_monthly`?, `civil_bonus_share`?, `withholding_rate`?, `parts`?, `couple`?, `other_taxable_annual`?

**Say**: `text`, `mode`?

**ScenarioIn**: `kind`, `name`, `data`

**ScheduleIn**: `kind`, `frequency`, `options`?

**SelfCheck**: `understood`

**SettingsIn**: `name`?, `language`?, `ai_enabled`?, `ai_transactions`?, `ai_intellect`?, `profile`?

**Simulation**: `name`?, `upfront`?, `changes`?, `income_change`?, `loan_amount`?, `loan_rate`?, `loan_months`?, `save_amount`?, `save_months`?, `buffer_months`?, `opportunity_yield`?, `horizon_years`?, `manual_income`?, `manual_expense`?

**SourceEdit**: `enabled`

**SourceIn**: `name`, `url`, `source_type`?, `domain`, `language`?

**StateIn**: `state`

**SubscriptionIn**: `name`, `provider`?, `merchant_key`?, `price`, `currency`?, `cadence`?, `category_id`?, `next_payment`?, `renewal_date`?, `cancelled_on`?, `payment_method`?, `status`?, `last_used`?, `notes`?

**SwitchIn**: `category`, `on`

**TargetLine**: `category`?, `label`?, `amount`?, `saving`?

**TransactionIn**: `account_id`, `date`, `amount`, `description`?, `merchant`?, `category_id`?, `currency`?, `notes`?, `apply_to_merchant`?

**Understood**: `understood`

**WhatIf**: `kind`, `value`?, `expenses`?, `benefit`?, `cut`?, `import_share`?, `pass_through`?
