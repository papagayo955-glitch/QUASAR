"use client";
import { forceCenter, forceCollide, forceLink, forceManyBody, forceSimulation, forceX, forceY } from "d3-force";
import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import { Consent, type Named, type NoteItem, type ResourceItem, ResourceRow } from "@/components/mind";
import { Button, Check, cx, ErrorNote, Loading, PageHead, Section, Segmented, SelectField, TextField, useAction } from "@/components/ui";
import { send, useApi } from "@/lib/api";
import { useRefresh } from "@/lib/hooks";
import { useT } from "@/lib/i18n";
import { useQuery } from "@/lib/query";

type N = { ref: string; type: string; title: string; text: string; href: string; group: string; degree: number; explored: boolean; own: boolean };
type E = { a: string; b: string; type: string; name: string; why: string; source: string; id: number | null };
type G = { nodes: N[]; edges: E[]; clusters: { key: string; name: string; size: number }[] };
type Hit = { ref: string; type: string; title: string; text: string; href: string };
type Concept = { key: string; kind: string; name: string; years: string; field_name: string; summary: string; source: string; source_name: string; understood: boolean; relations: { key: string; name: string; type: string; type_name: string; outgoing: boolean; why: string; source: string; source_name: string }[]; near: Hit[]; resources: ResourceItem[]; notes: NoteItem[]; questions: { key: string; text: string }[] };
// Solid lines are documented influence or reply; dashes mark similarity without influence; amber is the person's own.
const LINE: Record<string, { stroke: string; dash?: string }> = { influence: { stroke: "#2fa36f" }, response: { stroke: "#4f93d8" }, holds: { stroke: "#5a6163" }, part: { stroke: "#3d4244" }, contrast: { stroke: "#e0813a" }, similar: { stroke: "#7d8583", dash: "2 5" }, mine: { stroke: "#e0a13a" }, about: { stroke: "#8a6a2c", dash: "5 3" } };

export default function Knowledge() {
  const { t } = useT();
  return <><PageHead title={t("Knowledge map")} intro={t("Thinkers, ideas and events, and how your own notes connect to them.")} /><Consent><Map /></Consent></>;
}

function Map() {
  const { t } = useT();
  const q = useQuery();
  const key = q.get("concept");
  const [term, setTerm] = useState("");
  const [view, setView] = useState<"map" | "list">("map");
  useEffect(() => { if (window.matchMedia("(max-width: 640px)").matches) setView("list"); }, []);  // labels are too small to read on a phone
  const [depth, setDepth] = useState("1");
  const { data: hits } = useApi<Hit[]>(term.trim().length > 2 ? `/search?q=${encodeURIComponent(term.trim())}` : null, { keepPreviousData: true });
  const { data: g, error } = useApi<G>(`/graph?center=${key ? `concept:${key}` : ""}&depth=${depth}`);
  return (
    <>
      <div className="max-w-3xl"><TextField label={t("Search ideas, works, your notes and the news")} type="search" value={term} onChange={setTerm} hint={t("Finds related wording as well as exact words. It runs on this server and is less subtle than an AI search.")} /></div>
      {term.trim().length > 2 && hits ? <ul className="mt-4 max-w-3xl divide-y divide-line border-y border-line">{hits.map((h) => <li key={h.ref} className="py-3">{h.href.startsWith("/") ? <Link className="link" href={h.href} onClick={() => setTerm("")}>{h.title}</Link> : <a className="link" href={h.href} target="_blank" rel="noopener noreferrer">{h.title}</a>} <span className="text-sm text-muted">{t(`kind_${h.type}`)}</span><p className="line-clamp-2 text-muted">{h.text}</p></li>)}{!hits.length && <li className="py-3 text-muted">{t("Nothing found.")}</li>}</ul> : !g ? <Loading error={error} /> : (
        <div className="mt-6 grid gap-x-10 gap-y-8 xl:grid-cols-[minmax(0,1fr)_25rem]">
          <div className="min-w-0">
            <div className="mb-3 flex flex-wrap items-end justify-between gap-3"><div className="flex flex-wrap items-center gap-2"><Segmented label={t("View")} value={view} onChange={setView} options={[["map", t("Map")], ["list", t("List")]]} />{key && <><Segmented label={t("How far")} value={depth} onChange={setDepth} options={[["1", t("Direct links")], ["2", t("Two steps")]]} /><Button look="quiet" onClick={() => q.set({})}>{t("Whole map")}</Button></>}</div></div>
            {view === "map" ? <Picture g={g} center={key ? `concept:${key}` : ""} onPick={(n) => n.ref.startsWith("concept:") ? q.set({ concept: n.ref.slice(8) }) : (location.href = n.href)} /> : <List g={g} />}
            <Legend g={g} />
          </div>
          <aside className="min-w-0 xl:border-l xl:border-line xl:pl-8">{key ? <Detail key={key} k={key} /> : <Clusters g={g} />}</aside>
        </div>)}
    </>
  );
}

