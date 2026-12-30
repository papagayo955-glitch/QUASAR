"use client";
import Link from "next/link";
import { type ReactNode, useState } from "react";
import { BriefingBody, type BriefingItem } from "@/components/briefing";
import { FreshnessLine, type Freshness, SourcesPanel, STATUS, TYPES } from "@/components/events";
import { Concepts, EventRow, type MyEvent, type Named } from "@/components/mind";
import { Button, Check, cx, Empty, ErrorNote, Loading, PageHead, Section, SelectField, Tabs, Tag, TextField, useAction } from "@/components/ui";
import { send, useApi } from "@/lib/api";
import { day, moment } from "@/lib/format";
import { useRefresh } from "@/lib/hooks";
import { useT } from "@/lib/i18n";
import { useQuery } from "@/lib/query";

type Tab = "events" | "timeline" | "links" | "briefing" | "sources";
type Period = "24h" | "7d" | "30d" | "365d" | "custom";
const PERIODS: [Period, string][] = [["24h", "Last 24 hours"], ["7d", "Last 7 days"], ["30d", "Last 30 days"], ["365d", "Last year"], ["custom", "Custom dates"]];
const SCOPES: [string, string][] = [["global", "Worldwide"], ["europe", "Europe"], ["france", "France"], ["country", "One country"]];

export default function Observatory() {
  const { t } = useT();
  const q = useQuery();
  const event = q.get("event");
  const tab = (q.get("view") || "events") as Tab;
  if (event) return <Report id={event} onBack={() => q.set({ view: tab === "events" ? null : tab })} />;
  return (
    <>
      <PageHead title={t("Global observatory")} intro={t("Significant developments field by field, with their sources and how sure the reporting is.")} />
      <Tabs label={t("View")} value={tab} onChange={(v) => q.set({ view: v === "events" ? null : v })} options={[["events", t("Events")], ["timeline", t("Timeline")], ["links", t("Links between fields")], ["briefing", t("Daily briefing")], ["sources", t("Sources")]]} />
      <div className="pt-7">{tab === "events" && <Events />}{tab === "timeline" && <Timeline />}{tab === "links" && <Links />}{tab === "briefing" && <Briefing />}{tab === "sources" && <SourcesPanel />}</div>
    </>
  );
}

function usePeriod(first: Period) {
  const [p, set] = useState({ period: first, start: "", end: "" });
  const ready = p.period !== "custom" || !!p.start;
  const qs = `period=${p.period}${p.period === "custom" ? `&start=${p.start}${p.end ? `&end=${p.end}` : ""}` : ""}`;
  return { p, set, ready, qs };
}

function PeriodFields({ p, set }: { p: { period: Period; start: string; end: string }; set: (v: { period: Period; start: string; end: string }) => void }) {
  const { t } = useT();
  return <><SelectField label={t("Period")} value={p.period} onChange={(v) => set({ ...p, period: v as Period })} options={PERIODS.map(([k, l]) => [k, t(l)])} />
    {p.period === "custom" && <><TextField label={t("From date")} type="date" value={p.start} onChange={(v) => set({ ...p, start: v })} /><TextField label={t("To date")} type="date" min={p.start} value={p.end} onChange={(v) => set({ ...p, end: v })} /></>}</>;
}

type FieldT = { key: string; name: string; words: string[] | null; removed: boolean };
const useFields = () => useApi<FieldT[]>("/observatory/fields").data ?? [];

