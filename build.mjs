// Reads content/, checks it, and writes the finished encyclopedia to dist/.
// No dependencies: `node build.mjs`.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.dirname(fileURLToPath(import.meta.url));
export const KINDS = ['concept', 'person', 'event', 'institution', 'work', 'school'];
export const PAGES = ['home', 'search', 'index', 'timeline', 'map', 'library', 'questions', 'practice', 'recent', 'about', 'content'];

export const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

export function parseArticle(text) {
  const m = /^---\n([\s\S]*?)\n---\n([\s\S]*)$/.exec(text.replace(/\r\n/g, '\n'));
  if (!m) throw new Error('the article must start with a block between two --- lines');
  const meta = {};
  for (const line of m[1].split('\n')) {
    const i = line.indexOf(': ');
    if (i < 1) throw new Error(`cannot read the line "${line}"`);
    meta[line.slice(0, i)] = line.slice(i + 2).trim();
  }
  const see = (meta.see || '').split('; ').filter(Boolean).map((p) => {
    const i = p.indexOf(': ');
    return i < 0 ? { to: p.trim(), why: '' } : { to: p.slice(0, i).trim(), why: p.slice(i + 2).trim() };
  });
  return { ...meta, see, body: m[2].trim() };
}

// Small Markdown subset: ## headings, - lists, paragraphs, **bold**, [@source].
export function render(body, order) {
  const inline = (s) => esc(s)
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/ ?((?:\[@[a-z0-9_-]+\])+)/g, (_, group) => [...group.matchAll(/@([a-z0-9_-]+)/g)].map(([, k]) => {
      if (!order.includes(k)) order.push(k);
      const n = order.indexOf(k) + 1;
      return `<button class="cite" data-ref="${n}" aria-label="Source ${n}">${n}</button>`;
    }).join(''));
  return body.split(/\n{2,}/).map((block) => {
    if (block.startsWith('## ')) {
      const [head, ...rest] = block.split('\n');
      return `<h2>${inline(head.slice(3))}</h2>${rest.length ? render(rest.join('\n'), order) : ''}`;
    }
    if (/^- /.test(block)) return `<ul>${block.split('\n').map((l) => `<li>${inline(l.replace(/^- /, ''))}</li>`).join('')}</ul>`;
    return `<p>${inline(block.replace(/\n/g, ' '))}</p>`;
  }).join('');
}

export function load(dir = path.join(ROOT, 'content')) {
  const json = (f) => JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8'));
  const fields = json('fields.json');
  const sources = json('sources.json');
  const problems = [];
  const articles = [];
  for (const field of fs.readdirSync(dir, { withFileTypes: true }).filter((d) => d.isDirectory()).map((d) => d.name).sort()) {
    if (!fields[field]) problems.push(`${field}: this folder is not listed in fields.json`);
    for (const file of fs.readdirSync(path.join(dir, field)).filter((f) => f.endsWith('.md')).sort()) {
      const where = `${field}/${file}`;
      try {
        articles.push({ slug: file.slice(0, -3), field, where, ...parseArticle(fs.readFileSync(path.join(dir, field, file), 'utf8')) });
      } catch (e) { problems.push(`${where}: ${e.message}`); }
    }
  }
  return { fields, sources, articles, problems, links: json('field-links.json'), reading: json('reading.json'), questions: json('questions.json'), exercises: json('exercises.json') };
}

export function check(c) {
  const bad = [...c.problems];
  const slugs = new Map();
  for (const a of c.articles) {
    if (slugs.has(a.slug)) bad.push(`${a.where}: another article already uses the name "${a.slug}"`);
    slugs.set(a.slug, a);
  }
  for (const a of c.articles) {
    const say = (m) => bad.push(`${a.where}: ${m}`);
    if (!/^[a-z0-9-]+$/.test(a.slug)) say('the file name may use only small letters, digits and hyphens');
    if (PAGES.includes(a.slug) || a.slug.startsWith('field-')) say('this file name is reserved for a page');
    for (const k of ['title', 'kind', 'summary', 'added']) if (!a[k]) say(`"${k}" is missing`);
    if (a.kind && !KINDS.includes(a.kind)) say(`kind must be one of ${KINDS.join(', ')}`);
    if (a.sort && !/^-?\d+$/.test(a.sort)) say('sort must be a year, negative for BCE');
    if (a.added && !/^\d{4}-\d{2}-\d{2}$/.test(a.added)) say('added must be a date such as 2026-12-31');
    const cited = [...a.body.matchAll(/\[@([^\]]+)\]/g)].map((m) => m[1]).concat((a.sources || '').split(', ').filter(Boolean));
    if (!cited.length) say('the article cites no source');
    for (const k of cited) if (!c.sources[k]) say(`source "${k}" is not in sources.json`);
    for (const s of a.see) {
      if (!slugs.has(s.to)) say(`"see" points to "${s.to}", which does not exist`);
      if (s.to === a.slug) say('"see" points to the article itself');
    }
  }
  for (const [k, s] of Object.entries(c.sources)) {
    for (const f of ['title', 'authors', 'url']) if (!s[f]) bad.push(`sources.json: "${k}" has no ${f}`);
    if (s.url && !/^https:\/\//.test(s.url)) bad.push(`sources.json: "${k}" needs an https link`);
  }
  const about = (where, list) => list.forEach((s) => { if (!slugs.has(s)) bad.push(`${where}: "${s}" does not exist`); });
  c.reading.forEach((r) => about(`reading.json: ${r.key}`, r.about));
  c.questions.forEach((q) => { if (!c.fields[q.field]) bad.push(`questions.json: unknown field ${q.field}`); q.positions.forEach((p) => about('questions.json', p.about)); });
  c.exercises.arguments.forEach((x) => about('exercises.json', x.about));
  c.links.forEach((l) => [l.a, l.b].forEach((f) => { if (f !== 'philosophy' && !c.fields[f]) bad.push(`field-links.json: unknown field ${f}`); }));
  return bad;
}

export function toData(c) {
  const articles = c.articles.map((a) => {
    const refs = [];
    const html = render(a.body, refs);
    (a.sources || '').split(', ').filter(Boolean).forEach((k) => { if (!refs.includes(k)) refs.push(k); });
    return {
      slug: a.slug, field: a.field, title: a.title, kind: a.kind, dates: a.dates || '', sort: a.sort ? Number(a.sort) : null,
      summary: a.summary, added: a.added, updated: a.updated || '', see: a.see, html, refs,
    };
  });
  return { fields: c.fields, sources: c.sources, articles, links: c.links, reading: c.reading, questions: c.questions, exercises: c.exercises };
}

export function build(out = path.join(ROOT, 'dist')) {
  const c = load();
  const bad = check(c);
  if (bad.length) return { bad };
  fs.rmSync(out, { recursive: true, force: true });
  fs.mkdirSync(out, { recursive: true });
  const data = toData(c);
  fs.writeFileSync(path.join(out, 'data.js'), `window.DATA = ${JSON.stringify(data).replace(/</g, '\\u003c')};\n`);
  for (const f of fs.readdirSync(path.join(ROOT, 'site'))) fs.copyFileSync(path.join(ROOT, 'site', f), path.join(out, f));
  return { bad, data };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const { bad, data } = build();
  if (bad.length) {
    console.error(`Not built. ${bad.length} problem(s):\n- ${bad.join('\n- ')}`);
    process.exit(1);
  }
  console.log(`Built dist/ with ${data.articles.length} articles in ${Object.keys(data.fields).length} fields and ${Object.keys(data.sources).length} sources.`);
}