function Legend({ g }: { g: G }) {
  const { t } = useT();
  const names = new globalThis.Map(g.edges.map((e) => [e.type, e.name]));
  return <ul className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-sm text-muted">{[...names].map(([k, n]) => <li key={k} className="flex items-center gap-2"><svg width="26" height="6" aria-hidden><line x1="0" x2="26" y1="3" y2="3" stroke={LINE[k]?.stroke} strokeWidth="2" strokeDasharray={LINE[k]?.dash} /></svg>{n}</li>)}<li>{t("Green dots: explored. Amber dots: yours.")}</li></ul>;
}

function Picture({ g, center, onPick }: { g: G; center: string; onPick: (n: N) => void }) {
  const { t } = useT();
  const small = g.nodes.length < 26;
  const W = small ? 660 : 900, H = small ? 500 : 900;
  const [hover, setHover] = useState("");
  const [zoom, setZoom] = useState({ k: 1, x: 0, y: 0 });
  const drag = useRef<{ x: number; y: number; moved: boolean } | null>(null);
  const pos = useMemo(() => {
    const ns = g.nodes.map((n) => ({ id: n.ref, r: 5 + Math.min(n.degree, 9), x: 0, y: 0, fx: n.ref === center ? W / 2 : undefined, fy: n.ref === center ? H / 2 : undefined }));
    ns.forEach((n, i) => { const a = i * 2.4; n.x = W / 2 + Math.cos(a) * 14 * Math.sqrt(i); n.y = H / 2 + Math.sin(a) * 14 * Math.sqrt(i); });
    const links = g.edges.map((e) => ({ source: e.a, target: e.b }));
    forceSimulation(ns).force("link", forceLink(links).id((d) => (d as { id: string }).id).distance(small ? 125 : 70).strength(0.35)).force("charge", forceManyBody().strength(small ? -420 : -330)).force("center", forceCenter(W / 2, H / 2)).force("x", forceX(W / 2).strength(0.06)).force("y", forceY(H / 2).strength(0.08)).force("hit", forceCollide((d) => (d as { r?: number }).r! + (small ? 26 : 13))).stop().tick(260);
    // Stretch the settled layout to fill the frame, so that labels get all the room there is.
    const fit = (vs: number[], lo: number, hi: number) => { const a = Math.min(...vs), b = Math.max(...vs); return (v: number) => b - a < 1 ? (lo + hi) / 2 : lo + ((v - a) / (b - a)) * (hi - lo); };
    const fx = fit(ns.map((n) => n.x), small ? 90 : 70, W - (small ? 90 : 70)), fy = fit(ns.map((n) => n.y), small ? 50 : 24, H - 32);
    return new globalThis.Map(ns.map((n) => [n.id, { x: fx(n.x), y: fy(n.y) }]));
  }, [g, center, small, H]);
  const lit = useMemo(() => new Set(hover ? [hover, ...g.edges.filter((e) => e.a === hover || e.b === hover).flatMap((e) => [e.a, e.b])] : []), [hover, g]);
  const scale = (f: number) => setZoom((z) => { const k = Math.min(Math.max(z.k * f, 1), 4); return { k, x: k === 1 ? 0 : z.x + (W / 2) * (1 / z.k - 1 / k), y: k === 1 ? 0 : z.y + (H / 2) * (1 / z.k - 1 / k) }; });
  const short = (s: string) => (s.length > 26 ? `${s.slice(0, 25)}…` : s);
  return (
    <div className="relative overflow-hidden rounded-xl bg-side">
      <svg viewBox={`${zoom.x} ${zoom.y} ${W / zoom.k} ${H / zoom.k}`} className={cx("block w-full select-none", zoom.k > 1 && "cursor-grab touch-none")} role="group" aria-label={t("Knowledge map. The list view holds the same links as text.")}
        onPointerDown={(e) => { drag.current = { x: e.clientX, y: e.clientY, moved: false }; }} onPointerUp={() => { setTimeout(() => { drag.current = null; }); }} onPointerLeave={() => { drag.current = null; }}
        onPointerMove={(e) => { const d = drag.current; if (!d || zoom.k === 1) return; const f = W / zoom.k / e.currentTarget.clientWidth; const dx = (e.clientX - d.x) * f, dy = (e.clientY - d.y) * f; if (Math.abs(dx) + Math.abs(dy) > 3) d.moved = true; if (d.moved) { setZoom((z) => ({ ...z, x: z.x - dx, y: z.y - dy })); d.x = e.clientX; d.y = e.clientY; } }}>
        {g.edges.map((e, i) => { const a = pos.get(e.a), b = pos.get(e.b); if (!a || !b) return null; const on = !hover || e.a === hover || e.b === hover; return <line key={i} x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke={LINE[e.type]?.stroke ?? "#3d4244"} strokeWidth={on && hover ? 2.4 : 1.4} strokeDasharray={LINE[e.type]?.dash} opacity={on ? 0.9 : 0.12}><title>{`${e.name}. ${e.why}`}</title></line>; })}
        {g.nodes.map((n) => { const p = pos.get(n.ref)!; const on = !hover || lit.has(n.ref); const label = small || zoom.k > 1.7 || n.degree >= 4 || lit.has(n.ref); const r = (n.ref === center ? 9 : 4 + Math.min(n.degree, 8) * 0.55);
          return <g key={n.ref} role="link" tabIndex={0} aria-label={n.title} className="cursor-pointer outline-none" opacity={on ? 1 : 0.2} onPointerEnter={() => setHover(n.ref)} onPointerLeave={() => setHover("")} onFocus={() => setHover(n.ref)} onBlur={() => setHover("")} onClick={() => { if (!drag.current?.moved) onPick(n); }} onKeyDown={(e) => { if (e.key === "Enter") onPick(n); }}>
            <circle cx={p.x} cy={p.y} r={15} fill="transparent" />{hover === n.ref && <circle cx={p.x} cy={p.y} r={r + 4} fill="none" stroke="#6cd0a0" strokeWidth={1.5} />}<circle cx={p.x} cy={p.y} r={r} fill={n.own ? "#e0a13a" : n.explored ? "#2fa36f" : n.type === "person" ? "#c9cfca" : "#7d8583"} stroke="#0e1011" strokeWidth={2} />
            {label && <text x={p.x} y={p.y + r + 12} textAnchor="middle" fontSize={small ? 14 : 13.5 / Math.sqrt(zoom.k)} fill={lit.has(n.ref) || n.ref === center ? "#e9ebe8" : "#b3b9b5"} stroke="#0e1011" strokeWidth={3} paintOrder="stroke">{short(n.title)}</text>}</g>; })}
      </svg>
      <div className="absolute right-3 top-3 flex gap-1"><Button className="bg-side" aria-label={t("Zoom in")} onClick={() => scale(1.5)}>+</Button><Button className="bg-side" aria-label={t("Zoom out")} disabled={zoom.k === 1} onClick={() => scale(1 / 1.5)}>−</Button></div>
    </div>
  );
}

