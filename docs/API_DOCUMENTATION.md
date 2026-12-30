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

## Request bodies

**AccountIn**: `name`, `kind`?, `currency`?, `opening_balance`?, `opening_date`, `archived`?

**Assumptions**: `income_growth`?, `expense_growth`?, `variable_factor`?, `unexpected_monthly`?, `savings_yield`?

**CategoryIn**: `name`?, `kind`?, `nature`?, `essential`?

**Change**: `category`?, `label`?, `monthly`?, `replaces`?

**CitiesIn**: `a`, `b`, `surface`?, `other_monthly`?, `net_salary`?

**Commit**: `skip`?, `include_duplicates`?, `categories`?

**CompareIn**: `a`, `b`, `goal_amount`?, `spend_share`?, `expenses`?, `salary`?

**CountriesIn**: `a`, `b`, `amount`

**Credentials**: `email`, `password`

**Decision**: `label`, `month`?, `monthly`?, `one_off`?

**DeleteIn**: `password`

**ForecastIn**: `months`?, `overrides`?, `decisions`?, `emergency_months`?

**GoalIn**: `name`, `kind`?, `target_amount`, `saved_amount`?, `monthly_contribution`?, `target_date`?, `priority`?, `status`?

**LifeTarget**: `lines`, `buffer_pct`?, `current_net`?, `salary`?

**Mapping**: `date`?, `description`?, `amount`?, `debit`?, `credit`?, `type`?, `merchant`?, `currency`?, `date_order`?, `invert`?

**NetTarget**: `status`?, `gross_monthly`?, `months`?, `bonus_annual`?, `monthly_hours`?, `health_plan_monthly`?, `civil_bonus_share`?, `withholding_rate`?, `parts`?, `couple`?, `other_taxable_annual`?, `target_net_monthly`, `after_tax`?

**PasswordIn**: `current`, `new`

**PowerIn**: `amount`, `place`?, `inflation`?, `years`?, `surface`?

**PriceIn**: `name`, `group`?, `price`, `unit`?, `place`?, `observed_on`

**ProfileIn**: `country`?, `city`?, `currency`?, `housing`?, `employment`?, `contract`?, `currencies`?, `salary`?

**Question**: `text`

**RealBalance**: `balance`

**Registration**: `email`, `password`, `name`?, `language`?

**ReportIn**: `kind`, `anchor`?, `options`?

**SalaryCalc**: `status`?, `gross_monthly`?, `months`?, `bonus_annual`?, `monthly_hours`?, `health_plan_monthly`?, `civil_bonus_share`?, `withholding_rate`?, `parts`?, `couple`?, `other_taxable_annual`?, `other_income_monthly`?, `known_net_monthly`?, `save`?

**SalaryInput**: `status`?, `gross_monthly`?, `months`?, `bonus_annual`?, `monthly_hours`?, `health_plan_monthly`?, `civil_bonus_share`?, `withholding_rate`?, `parts`?, `couple`?, `other_taxable_annual`?

**ScenarioIn**: `kind`, `name`, `data`

**SettingsIn**: `name`?, `language`?, `ai_enabled`?, `ai_transactions`?, `ai_intellect`?, `profile`?

**Simulation**: `name`?, `upfront`?, `changes`?, `income_change`?, `loan_amount`?, `loan_rate`?, `loan_months`?, `save_amount`?, `save_months`?, `buffer_months`?, `opportunity_yield`?, `horizon_years`?, `manual_income`?, `manual_expense`?

**SourceEdit**: `enabled`

**SourceIn**: `name`, `url`, `source_type`?, `domain`, `language`?

**StateIn**: `state`

**SubscriptionIn**: `name`, `provider`?, `merchant_key`?, `price`, `currency`?, `cadence`?, `category_id`?, `next_payment`?, `renewal_date`?, `cancelled_on`?, `payment_method`?, `status`?, `last_used`?, `notes`?

**TargetLine**: `category`?, `label`?, `amount`?, `saving`?

**TransactionIn**: `account_id`, `date`, `amount`, `description`?, `merchant`?, `category_id`?, `currency`?, `notes`?, `apply_to_merchant`?

**WhatIf**: `kind`, `value`?, `expenses`?, `benefit`?, `cut`?, `import_share`?, `pass_through`?
