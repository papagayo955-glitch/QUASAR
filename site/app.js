(() => {
  'use strict';
  const D = window.DATA;
  const A = new Map(D.articles.map((a) => [a.slug, a]));
  const main = document.getElementById('content');
  const side = document.getElementById('side');
  const menu = document.getElementById('menu');
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const fold = (s) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[’‘]/g, "'").toLowerCase();
  const byTitle = (a, b) => sortKey(a.title).localeCompare(sortKey(b.title), 'en');
  const sortKey = (t) => fold(t).replace(/^(the|a|an) /, '').replace(/^[^a-z0-9]+/, '');
  const kindName = { concept: 'Idea', person: 'Person', event: 'Event', institution: 'Institution', work: 'Work', school: 'School of thought' };

  // Connections are written once, in the article they start from. Collect them in both directions.
  const near = new Map(D.articles.map((a) => [a.slug, new Map()]));
  for (const a of D.articles) for (const s of a.see) {
    near.get(a.slug).set(s.to, s.why);
    if (!near.get(s.to).has(a.slug)) near.get(s.to).set(a.slug, '');
  }

  // Which articles you have marked as read is kept in this browser only.
  let read = new Set();
  try { read = new Set(JSON.parse(localStorage.getItem('quasar-read') || '[]')); } catch { /* storage may be blocked */ }
  const saveRead = () => { try { localStorage.setItem('quasar-read', JSON.stringify([...read])); } catch { /* keep it for this visit */ } };

  // Why two articles are connected, told from the first one's side.
  const reason = (a, b) => {
    const own = near.get(a).get(b);
    if (own) return own[0].toUpperCase() + own.slice(1);
    const back = A.get(b).see.find((s) => s.to === a)?.why;
    return back ? `It links here for this reason: ${back}` : '';
  };
  const inField = (f) => D.articles.filter((a) => a.field === f).sort(byTitle);
  const link = (slug, label) => `<a href="#${slug}">${esc(label || A.get(slug).title)}</a>`;
  const row = (a, extra) => `<li class="${read.has(a.slug) ? 'read' : ''}"><a href="#${a.slug}"><strong>${extra?.title || esc(a.title)}</strong><span>${extra?.text || esc(a.summary)}</span></a></li>`;
  const list = (items) => `<ul class="list">${items.map((a) => row(a)).join('')}</ul>`;
  const fieldsOf = (g) => Object.entries(D.fields).filter(([, f]) => f.group === g);
  const fieldName = (f) => (f === 'philosophy' ? 'Philosophy' : D.fields[f].name);
  const fieldLink = (f) => (f === 'philosophy' ? 'Philosophy' : `<a href="#field-${f}">${esc(D.fields[f].name)}</a>`);
  const date = (d) => new Date(`${d}T12:00:00`).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' });
  const count = (n, one, many) => `${n} ${n === 1 ? one : many || one + 's'}`;
  const source = (s) => `${esc(s.authors)}, <a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">${esc(s.title)}</a>${s.year ? ` (${s.year})` : ''}.${s.link ? ` <span class="small">The link opens ${esc(s.link)}.</span>` : ''}`;
  const today = () => { const n = new Date(); return Math.floor(Date.UTC(n.getFullYear(), n.getMonth(), n.getDate()) / 864e5); };

  // ---------- side menu ----------
  function drawSide() {
    const item = (id, name, n) => `<a class="item" href="#${id}">${esc(name)}${n === undefined ? '' : `<span class="n">${n}</span>`}</a>`;
    const group = (g) => fieldsOf(g).map(([id, f]) => item(`field-${id}`, f.name, inField(id).length)).join('');
    side.innerHTML = `<a class="brand" href="#home">Quasar</a>
      <form role="search"><input class="search" type="search" placeholder="Search" aria-label="Search the encyclopedia" autocomplete="off"></form>
      ${item('home', 'Home')}${item('index', 'Index, A to Z')}${item('timeline', 'Timeline')}${item('map', 'Map of connections')}${item('library', 'Library')}${item('questions', 'Open questions')}${item('practice', 'Reasoning practice')}${item('recent', 'Recently added')}${item('about', 'About')}
      <h2>The world</h2>${group('world')}<h2>Philosophy</h2>${group('philosophy')}`;
  }
  const closeMenu = () => { side.classList.remove('open'); menu.setAttribute('aria-expanded', 'false'); };
  menu.addEventListener('click', () => menu.setAttribute('aria-expanded', String(side.classList.toggle('open'))));

  // ---------- search ----------
  const strip = (html) => { const t = document.createElement('template'); t.innerHTML = html.replace(/<button[^>]*>.*?<\/button>/g, '').replace(/<\/(p|h2|li)>/g, ' '); return t.content.textContent; };
  const texts = D.articles.map((a) => { const text = strip(a.html); return { a, text, t: fold(a.title), s: fold(a.summary), b: fold(text) }; });
  let query = '';
  function find(q) {
    const words = fold(q).split(/\s+/).filter(Boolean);
    if (!words.length) return [];
    const whole = words.join(' ');
    return texts.map((x) => {
      let score = x.t === whole ? 100 : x.t.includes(whole) ? 40 : 0;
      for (const w of words) {
        const at = x.t.split(/[^a-z0-9]+/).some((p) => p.startsWith(w)) ? 20 : x.t.includes(w) ? 10 : 0;
        const inBody = x.b.split(w).length - 1;
        const got = at + (x.s.includes(w) ? 8 : 0) + Math.min(inBody, 5);
        if (!got) return null;
        score += got;
      }
      return { ...x, score, words };
    }).filter(Boolean).sort((p, q2) => q2.score - p.score || byTitle(p.a, q2.a));
  }
  function highlight(text, words) {
    // fold() can change the length of a string only where accents are decomposed, so match on the original.
    const re = new RegExp(`(${words.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')})`, 'gi');
    return text.split(re).map((p, i) => (i % 2 ? `<mark>${esc(p)}</mark>` : esc(p))).join('');
  }
  function snippet(x) {
    if (x.words.every((w) => x.s.includes(w))) return highlight(x.a.summary, x.words);
    const i = Math.max(0, ...x.words.map((w) => x.b.indexOf(w)));
    const from = Math.max(0, x.text.lastIndexOf(' ', Math.max(0, i - 70)));
    return `${from ? '… ' : ''}${highlight(x.text.slice(from, from + 190).trim(), x.words)} …`;
  }
  function searchResults() {
    const hits = find(query);
    if (!query.trim()) return '<p class="lead">Type a word, a name or an idea.</p>';
    if (!hits.length) return `<p class="lead">Nothing here mentions “${esc(query)}”. Try fewer words, or ask in the project chat for an article about it.</p>`;
    return `<p class="small" role="status">${count(hits.length, 'article')}</p><ul class="list">${hits.slice(0, 60).map((x) => row(x.a, { title: highlight(x.a.title, x.words), text: snippet(x) })).join('')}</ul>`;
  }
  function onSearch(input) {
    query = input.value;
    const box = document.getElementById('results');
    if (box) box.innerHTML = searchResults();
    document.querySelectorAll('input[type=search]').forEach((i) => { if (i !== input) i.value = query; });
  }
  document.addEventListener('input', (e) => { if (e.target.matches('input[type=search]') && location.hash === '#search') onSearch(e.target); });
  document.addEventListener('submit', (e) => {
    e.preventDefault();
    const input = e.target.querySelector('input[type=search]');
    if (!input) return;
    query = input.value;
    if (location.hash === '#search') draw(); else location.hash = 'search';
  });

  // ---------- pages ----------
  const pages = {
    home() {
      const day = today();
      const a = D.articles[(day * 53) % D.articles.length];
      const q = D.questions[day % D.questions.length];
      const recent = [...D.articles].sort((x, y) => (y.updated || y.added).localeCompare(x.updated || x.added));
      const newest = recent[0].updated || recent[0].added;
      const fresh = recent.filter((x) => (x.updated || x.added) === newest);
      const box = (g) => `<ul class="fields">${fieldsOf(g).map(([id, f]) => `<li><a href="#field-${id}">${esc(f.name)}<span class="small">${inField(id).length}</span></a></li>`).join('')}</ul>`;
      return { title: 'Home', html: `<div class="hero"><div><h1>Your encyclopedia</h1>
        <p class="lead">${D.articles.length} articles on the world and on ideas, each with its sources and its connections to the others.</p>
        <form role="search"><input class="search" type="search" placeholder="Search for a word, a name or an idea" aria-label="Search the encyclopedia" autocomplete="off"></form></div>
        <div class="today"><p class="small">Article of the day</p><h2>${link(a.slug)}</h2><p>${esc(a.summary)}</p></div></div>
        <section class="section"><h2>The world</h2>${box('world')}</section>
        <section class="section"><h2>Philosophy</h2>${box('philosophy')}</section>
        <section class="section"><h2>A question to think about</h2><p class="lead">${esc(q.question)}</p><p style="margin-top:14px"><a class="btn" href="#questions">See positions and objections</a></p></section>
        ${fresh.length < 30 ? `<section class="section"><h2>Added or updated on ${date(newest)}</h2>${list(fresh)}</section>` : ''}` };
    },
    search() {
      return { title: 'Search', html: `<h1>Search</h1><form role="search"><input class="search" type="search" value="${esc(query)}" aria-label="Search the encyclopedia" autocomplete="off" autofocus></form><div id="results" style="margin-top:20px">${searchResults()}</div>`, after() { const i = main.querySelector('input'); i.focus(); i.setSelectionRange(query.length, query.length); } };
    },
    index() {
      const groups = {};
      for (const a of [...D.articles].sort(byTitle)) { const c = sortKey(a.title)[0].toUpperCase(); (groups[/[A-Z]/.test(c) ? c : '0–9'] ||= []).push(a); }
      const L = Object.keys(groups);
      return { title: 'Index', html: `<h1>Index</h1><div class="letters">${L.map((l) => `<button data-letter="${l}" aria-label="Go to ${l}">${l}</button>`).join('')}</div><div class="az">${L.map((l) => `<section><h2 id="letter-${l}" tabindex="-1">${l}</h2>${groups[l].map((a) => link(a.slug)).join('')}</section>`).join('')}</div>` };
    },
    timeline() {
      const label = (y) => {
        if (y < -3000) return 'Before 3000 BCE';
        if (y < -500) return '3000 to 500 BCE';
        if (y < 500) return '500 BCE to 500';
        if (y < 1500) return '500 to 1500';
        if (y < 1900) { const c = Math.floor(y / 100) * 100; return `${c} to ${c + 99}`; }
        const d = Math.floor(y / 20) * 20; return `${d} to ${d + 19}`;
      };
      const body = (f) => {
        const g = new Map();
        D.articles.filter((a) => a.sort !== null && (!f || a.field === f)).sort((a, b) => a.sort - b.sort).forEach((a) => { const l = label(a.sort); g.has(l) ? g.get(l).push(a) : g.set(l, [a]); });
        return g.size ? [...g].map(([l, as]) => `<section><h2>${l}</h2><ul>${as.map((a) => `<li><span>${esc(a.dates || a.sort)}</span><div>${link(a.slug)}</div></li>`).join('')}</ul></section>`).join('') : '<p class="lead">No article in this field has a date.</p>';
      };
      return { title: 'Timeline', html: `<h1>Timeline</h1><p class="lead">Every article with a date, in order. People are placed at their birth, ideas at the year they were first stated.</p><div class="filters"><label for="tf">Show</label><select id="tf"><option value="">All fields</option>${['world', 'philosophy'].map((g) => `<optgroup label="${g === 'world' ? 'The world' : 'Philosophy'}">${fieldsOf(g).map(([id, f]) => `<option value="${id}">${esc(f.name)}</option>`).join('')}</optgroup>`).join('')}</select></div><div class="time">${body('')}</div>`, after() { document.getElementById('tf').onchange = (e) => { main.querySelector('.time').innerHTML = body(e.target.value); }; } };
    },
    map() {
      return { title: 'Map of connections', html: `<h1>Map of connections</h1><p class="lead">Choose an article to see what it connects to, and what those connect to. Select any name to move there.</p><div class="filters"><label for="mf">Centre on</label><select id="mf">${[...D.articles].sort(byTitle).map((a) => `<option value="${a.slug}"${a.slug === centre ? ' selected' : ''}>${esc(a.title)}</option>`).join('')}</select><a class="btn" id="mopen">Read the article</a></div><div class="map"></div>
        <div class="key small"><span><i style="background:#e0a13a"></i>The world</span><span><i style="background:#4f93d8"></i>Philosophy</span></div><section class="section"><h2>Why they are connected</h2><div id="why"></div></section>`, after() { document.getElementById('mf').onchange = (e) => { centre = e.target.value; drawMap(); }; drawMap(); } };
    },
    library() {
      const cited = new Map();
      D.articles.forEach((a) => a.refs.forEach((r) => (cited.has(r) ? cited.get(r) : cited.set(r, []).get(r)).push(a)));
      const level = ['', 'A good place to start.', 'Needs some background.', 'Demanding.'];
      const groups = [['book', 'Books cited'], ['paper', 'Papers cited'], ['official', 'Institutions and official documents'], ['journalism', 'Journalism'], ['reference', 'Reference works']];
      return { title: 'Library', html: `<h1>Library</h1><p class="lead">Works to read next, then every source the articles cite.</p>
        <section class="section"><h2>Reading suggestions</h2><p class="small">${count(D.reading.length, 'work')} in philosophy and the human sciences. Some disagree with each other on purpose.</p><ul class="lib">${D.reading.map((r) => `<li><strong><a href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">${esc(r.title)}</a></strong><p>${esc(r.authors)}, ${r.year}. ${esc(r.learn)} ${level[r.level] || ''}</p><p>About ${r.about.map((s) => link(s)).join(', ')}.${r.versus.length ? ` Compare with ${r.versus.map((v) => esc(D.reading.find((x) => x.key === v)?.title || v)).join(', ')}.` : ''}</p></li>`).join('')}</ul></section>
        ${groups.map(([t, n]) => { const s = Object.entries(D.sources).filter(([, v]) => v.type === t).sort((a, b) => fold(a[1].title).localeCompare(fold(b[1].title))); return s.length ? `<section class="section"><details><summary>${n} (${s.length})</summary><ul class="lib">${s.map(([k, v]) => `<li>${source(v)}<p>Used in ${(cited.get(k) || []).map((a) => link(a.slug)).join(', ')}.</p></li>`).join('')}</ul></details></section>` : ''; }).join('')}` };
    },
    questions() {
      return { title: 'Open questions', html: `<h1>Open questions</h1><p class="lead">Think of your own answer first. Then open the question to see positions people take and an objection to each.</p>${fieldsOf('philosophy').map(([id, f]) => { const qs = D.questions.filter((q) => q.field === id).sort((a, b) => a.level - b.level); return qs.length ? `<section class="section"><h2>${esc(f.name)}</h2>${qs.map((q) => `<details><summary>${esc(q.question)}</summary>${q.positions.map((p) => `<div class="pos"><p>${esc(p.claim)}</p><p>${esc(p.challenge)} ${p.about.length ? `See ${p.about.map((s) => link(s)).join(', ')}.` : ''}</p></div>`).join('')}</details>`).join('')}</section>` : ''; }).join('')}` };
    },
    practice() {
      const E = D.exercises;
      return { title: 'Reasoning practice', html: `<h1>Reasoning practice</h1><p class="lead">Name the weakness in each argument. Some have none.</p><section class="section quiz" id="quiz"></section>
        <section class="section"><h2>Arguments to take apart</h2><p class="small">Before you open one: what does it assume, and what does it conclude?</p>${E.arguments.map((x) => `<details><summary>${esc(x.title)}</summary><div class="pos" style="color:var(--ink)"><p>${esc(x.passage)}</p></div><ul class="pos" style="list-style:disc;padding-left:38px">${x.hints.map((h) => `<li>${esc(h)}</li>`).join('')}</ul><details class="pos"><summary>Show the structure</summary><ul style="list-style:disc;padding-left:20px">${x.premises.map((p) => `<li>${esc(p)}</li>`).join('')}</ul><p style="margin-top:10px">Conclusion: ${esc(x.conclusion)}</p><p>Weak point: ${esc(x.weak)}</p><p>See ${x.about.map((s) => link(s)).join(', ')}.</p></details></details>`).join('')}</section>`, after: drawQuiz };
    },
    recent() {
      const g = new Map();
      [...D.articles].sort(byTitle).sort((a, b) => (b.updated || b.added).localeCompare(a.updated || a.added)).forEach((a) => { const d = a.updated || a.added; g.has(d) ? g.get(d).push(a) : g.set(d, [a]); });
      return { title: 'Recently added', html: `<h1>Recently added</h1>${[...g].map(([d, as]) => `<section class="section"><h2>${date(d)}</h2><p class="small">${count(as.length, 'article')}</p>${list(as)}</section>`).join('')}` };
    },
    about() {
      return { title: 'About', html: `<h1>About this encyclopedia</h1><div class="prose" style="max-width:68ch;margin-top:20px">
        <p>It holds ${D.articles.length} articles in ${Object.keys(D.fields).length} fields and cites ${Object.keys(D.sources).length} sources. It works without an account, a key or a server.</p>
        <h2>How far to trust it</h2><p>The articles were written by Claude, an AI model. Books and papers were looked up in bibliographic catalogues, and institutional pages were found by search, to confirm that they exist. The text was not checked line by line against each source. Treat an article as a careful introduction, and open the source before relying on a detail.</p>
        <p>Where scholars disagree, the article says so. Figures that change, such as numbers of members or warheads, carry their date and will go out of date.</p>
        <p>Philosophy articles mostly cite the matching entry of the Stanford Encyclopedia of Philosophy, which is written and reviewed by specialists and is the best next step. Some book links lead to a published review or an excerpt, because no page for the book itself could be confirmed. Those are marked.</p>
        <h2>Adding to it</h2><p>Write in the project chat what you want to know, or paste a text or link you want to keep. Claude writes or extends the article, finds the sources and updates this page at the same address.</p>
        <h2>What it remembers</h2><p>Only which articles you marked as read, and only in this browser. <button class="btn" id="forget">Forget what I have read</button></p></div>`, after() { document.getElementById('forget').onclick = (e) => { read.clear(); saveRead(); e.target.textContent = 'Forgotten'; }; } };
    },
  };

  function fieldPage(id) {
    const f = D.fields[id];
    const as = inField(id);
    const ks = Object.keys(kindName).filter((k) => as.some((a) => a.kind === k));
    const plural = { concept: 'Ideas', person: 'People', event: 'Events', institution: 'Institutions', work: 'Works', school: 'Schools of thought' };
    const done = as.filter((a) => read.has(a.slug)).length;
    const links = D.links.filter((l) => l.a === id || l.b === id);
    const qs = D.questions.filter((q) => q.field === id);
    return { title: f.name, html: `<h1>${esc(f.name)}</h1><p class="lead">${count(as.length, 'article')}${done ? `, ${done} read` : ''}</p>
      ${f.context ? `<div class="primer"><div><h2>How this field works</h2><p>${esc(f.context)}</p></div><div><h2>What to look at</h2><p>${esc(f.look)}</p></div><div><h2>What to follow</h2><p>${esc(f.follow)}</p></div></div>` : ''}
      ${ks.length > 1 && as.length > 7 ? ks.map((k) => `<section class="section"><h2>${plural[k]}</h2>${list(as.filter((a) => a.kind === k))}</section>`).join('') : `<section class="section">${list(as)}</section>`}
      ${links.length ? `<section class="section"><h2>How it affects other fields</h2><ul class="lib">${links.map((l) => `<li><strong>${fieldLink(l.a)} and ${fieldLink(l.b)}</strong><p>${esc(l.type)}. ${esc(l.text)}</p><p>Limit: ${esc(l.limit)} Source: <a href="${esc(l.url)}" target="_blank" rel="noopener noreferrer">${esc(l.source)}</a>.</p></li>`).join('')}</ul></section>` : ''}
      ${qs.length ? `<section class="section"><h2>Questions in this field</h2><ul class="lib">${qs.map((q) => `<li>${esc(q.question)}</li>`).join('')}</ul><p style="margin-top:14px"><a class="btn" href="#questions">See positions and objections</a></p></section>` : ''}` };
  }

  function articlePage(a) {
    const as = inField(a.field);
    const i = as.indexOf(a);
    const con = [...near.get(a.slug)].sort((x, y) => (y[1] ? 1 : 0) - (x[1] ? 1 : 0));
    const books = D.reading.filter((r) => r.about.includes(a.slug));
    
    return { title: a.title, html: `<div class="article"><article><p class="small"><a href="#field-${a.field}">${esc(fieldName(a.field))}</a>, ${kindName[a.kind].toLowerCase()}${a.dates ? `, ${esc(a.dates)}` : ''}</p><h1>${esc(a.title)}</h1><p class="summary">${esc(a.summary)}</p><div class="prose">${a.html}</div>
      <section class="section"><h2>Sources</h2><ol class="refs">${a.refs.map((r) => `<li><span>${source(D.sources[r])}</span></li>`).join('')}</ol><p class="small" style="margin-top:12px">${a.updated ? `Updated ${date(a.updated)}` : `Added ${date(a.added)}`}. Written by Claude. <a href="#about">How far to trust it</a></p></section>
      <div class="pager"><button class="btn${read.has(a.slug) ? ' on' : ''}" id="read" aria-pressed="${read.has(a.slug)}">${read.has(a.slug) ? 'Read' : 'Mark as read'}</button>${as.length > 1 ? `<a class="btn" href="#${as[(i + 1) % as.length].slug}">Next: ${esc(as[(i + 1) % as.length].title)}</a>` : ''}</div></article>
      <aside><div class="group"><h2>Connections</h2><ul>${con.map(([s, w]) => `<li>${link(s)}${esc(reason(a.slug, s))}</li>`).join('')}</ul><p style="margin-top:14px"><a class="btn" href="#map" data-centre="${a.slug}">See on the map</a></p></div>
      ${books.length ? `<div class="group"><h2>To read next</h2><ul>${books.slice(0, 5).map((b) => `<li><a href="${esc(b.url)}" target="_blank" rel="noopener noreferrer">${esc(b.title)}</a>${esc(b.authors)}, ${b.year}</li>`).join('')}</ul></div>` : ''}</aside></div>`, after() {
      const b = document.getElementById('read');
      b.onclick = () => { const on = !read.has(a.slug); on ? read.add(a.slug) : read.delete(a.slug); saveRead(); b.classList.toggle('on', on); b.setAttribute('aria-pressed', on); b.textContent = on ? 'Read' : 'Mark as read'; };
    } };
  }

  // ---------- map ----------
  let centre = 'kant';
  function drawMap() {
    const box = main.querySelector('.map');
    const small = box.clientWidth < 620;
    const W = small ? 420 : 1000; const first = [...near.get(centre).keys()];
    const H = small ? Math.max(420, 150 + first.length * 62) : 680; const cx = W / 2; const cy = H / 2;
    const seen = new Set([centre, ...first]);
    const pos = new Map([[centre, [cx, cy]]]);
    const rx = W * (small ? 0.3 : 0.25); const ry = H * (small ? 0.3 : 0.29);
    if (small) {
      // Narrow screens: two staggered columns, with a gap in the middle for the centre.
      const half = Math.ceil(first.length / 2);
      first.forEach((s, i) => { const top = i < half; const n = top ? half : first.length - half; const k = top ? i : i - half; const y = top ? 40 + (k * (cy - 90)) / Math.max(n, 1) : cy + 85 + (k * (cy - 90)) / Math.max(n, 1); pos.set(s, [i % 2 ? W * 0.74 : W * 0.26, y]); });
    } else first.forEach((s, i) => { const t = (i / first.length) * 2 * Math.PI - Math.PI / 2; const k = first.length > 8 && i % 2 ? 0.72 : 1; pos.set(s, [cx + Math.cos(t) * rx * k, cy + Math.sin(t) * ry * k]); });
    const lines = first.map((s) => [centre, s]);
    const far = [];
    if (!small) first.forEach((s) => [...near.get(s).keys()].forEach((n) => { if (seen.has(n)) return; if (far.length < 34) { seen.add(n); far.push([s, n]); } }));
    // Spread the outer ring evenly, in the order of the inner points they hang from.
    far.forEach(([s, n], i) => { const t = (i / far.length) * 2 * Math.PI - Math.PI / 2; pos.set(n, [cx + Math.cos(t) * W * 0.43, cy + Math.sin(t) * H * 0.455]); lines.push([s, n]); });
    const cut = (t, n) => (t.length > n ? `${t.slice(0, n - 1).trim()}…` : t);
    const node = (s, ring) => {
      const [x, y] = pos.get(s); const a = A.get(s);
      const r = ring === 0 ? 13 : ring === 1 ? 8 : 5;
      const left = ring && x < cx - 5; const mid = ring === 0 || Math.abs(x - cx) < 5 || small;
      const anchor = mid ? 'middle' : left ? 'end' : 'start';
      const dx = mid ? 0 : left ? -r - 5 : r + 5; const dy = mid ? (y < cy && ring && !small ? -r - 8 : r + (small ? 17 : 20)) : 5;
      const g = ring === 0 ? 'c' : D.fields[a.field].group === 'world' ? 'w' : 'p';
      return `<a href="#map" data-centre="${s}" class="${g}${ring === 2 ? ' far' : ''}"><title>${esc(a.title)}</title><circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${r}"/><text x="${(x + dx).toFixed(1)}" y="${(y + dy).toFixed(1)}" text-anchor="${anchor}">${esc(cut(a.title, ring === 2 ? 20 : small ? 20 : 30))}</text></a>`;
    };
    box.innerHTML = `<svg viewBox="${small ? `0 0 ${W} ${H}` : `-110 0 ${W + 220} ${H}`}" role="group" aria-label="Connections of ${esc(A.get(centre).title)}">${lines.map(([a, b]) => `<line x1="${pos.get(a)[0]}" y1="${pos.get(a)[1]}" x2="${pos.get(b)[0]}" y2="${pos.get(b)[1]}"/>`).join('')}${far.map(([, n]) => node(n, 2)).join('')}${first.map((s) => node(s, 1)).join('')}${node(centre, 0)}</svg>`;
    document.getElementById('mf').value = centre;
    document.getElementById('mopen').href = `#${centre}`;
    document.getElementById('why').innerHTML = `<ul class="list">${first.map((s) => { const w = reason(centre, s); return `<li><a href="#${s}"><strong>${esc(A.get(s).title)}</strong><span>${esc(w)}</span></a></li>`; }).join('')}</ul>`;
  }

  // ---------- practice ----------
  let qi = 0;
  function drawQuiz() {
    const E = D.exercises; const x = E.items[qi % E.items.length];
    const box = document.getElementById('quiz');
    // The right answer, "no fallacy", and two others that stay the same for this item.
    const others = Object.keys(E.fallacies).filter((k) => k !== x.answer && k !== 'none');
    const opts = [...new Set([x.answer, 'none', others[qi % others.length], others[(qi + 4) % others.length]])].sort((a, b) => E.fallacies[a].localeCompare(E.fallacies[b]));
    box.innerHTML = `<p class="small">${(qi % E.items.length) + 1} of ${E.items.length}</p><blockquote>${esc(x.text)}</blockquote><div class="opts">${opts.map((o) => `<button class="btn" data-o="${o}">${esc(E.fallacies[o])}</button>`).join('')}</div><div class="answer" role="status"></div><button class="btn" id="qnext">Next argument</button>`;
    box.querySelector('.opts').onclick = (e) => {
      const b = e.target.closest('button'); if (!b) return;
      const ok = b.dataset.o === x.answer;
      box.querySelectorAll('.opts button').forEach((y) => { y.classList.toggle('right', y.dataset.o === x.answer); y.classList.toggle('wrong', y === b && !ok); });
      box.querySelector('.answer').textContent = `${ok ? 'Yes.' : `It is this: ${E.fallacies[x.answer]}.`} ${x.why}`;
    };
    box.querySelector('#qnext').onclick = () => { qi += 1; drawQuiz(); };
  }

  // ---------- moving around ----------
  function draw() {
    const id = decodeURIComponent(location.hash.slice(1)) || 'home';
    if (id === 'content') { main.focus(); return; }
    let p;
    if (Object.hasOwn(pages, id)) p = pages[id]();
    else if (id.startsWith('field-') && D.fields[id.slice(6)]) p = fieldPage(id.slice(6));
    else if (A.has(id)) p = articlePage(A.get(id));
    else p = { title: 'Not found', html: '<h1>There is no article with this name</h1><p class="lead">It may have been renamed. Use the search, or start from the <a href="#home">home page</a>.</p>' };
    main.innerHTML = `<div class="page">${p.html}</div>`;
    document.title = id === 'home' ? 'Quasar encyclopedia' : `${p.title}, Quasar encyclopedia`;
    const at = A.has(id) ? `field-${A.get(id).field}` : id;
    side.querySelectorAll('a.item').forEach((a) => { a.getAttribute('href') === `#${at}` ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'); });
    closeMenu();
    window.scrollTo({ top: 0, behavior: 'instant' });
    p.after?.();
  }
  document.addEventListener('click', (e) => {
    const c = e.target.closest('[data-centre]');
    if (c) { centre = c.dataset.centre; if (location.hash === '#map') { e.preventDefault(); drawMap(); } return; }
    const r = e.target.closest('.cite');
    if (r) {
      const li = main.querySelectorAll('.refs li')[r.dataset.ref - 1];
      main.querySelectorAll('.refs .hit').forEach((x) => x.classList.remove('hit'));
      li.classList.add('hit'); li.scrollIntoView({ block: 'center' }); li.querySelector('a').focus({ preventScroll: true });
      return;
    }
    const l = e.target.closest('[data-letter]');
    if (l) { const h = document.getElementById(`letter-${l.dataset.letter}`); h.scrollIntoView({ block: 'start' }); h.focus({ preventScroll: true }); }
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === '/' && !e.target.matches('input, select, textarea')) { e.preventDefault(); (side.offsetParent ? side : main).querySelector('input[type=search]')?.focus(); }
    if (e.key === 'Escape') closeMenu();
  });
  window.addEventListener('hashchange', draw);
  drawSide();
  draw();
})();