function List({ g }: { g: G }) {
  const { t } = useT();
  const by = new globalThis.Map(g.nodes.map((n) => [n.ref, n]));
  return <div className="max-h-[46rem] overflow-auto"><table className="data w-full"><thead><tr><th scope="col">{t("From")}</th><th scope="col">{t("Link")}</th><th scope="col">{t("To")}</th></tr></thead><tbody>{g.edges.map((e, i) => <tr key={i}><td><Link className="link" href={by.get(e.a)?.href ?? "#"}>{by.get(e.a)?.title}</Link></td><td><span className="text-sm">{e.name}</span><span className="block text-sm text-muted">{e.why}</span></td><td><Link className="link" href={by.get(e.b)?.href ?? "#"}>{by.get(e.b)?.title}</Link></td></tr>)}</tbody></table></div>;
}

function Clusters({ g }: { g: G }) {
  const { t } = useT();
  return <Section title={t("Groups of ideas")} note={t("Found from the links alone, and named after the best-connected member.")}><ul className="space-y-4">{g.clusters.slice(0, 12).map((c) => <li key={c.key}><h3>{c.name}</h3><p className="text-[0.95rem] text-muted">{g.nodes.filter((n) => n.group === c.key && n.ref !== c.key).sort((a, b) => b.degree - a.degree).slice(0, 7).map((n, i) => <span key={n.ref}>{i > 0 && ", "}<Link className="hover:text-ink hover:underline" href={n.href}>{n.title}</Link></span>)}</p></li>)}</ul></Section>;
}

