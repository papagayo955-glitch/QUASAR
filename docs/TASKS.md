# Tasks and verification

"Verified" means it was run and its result checked, not that code exists.

| Module | State | How it was verified |
| --- | --- | --- |
| 1 Overview | verified | API tests, browser on desktop and phone |
| 2 Transactions and CSV | verified | API tests, browser test importing a French file and re-importing it |
| 3 Forecasts | verified | unit tests, browser |
| 4 Salary and purchasing power | verified | minimum-wage net matches Service-Public, tax checked by hand, the brief's 2 390 € example in a browser test |
| 5 Simulator | verified | unit tests, browser test on the rent slider |
| 6 Economic intelligence | verified | live fetch from 32 sources and all indicators, OECD and IMF included, API tests; IMF projections are marked as such |
| 7 Goals | verified | API tests, browser test |
| 8 Subscriptions | verified | API tests, browser |
| 9 Patterns | verified | unit tests, browser |
| 10 Reports | verified | all ten types rendered to PDF, Excel and CSV |
| 10 Regular reports | verified | tests for period, timing, failure, pause and isolation; browser test from setting one up to its Excel file |
| 11 Analyst without AI | verified | every question in the brief answered |
| 11 Analyst with AI | **not verified** | needs an API key |
| 12 Worldview | verified | API tests, browser test from first question to a saved position and erasure |
| 13 Library, learning, exercises | verified | API tests, browser tests; book search tried live against Open Library |
| 13 Article search through Crossref | verified | live search |
| 14 Observatory, links, timeline, briefing | verified | API tests, real events from the feeds and PubMed inspected in the browser |
| 15 Knowledge map | verified | API tests, browser test, inspected on desktop and phone |
| 16 Memory | verified | API tests for correcting, removing, switching off and conflicting answers |
| 17 Intelligence home | verified | API tests, all nine views inspected |
| 18 Companion without AI | verified | API tests, browser test in both modes |
| 14, 18 with AI (reports, conversation) | **not verified** | needs an API key |
| 19 to 21 Source quality, integration, privacy | verified | API tests for consent, isolation between accounts, export and deletion |
| Docker images | verified | both built, stack started, account created, backup restored |

## Known limits

- French payroll covers common statuses. It does not model collective agreements, Alsace-Moselle, overtime relief or part-time ceilings.
- Only French payroll is built in. Other countries can use a known net salary.
- Price data is limited to what has a public source and a date. No supermarket basket or gym averages are shown; people can record their own.
- News impact follows written rules about a subject. It does not read an article's argument.
- Investment accounts are balances only, without market prices.

- Without an AI model, worldview questions, the companion and event reports follow written rules. They ask fair questions and find common weaknesses in an argument, but do not understand it. General background in a report is about the field, and is labelled so.
- Event fields, status and significance come from keywords, source type and the number of independent sources. Some headlines land in the wrong field.
- Search by meaning is computed on this server from word patterns. It is weaker than a commercial embedding model.
- The knowledge map holds 75 thinkers, ideas, schools and events, and 14 documented mechanisms between fields. Scientists, discoveries and political movements are thinly covered.
- The checked catalogue has 48 works: books, papers, essays, courses and a podcast. It has no documentaries, single lectures or recorded debates yet.
- News is fetched hourly, not in real time. Banque de France and paid news services are not connected.
- PubMed supplies trials and reviews from five leading journals, by reference only. Abstracts are not copied.
- Regular reports are prepared inside the application and are not emailed. After a long stop, only the latest complete period is prepared.

## Open

- Verify the AI analyst, event reports and companion with a key
- Bank connection through a licensed provider
- Documentaries, lectures and debates in the catalogue, more science on the map
- Banque de France, once a registered key exists