function FieldEditor() {
  const { t } = useT();
  const refresh = useRefresh();
  const act = useAction();
  const fields = useFields();
  const [n, setN] = useState({ name: "", words: "" });
  const go = (f: () => Promise<unknown>) => act.run(async () => { await f(); await refresh(); });
  const show = (k: string, removed: boolean) => go(() => send("PUT", `/observatory/fields/${k}?removed=${removed}`));
  const gone = fields.filter((x) => x.removed);
  return (
    <details className="mt-3"><summary className="w-fit text-muted hover:text-ink">{t("Add or remove fields")}</summary>
      <div className="mt-3 max-w-3xl rounded-xl bg-panel p-5">
        <p className="text-sm text-muted">{t("A removed field disappears from your events, timeline and briefing. The news itself stays stored, so you can put it back.")}</p>
        <ul className="mt-3 flex flex-wrap gap-2">{fields.filter((x) => !x.removed).map((x) => <li key={x.key} className="flex items-center gap-1 rounded-md bg-raised py-1 pl-2.5 pr-1 text-sm" title={x.words?.join(", ")}>{x.name}<button type="button" className="grid size-6 place-items-center rounded text-muted hover:text-ink" aria-label={t("Remove {x}", { x: x.name })} onClick={() => show(x.key, true)}>×</button></li>)}</ul>
        {gone.length > 0 && <div className="mt-4"><h3 className="text-sm text-muted">{t("Removed")}</h3><ul className="mt-1.5 flex flex-wrap gap-2">{gone.map((x) => <li key={x.key}><Button look="quiet" onClick={() => show(x.key, false)}>{t("Put back {x}", { x: x.name })}</Button></li>)}</ul></div>}
        <form className="mt-5 grid items-end gap-3 sm:grid-cols-[12rem_1fr_auto]" onSubmit={(e) => { e.preventDefault(); go(async () => { await send("POST", "/observatory/fields", { name: n.name, words: n.words.split(",").map((w) => w.trim()).filter(Boolean) }); setN({ name: "", words: "" }); }); }}>
          <TextField label={t("New field")} value={n.name} onChange={(v) => setN({ ...n, name: v })} required maxLength={60} />
          <TextField label={t("Words to look for, separated by commas")} value={n.words} onChange={(v) => setN({ ...n, words: v })} required maxLength={600} />
          <Button type="submit" busy={act.busy}>{t("Add")}</Button>
        </form>
        <p className="mt-2 text-sm text-muted">{t("Your field collects events whose headline or summary contains a word beginning with one of these.")}</p><ErrorNote text={act.error} />
      </div>
    </details>
  );
}

function Events() {
  const { t } = useT();
  const refresh = useRefresh();
  const act = useAction();
  const fields = useFields();
  const { p, set, ready, qs } = usePeriod("7d");
  const [f, setF] = useState({ domain: "", status: "", scope: "", q: "", sort: "significance", following: false });
  const [more, setMore] = useState(30);
  const { data: d, error } = useApi<{ items: MyEvent[]; total: number; counts: Record<string, number>; freshness: Freshness }>(ready ? `/observatory?${qs}&domain=${f.domain}&status=${f.status}&scope=${f.scope}&q=${encodeURIComponent(f.q)}&sort=${f.sort}&following=${f.following}&limit=${more}` : null);
  const reload = () => act.run(async () => { await send("POST", "/news/refresh"); await refresh(); });
  return (
    <>
      <div className="mb-4 grid grid-cols-2 items-end gap-3 sm:flex sm:flex-wrap">
        <PeriodFields p={p} set={set} />
        <SelectField label={t("Field")} value={f.domain} onChange={(v) => setF({ ...f, domain: v })} options={[["", t("All")], ...fields.filter((x) => !x.removed).map((x) => [x.key, x.name] as [string, string])]} />
        <SelectField label={t("Status")} value={f.status} onChange={(v) => setF({ ...f, status: v })} options={[["", t("All")], ...Object.entries(STATUS).map(([k, [l]]) => [k, t(l)] as [string, string])]} />
        <SelectField label={t("Where")} value={f.scope} onChange={(v) => setF({ ...f, scope: v })} options={[["", t("All")], ...SCOPES.map(([k, l]) => [k, t(l)] as [string, string])]} />
        <SelectField label={t("Order")} value={f.sort} onChange={(v) => setF({ ...f, sort: v })} options={[["significance", t("Most significant")], ["date", t("Most recent")]]} />
        <TextField label={t("Search")} value={f.q} onChange={(v) => setF({ ...f, q: v })} type="search" />
        <Button busy={act.busy} onClick={reload}>{act.busy ? t("Fetching sources") : t("Refresh sources")}</Button>
      </div>
      <Check label={t("Only events I follow")} checked={f.following} onChange={(v) => setF({ ...f, following: v })} /><FieldEditor /><ErrorNote text={act.error} />
      {!ready ? <p className="mt-6 text-muted">{t("Choose a start date.")}</p> : !d ? <Loading error={error} /> : (
        <div className="mt-4"><FreshnessLine f={d.freshness} />
          {!d.items.length ? <div className="mt-5"><Empty title={d.freshness.articles ? t("Nothing matches these filters") : t("No news has been fetched yet")} text={d.freshness.articles ? t("Try a longer period or another field.") : t("Fetch the configured public feeds. Nothing about you is sent to them.")} /></div>
            : <><p className="mt-3 text-sm text-muted">{t("{n} events. A link opens the full report.", { n: d.total })}</p><ul className="mt-2 divide-y divide-line border-y border-line">{d.items.map((e) => <EventRow key={e.id} e={e} big />)}</ul>{d.total > d.items.length && <Button className="mt-4" onClick={() => setMore(more + 30)}>{t("Show more")}</Button>}</>}
        </div>)}
    </>
  );
}

