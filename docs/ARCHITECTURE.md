# Architecture

```
content/   the encyclopedia: one Markdown file per article, plus JSON for sources, fields, questions, reading and exercises
site/      the page: index.html, style.css, app.js
build.mjs  reads content/, checks it, and writes dist/
test/      checks on the content and on the builder
dist/      the result (not stored in git)
```

- **No dependencies.** The builder uses only Node.js. The page uses only the browser. Fonts come from Google Fonts, and system fonts are used if they do not load.
- **Checks before output.** `check()` in `build.mjs` reports every broken connection, unknown source and incomplete article, and nothing is written until all are fixed.
- **Text is escaped** when it is built and again in the page, so an article cannot insert code.
- **Data in a script.** `dist/data.js` sets one global value. This lets the page work when opened from disk, where a browser would refuse to fetch a file.
- **Connections** are written in one article and shown in both.
- **Addresses** are plain names after `#`, such as `#hume` or `#field-history`.
- **Privacy.** The page sends nothing. Marks for articles you have read stay in the browser.
