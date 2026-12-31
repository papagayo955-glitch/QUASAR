import test from 'node:test';
import assert from 'node:assert/strict';
import { load, check, parseArticle, render, toData } from '../build.mjs';

const good = load();
const clone = () => structuredClone(good);

test('the content has no broken link, missing source or incomplete article', () => assert.deepEqual(check(good), []));

test('every field has articles and every source is used', () => {
  for (const f of Object.keys(good.fields)) assert.ok(good.articles.some((a) => a.field === f), f);
  const used = new Set(toData(good).articles.flatMap((a) => a.refs));
  assert.deepEqual(Object.keys(good.sources).filter((k) => !used.has(k)), []);
});

test('mistakes in a new article are reported', () => {
  const c = clone();
  Object.assign(c.articles[0], { kind: 'thing', body: 'Text [@nobody]', sources: '', see: [{ to: 'nowhere', why: '' }] });
  const bad = check(c).join('\n');
  assert.match(bad, /kind must be one of/);
  assert.match(bad, /source "nobody"/);
  assert.match(bad, /"nowhere", which does not exist/);
});

test('an article without a source is refused', () => {
  const c = clone();
  Object.assign(c.articles[0], { body: 'Text', sources: '' });
  assert.match(check(c).join('\n'), /cites no source/);
});

test('two articles cannot share a name', () => {
  const c = clone();
  c.articles.push({ ...c.articles[0], where: 'copy.md' });
  assert.match(check(c).join('\n'), /already uses the name/);
});

test('front matter and connections are read', () => {
  const a = parseArticle('---\ntitle: A: b\nsee: x: why, really; y\n---\n\nBody');
  assert.equal(a.title, 'A: b');
  assert.deepEqual(a.see, [{ to: 'x', why: 'why, really' }, { to: 'y', why: '' }]);
});

test('text is escaped and sources are numbered in order', () => {
  const refs = [];
  const html = render('A <script> [@one].\n\n## Head\n- x [@two]\n- y [@one]', refs);
  assert.deepEqual(refs, ['one', 'two']);
  assert.ok(html.includes('&lt;script&gt;'));
  assert.ok(html.includes('<h2>Head</h2><ul><li>'));
});