function Timeline() {
  const { t, lang } = useT();
  const fields = useFields();
  const { p, set, ready, qs } = usePeriod("7d");
  const [domain, setDomain] = useState("");
  const { data: d, error } = useApi<{ days: { date: string; count: number; items: MyEvent[] }[]; earliest: string | null }>(ready ? `/observatory/timeline?${qs}&domain=${domain}` : null);
  const top = Math.max(1, ...(d?.days.map((x) => x.count) ?? []));
  return (
    <>
      <div className="mb-6 grid grid-cols-2 items-end gap-3 sm:flex sm:flex-wrap"><PeriodFields p={p} set={set} /><SelectField label={t("Field")} value={domain} onChange={setDomain} options={[["", t("All")], ...fields.filter((x) => !x.removed).map((x) => [x.key, x.name] as [string, string])]} /></div>
      {!ready ? <p className="text-muted">{t("Choose a start date.")}</p> : !d ? <Loading error={error} /> : (
        <><p className="mb-5 max-w-[75ch] text-sm text-muted">{d.earliest ? t("The five most significant events of each day, by first report. Events are stored since {d}, so an earlier period is empty.", { d: day(d.earliest, lang) }) : t("No news has been fetched yet")}</p>
          <ol className="border-l border-line-strong">{d.days.map((x) => (
            <li key={x.date} className="relative pb-7 pl-6"><span aria-hidden className="absolute -left-[5px] top-2 size-[9px] rounded-full bg-green" />
              <div className="flex items-center gap-3"><h2>{day(x.date, lang, "long")}</h2><span aria-hidden className="h-1.5 rounded-full bg-line-strong" style={{ width: `${(x.count / top) * 90}px` }} /><span className="text-sm text-muted">{t("{n} events", { n: x.count })}</span></div>
              <ul>{x.items.map((e) => <EventRow key={e.id} e={e} />)}</ul></li>))}</ol></>)}
    </>
  );
}

type Side = { id: number; title: string; source: string; date: string; words: string[] };
type LinkT = { key: string; a_name: string; b_name: string; type: string; type_name: string; text: string; limit: string; source: string; url: string; left: Side[]; right: Side[] };
const TONE: Record<string, "good" | "watch" | "note" | "risk"> = { causal: "good", plausible: "watch", historical: "note", correlation: "note", conceptual: "note", hypothesis: "risk" };