function Detail({ k }: { k: string }) {
  const { t } = useT();
  const refresh = useRefresh();
  const act = useAction();
  const { data: c, error } = useApi<Concept>(`/concepts/${k}`, { keepPreviousData: false });
  const { data: lib } = useApi<{ concepts: Named[]; notes: NoteItem[]; items: { id: number; title: string; notes: NoteItem[] }[] }>("/library");
  const { data: g } = useApi<G>(`/graph?center=concept:${k}&depth=1`);
  const [note, setNote] = useState("");
  const [to, setTo] = useState("");
  const [why, setWhy] = useState("");
  if (!c) return <Loading error={error} />;
  const go = (f: () => Promise<unknown>) => act.run(async () => { await f(); await refresh(); });
  const mine = g?.edges.filter((e) => e.id !== null) ?? [];
  const targets: [string, string][] = lib ? [...lib.items.map((i) => [`item:${i.id}`, i.title] as [string, string]), ...[...lib.notes, ...lib.items.flatMap((i) => i.notes)].map((n) => [`note:${n.id}`, n.text.slice(0, 60)] as [string, string]), ...lib.concepts.filter((x) => x.key !== k).map((x) => [`concept:${x.key}`, x.name] as [string, string])] : [];
  return (
    <div className="space-y-8">
      <div><h2 className="font-serif !text-[1.6rem] !font-medium">{c.name}</h2><p className="text-sm text-muted">{[c.years, c.field_name].filter(Boolean).join(", ")}</p><p className="mt-2 text-[1.05rem]">{c.summary}</p><p className="mt-1.5 text-sm text-muted">{t("Source")}{t(":")} <a className="link" href={c.source} target="_blank" rel="noopener noreferrer">{c.source_name}</a></p>
        <div className="mt-3 flex flex-wrap items-center gap-x-5 gap-y-2"><Check label={t("I understand this")} checked={c.understood} onChange={(v) => go(() => send("PUT", `/concepts/${k}`, { understood: v }))} /><Link className="link" href={`/learn?path=${k}`}>{t("Study pathway")}</Link><Link className="link" href={`/companion?ask=${encodeURIComponent(c.name)}`}>{t("Discuss it")}</Link></div></div>
      <Section title={t("Relations")}><ul className="space-y-3">{c.relations.map((r) => <li key={r.key + r.type}><Link className="link" href={`/knowledge?concept=${r.key}`}>{r.name}</Link> <span className="text-sm text-muted">{r.type_name}{r.type === "influence" && ` (${r.outgoing ? t("influenced them") : t("influenced by them")})`}</span><p className="text-[0.95rem]">{r.why} <a className="text-sm text-muted underline hover:text-ink" href={r.source} target="_blank" rel="noopener noreferrer">{r.source_name}</a></p></li>)}</ul></Section>
      {c.near.length > 0 && <Section title={t("Close in wording")} note={t("Found by text similarity. No influence is implied.")}><ul className="space-y-1">{c.near.map((n) => <li key={n.ref}>{n.href.startsWith("/") ? <Link className="link" href={n.href}>{n.title}</Link> : <a className="link" href={n.href} target="_blank" rel="noopener noreferrer">{n.title}</a>} <span className="text-sm text-muted">{t(`kind_${n.type}`)}</span></li>)}</ul></Section>}
      <Section title={t("Your notes on this")}>{c.notes.length > 0 && <ul className="mb-3 space-y-2">{c.notes.map((n) => <li key={n.id} className="border-l-2 border-amber pl-3">{n.text}</li>)}</ul>}<form className="flex items-end gap-2" onSubmit={(e) => { e.preventDefault(); go(async () => { await send("POST", "/notes", { text: note, kind: note.trim().endsWith("?") ? "question" : "note", concepts: [k] }); setNote(""); }); }}><TextField className="flex-1" label={t("Add a note or a question")} value={note} onChange={setNote} required /><Button type="submit" busy={act.busy}>{t("Add")}</Button></form></Section>
      <Section title={t("Your own links")}>{mine.length > 0 && <ul className="mb-3 space-y-2">{mine.map((e) => { const other = g?.nodes.find((n) => n.ref === (e.a === `concept:${k}` ? e.b : e.a)); return <li key={e.id}><Link className="link" href={other?.href ?? "#"}>{other?.title}</Link>{e.why && <span className="text-muted"> {e.why}</span>} <button type="button" className="text-sm text-muted hover:text-ink" onClick={() => go(() => send("DELETE", `/graph/links/${e.id}`))}>{t("Remove")}</button></li>; })}</ul>}
        <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); go(async () => { await send("POST", "/graph/links", { a: `concept:${k}`, b: to, explanation: why }); setTo(""); setWhy(""); }); }}><SelectField label={t("Link to")} value={to} onChange={setTo} options={[["", t("Choose")], ...targets]} /><TextField label={t("Why?")} value={why} onChange={setWhy} maxLength={600} /><Button type="submit" disabled={!to} busy={act.busy}>{t("Add link")}</Button></form><ErrorNote text={act.error} /></Section>
      {c.resources.length > 0 && <Section title={t("Works on this")}><ul className="divide-y divide-line">{c.resources.map((r) => <ResourceRow key={r.key} r={r} />)}</ul></Section>}
      {c.questions.length > 0 && <Section title={t("Questions it bears on")}><ul className="space-y-2">{c.questions.map((x) => <li key={x.key}><Link className="hover:underline" href={`/worldview?question=${x.key}`}>{x.text}</Link></li>)}</ul></Section>}
    </div>
  );
}
