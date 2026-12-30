# Tasks and verification

"Verified" means it was run and its result checked, not that code exists.

| Module | State | How it was verified |
| --- | --- | --- |
| 1 Overview | verified | API tests, browser on desktop and phone |
| 2 Transactions and CSV | verified | API tests, browser test importing a French file and re-importing it |
| 3 Forecasts | verified | unit tests, browser |
| 4 Salary and purchasing power | verified | minimum-wage net matches Service-Public, tax checked by hand, the brief's 2 390 € example in a browser test |
| 5 Simulator | verified | unit tests, browser test on the rent slider |
| 6 Economic intelligence | verified | live fetch from 31 feeds and all indicators, API tests |
| 7 Goals | verified | API tests, browser test |
| 8 Subscriptions | verified | API tests, browser |
| 9 Patterns | verified | unit tests, browser |
| 10 Reports | verified | all ten types rendered to PDF, Excel and CSV |
| 11 Analyst without AI | verified | every question in the brief answered |
| 11 Analyst with AI | **not verified** | needs an API key |
| Docker images | verified | both built, stack started, account created, backup restored |

## Known limits

- French payroll covers common statuses. It does not model collective agreements, Alsace-Moselle, overtime relief or part-time ceilings.
- Only French payroll is built in. Other countries can use a known net salary.
- Price data is limited to what has a public source and a date. No supermarket basket or gym averages are shown; people can record their own.
- News impact follows written rules about a subject. It does not read an article's argument.
- Investment accounts are balances only, without market prices.

## Open

- Verify the AI analyst with a key
- Scheduled reports
- Bank connection through a licensed provider
- Modules 12 to 22