function Links() {
  const { t } = useT();
  const [period, setPeriod] = useState("30d");
  const { data: d, error } = useApi<{ items: LinkT[]; library: LinkT[]; events: number }>(`/observatory/connections?period=${period}`);
  if (!d) return <Loading error={error} />;
  const active = new Set(d.items.map((x) => x.key));
  return (
    <div className="space-y-10">
      <div className="flex flex-wrap items-end justify-between gap-4"><p className="max-w-[72ch] text-muted">{t("Each link is a mechanism described by a named source. Events appear under it when words in their headlines fit both sides. That does not show that these particular events caused one another.")}</p><SelectField label={t("Period")} value={period} onChange={setPeriod} options={PERIODS.slice(0, 4).map(([k, l]) => [k, t(l)])} /></div>
      {!d.items.length && <p>{t("No pair of events in this period fits a documented mechanism.")}</p>}
      <ul className="divide-y divide-line border-y border-line">{d.items.map((x) => (
        <li key={x.key} className="py-6"><div className="flex flex-wrap items-center gap-x-3 gap-y-1"><h2>{t("{a} / {b}", { a: x.a_name, b: x.b_name })}</h2><Tag tone={TONE[x.type]}>{x.type_name}</Tag></div>
          <p className="mt-1.5 max-w-[72ch]">{x.text} <span className="text-muted">{x.limit}</span></p><p className="mt-1 text-sm text-muted">{t("Source")}{t(":")} <a className="link" href={x.url} target="_blank" rel="noopener noreferrer">{x.source}</a></p>
          <div className="mt-4 grid gap-x-10 gap-y-4 md:grid-cols-2">{([[x.a_name, x.left], [x.b_name, x.right]] as [string, Side[]][]).map(([n, s]) => <div key={n} className="border-t border-line-strong pt-2"><h3 className="text-muted">{n}</h3><ul className="mt-1 space-y-1.5">{s.map((e) => <li key={e.id}><Link className="hover:underline" href={`/observatory?event=${e.id}`}>{e.title}</Link><span className="block text-sm text-muted">{e.source}. {t("Matched on")}{t(":")} {e.words.join(", ")}</span></li>)}</ul></div>)}</div></li>))}</ul>
      <details><summary className="w-fit text-muted hover:text-ink">{t("Mechanisms without a matching pair of events now")}</summary><ul className="mt-3 divide-y divide-line">{d.library.filter((x) => !active.has(x.key)).map((x) => <li key={x.key} className="py-3"><span className="font-medium">{t("{a} / {b}", { a: x.a_name, b: x.b_name })}</span> <Tag tone={TONE[x.type]}>{x.type_name}</Tag><p className="max-w-[72ch] text-muted">{x.text} {x.limit} <a className="link" href={x.url} target="_blank" rel="noopener noreferrer">{x.source}</a></p></li>)}</ul></details>
    </div>
  );
}

function Briefing() {
  const { t, lang } = useT();
  const refresh = useRefresh();
  const act = useAction();
  const [id, setId] = useState("");
  const fields = useFields().filter((x) => !x.removed);
  const { data: d, error } = useApi<{ briefing: BriefingItem | null; prefs: { frequency: string; domains: string[] }; past: { id: number; created_at: string }[] }>(`/briefing${id ? `?id=${id}` : ""}`);
  if (!d) return <Loading error={error} />;
  const save = (p: Partial<typeof d.prefs>) => act.run(async () => { await send("PUT", "/briefing", { ...d.prefs, ...p }); await refresh(); });
  const all = fields.map((x) => x.key);
  const chosen = d.prefs.domains.length ? d.prefs.domains : all;
  return (
    <div className="grid gap-x-14 gap-y-10 xl:grid-cols-[minmax(0,1fr)_21rem]">
      <div>{d.briefing ? <BriefingBody b={d.briefing} /> : <Empty title={t("No briefing yet")} text={t("A briefing is prepared once news has been fetched.")} />}</div>
      <aside className="space-y-6 xl:border-l xl:border-line xl:pl-8">
        <SelectField label={t("How often")} value={d.prefs.frequency} onChange={(v) => save({ frequency: v })} options={[["daily", t("Every day")], ["weekly", t("Every week")], ["off", t("Only when I ask")]]} />
        <fieldset><legend className="mb-2 text-sm text-muted">{t("Fields to include")}</legend><div className="grid gap-1.5 sm:grid-cols-2 xl:grid-cols-1">{fields.map(({ key: k, name }) => <Check key={k} label={name} checked={chosen.includes(k)} onChange={(on) => { const n = on ? [...chosen, k] : chosen.filter((x) => x !== k); if (n.length) save({ domains: n.length === all.length ? [] : n }); }} />)}</div></fieldset>
        <Button busy={act.busy} onClick={() => act.run(async () => { await send("POST", "/briefing"); setId(""); await refresh(); })}>{t("Prepare a new one now")}</Button><ErrorNote text={act.error} />
        {d.past.length > 1 && <SelectField label={t("Earlier briefings")} value={id} onChange={setId} options={[["", t("Latest")], ...d.past.slice(1).map((x) => [String(x.id), moment(x.created_at, lang)] as [string, string])]} />}
      </aside>
    </div>
  );
}

