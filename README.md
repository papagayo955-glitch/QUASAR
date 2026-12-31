# Quasar

A personal encyclopedia: sourced articles on the world and on ideas, with a search, an A to Z index, a timeline, a map of connections, a library of sources, open questions and reasoning practice.

It is a set of text files and one small web page. There is no account, key, server or database.

## Open it

You need [Node.js](https://nodejs.org) 20 or later, and nothing else.

```sh
node build.mjs
```

Then open `dist/index.html` in a browser.

## Add an article

1. Create `content/<field>/<name>.md`. The file name becomes the address, so use small letters, digits and hyphens. The fields are listed in `content/fields.json`.
2. Write it like this:

   ```
   ---
   title: Balance of power and realism
   kind: concept
   dates: from 1948
   sort: 1948
   summary: One sentence that says what it is.
   see: causes-of-war: explains when balancing fails; hobbes: life without a common power
   added: 2026-12-31
   ---

   Text, with a source after the claim it supports [@waltz].

   ## A heading

   - A list item.
   ```

   - `kind` is concept, person, event, institution, work or school.
   - `dates` is free text. `sort` is the year for the timeline, negative for BCE. Leave both out if the subject has no date.
   - `see` lists connections as `name: reason`, separated by semicolons. Write each one once. The other article shows it too. A reason cannot contain a semicolon.
   - When you change an article later, add a line `updated: ` with the date.
3. Add each new source to `content/sources.json`. Check that it exists first. Use a link to the work itself, or say in `link` what the link opens.
4. Run `node build.mjs`. It refuses to build if a source is missing, a connection leads nowhere, or an article cites nothing. Then run `node --test`.

## Rules for the content

- No invented quotations, page numbers, books, papers or facts.
- Say where scholars disagree and where the evidence is weak.
- Give figures that change with their date.
- Paraphrase instead of quoting.

## The earlier application

Until December 2026 this repository held a personal finance and knowledge application. It is preserved in the history at commit `00c0b94`.