type Rep = { event: MyEvent; state: string; domain_name: string; what: string; basis: { sources: number }; background: { text: string; basis: string }; related: { id: number; title: string; date: string; domain: string; source: string }[]; mechanisms: { text: string; basis: string }; links: LinkT[];
  implications: { short: string[]; long: string[]; basis: string }; interpretations: { items: string[]; basis: string }; monitor: { items: string[]; basis: string }; reading: { title: string; source: string; url: string; type: string }[]; books: { key: string; title: string; authors: string; url: string }[]; concepts: Named[];
  history: { at: string; change: Record<string, unknown> }[]; ai: string | null; note: string; can_ai: boolean };
const BASIS: Record<string, string> = { general: "General background on this field, not specific to this event", ai: "Written by an AI model from the articles listed", reported: "Taken from the articles listed" };
const FIELD: Record<string, string> = { status: "Status", evidence_quality: "Evidence", uncertainty: "Uncertainty", domain: "Field" };

function Part({ title, basis, children }: { title: string; basis?: string; children: ReactNode }) {
  const { t } = useT();
  return <section className="grid gap-x-10 gap-y-1 border-t border-line py-6 lg:grid-cols-[13rem_minmax(0,1fr)]"><div><h2>{title}</h2>{basis && <p className="mt-0.5 text-sm text-muted">{t(BASIS[basis])}</p>}</div><div className="max-w-[70ch] space-y-2.5">{children}</div></section>;
}

function Report({ id, onBack }: { id: string; onBack: () => void }) {
  const { t, lang } = useT();
  const refresh = useRefresh();
  const act = useAction();
  const { data: domains } = useApi<Record<string, string>>("/domains");
  const { data: r, error, mutate } = useApi<Rep>(`/observatory/${id}`, { keepPreviousData: false });
  if (!r) return <><Button look="quiet" onClick={onBack}>{t("Back to the observatory")}</Button><Loading error={error} /></>;
  const e = r.event;
  const s = STATUS[e.status] ?? [e.status, "note"];
  const word = (k: string, v: unknown) => k === "domain" ? domains?.[String(v)] ?? String(v) : k === "status" ? t(STATUS[String(v)]?.[0] ?? String(v)) : t(k === "uncertainty" ? `unc_${v}` : `ev_${v}`);
  return (
    <article>
      <Button look="quiet" className="-ml-2 mb-3" onClick={onBack}>{t("Back to the observatory")}</Button>
      <h1 className="max-w-[30ch] font-serif !text-[2rem] !font-medium sm:!text-[2.35rem]">{e.title}</h1>
      <dl className="my-6 flex flex-wrap gap-x-9 gap-y-3">{([["Status", <Tag key="s" tone={s[1]}>{t(s[0])}</Tag>], ["Field", r.domain_name], ["Where", t(SCOPES.find(([k]) => k === e.scope)?.[1] ?? e.scope)], ["First reported", day(e.first_published, lang)], ["Event date", e.articles.find((a) => a.event_date) ? day(e.articles.find((a) => a.event_date)!.event_date, lang) : t("Not stated")], ["Evidence", t(`ev_${e.evidence_quality}`)], ["Uncertainty", t(`unc_${e.uncertainty}`)]] as [string, ReactNode][]).map(([l, v]) => <div key={l}><dt className="text-sm text-muted">{t(l)}</dt><dd>{v}</dd></div>)}</dl>
      <div className="mb-7 flex flex-wrap items-center gap-2">
        <Button look={r.state === "following" ? "plain" : "main"} onClick={() => act.run(async () => { await send("PUT", `/events/${e.id}/state`, { state: r.state === "following" ? "new" : "following" }); await refresh(); })}>{r.state === "following" ? t("Stop following") : t("Follow this event")}</Button>
        {r.can_ai && !r.ai && <Button busy={act.busy} onClick={() => act.run(async () => { await mutate(send<Rep>("POST", `/observatory/${id}/analyse`), { revalidate: false }); })}>{t("Write a deeper analysis with AI")}</Button>}<ErrorNote text={act.error || r.note} />
      </div>
      <Part title={t("What happened")} basis="reported"><p>{r.what}</p><p className="text-sm text-muted">{r.basis.sources === 1 ? t("Based on one source.") : t("Based on {n} sources.", { n: r.basis.sources })}</p></Part>
      <Part title={t("Background")} basis={r.background.basis}><p>{r.background.text}</p>{r.related.length > 0 && <><h3>{t("Related events, by similar wording")}</h3><ul className="space-y-1">{r.related.map((x) => <li key={x.id}><Link className="hover:underline" href={`/observatory?event=${x.id}`}>{x.title}</Link> <span className="text-sm text-muted">{x.source}, {day(x.date, lang)}</span></li>)}</ul></>}</Part>
      <Part title={t("Underlying mechanisms")} basis={r.mechanisms.basis}><p>{r.mechanisms.text}</p>{r.concepts.length > 0 && <p className="text-muted">{t("Ideas that help")}{t(":")} <Concepts list={r.concepts} /></p>}</Part>
      <Part title={t("Key actors")} basis="reported">{e.actors.length ? <><p>{e.actors.join(", ")}</p><p className="text-sm text-muted">{t("Names picked out of the headlines automatically. Some may be places or titles.")}</p></> : <p className="text-muted">{t("No name could be picked out of the headlines.")}</p>}</Part>
      <Part title={t("Possible implications")} basis={r.implications.basis}>{r.implications.short.length + r.implications.long.length ? <>{r.implications.long.length > 0 && <h3>{t("Within months")}</h3>}<ul className="list-disc space-y-1 pl-5 marker:text-muted">{r.implications.short.map((x) => <li key={x}>{x}</li>)}</ul>{r.implications.long.length > 0 && <><h3>{t("Over years")}</h3><ul className="list-disc space-y-1 pl-5 marker:text-muted">{r.implications.long.map((x) => <li key={x}>{x}</li>)}</ul></>}</> : <p className="text-muted">{t("No documented mechanism fits this event, so no consequence is suggested here.")}</p>}
        {r.links.map((k) => <p key={k.key} className="text-sm text-muted">{k.type_name}{t(":")} {k.limit} <a className="link" href={k.url} target="_blank" rel="noopener noreferrer">{k.source}</a></p>)}</Part>
      <Part title={t("Different interpretations")} basis={r.interpretations.basis}><ul className="space-y-1.5">{r.interpretations.items.map((x) => <li key={x}>{x}</li>)}</ul></Part>
      <Part title={t("What to watch")} basis={r.monitor.basis}><ul className="space-y-1.5">{r.monitor.items.map((x) => <li key={x}>{x}</li>)}</ul></Part>
      <Part title={t("Further reading")}><ul className="space-y-1">{r.reading.map((x) => <li key={x.url}><a className="link" href={x.url} target="_blank" rel="noopener noreferrer">{x.title}</a> <span className="text-sm text-muted">{x.source}, {t(TYPES[x.type] ?? x.type)}</span></li>)}</ul>{r.books.length > 0 && <><h3>{t("For the wider subject")}</h3><ul className="space-y-1">{r.books.map((x) => <li key={x.key}><a className="link" href={x.url} target="_blank" rel="noopener noreferrer">{x.title}</a> <span className="text-sm text-muted">{x.authors}</span></li>)}</ul></>}</Part>
      <Part title={t("How this assessment changed")}><ol className="space-y-2">{r.history.map((h, i) => { const c = h.change as Record<string, unknown>; const ch = Object.entries(c).filter(([k, v]) => FIELD[k] && Array.isArray(v)) as [string, [string, string]][]; return <li key={i} className={cx(i > 0 && "border-t border-line pt-2")}><span className="text-sm text-muted">{moment(h.at, lang)}</span><span className="block">{c.created ? t("First stored: {s}, {e}.", { s: word("status", c.status).toLowerCase(), e: word("evidence_quality", c.evidence_quality).toLowerCase() }) : t("{n} reports now stored.", { n: Number(c.reports ?? 1) })} {ch.map(([k, [a, b]]) => t("{f}: from {a} to {b}.", { f: t(FIELD[k]), a: word(k, a).toLowerCase(), b: word(k, b).toLowerCase() })).join(" ")}</span></li>; })}</ol></Part>
    </article>
  );
}
