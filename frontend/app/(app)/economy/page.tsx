"use client";
import { useState } from "react";
import { C, Chart } from "@/components/charts";
import { EventMeta, FreshnessLine, type EventItem, type Freshness, SourcesPanel } from "@/components/events";
import { Button, cx, Empty, ErrorNote, Figure, Loading, NumberField, PageHead, PercentField, Segmented, SelectField, Slider, Source, Tabs, Tag, useAction } from "@/components/ui";
import { send, useApi, useCalc } from "@/lib/api";
import { day, money, num, percent } from "@/lib/format";
import { useRefresh } from "@/lib/hooks";
import { useT } from "@/lib/i18n";
import type { Kind } from "@/lib/types";

type Impact = { relevance: { score: number; level: "high" | "moderate" | "low"; factors: { label: string; points: number; max: number; detail: string }[] }; what: string; scope: string; why: string; indicators: string[]; income: string; expenses: string; power: string; employment: string; savings: string; monitor: string; your_numbers: string; confidence: string };
type News = { items: (EventItem & { impact: Impact; state: string })[]; counts: Record<string, number>; freshness: Freshness; topics: Record<string, string> };
type Ind = { key: string; group: string; name: string; unit: string; frequency: string; source: string; url: string; status: string; error: string; last_success: string | null; projected_from: number | null; latest: { period: string; value: number; projection: boolean } | null; previous: { period: string; value: number } | null; points: [string, number][] };
type Tab = "news" | "indicators" | "whatif" | "sources";
const LEVEL = { high: ["High relevance", "watch"], moderate: ["Moderate relevance", "good"], low: ["Low relevance", "note"] } as const;

export default function Economy() {
  const { t } = useT();
  const [tab, setTab] = useState<Tab>("news");
  return (
    <>
      <PageHead title={t("Economic intelligence")} intro={t("What is happening in the economy, and what it touches in your own budget.")} />
      <Tabs label={t("View")} value={tab} onChange={setTab} options={[["news", t("Developments")], ["indicators", t("Indicators")], ["whatif", t("What if")], ["sources", t("Sources")]]} />
      <div className="pt-7">{tab === "news" && <Developments />}{tab === "indicators" && <Indicators />}{tab === "whatif" && <WhatIf />}{tab === "sources" && <SourcesPanel />}</div>
    </>
  );
}

function Developments() {
  const { t } = useT();
  const refresh = useRefresh();
  const act = useAction();
  const [f, setF] = useState({ days: "30", level: "", topic: "" });
  const { data: d, error } = useApi<News>(`/economy/news?days=${f.days}&level=${f.level}&topic=${f.topic}`);
  if (!d) return <Loading error={error} />;
  const reload = () => act.run(async () => { await send("POST", "/news/refresh"); await refresh(); });
  return (
    <>
      <div className="mb-3 flex flex-wrap items-end gap-3">
        <SelectField label={t("Period")} value={f.days} onChange={(v) => setF({ ...f, days: v })} options={[["1", t("Last 24 hours")], ["7", t("Last 7 days")], ["30", t("Last 30 days")], ["365", t("Last year")]]} />
        <SelectField label={t("Relevance")} value={f.level} onChange={(v) => setF({ ...f, level: v })} options={[["", t("All")], ["high", t("High")], ["moderate", t("Moderate")], ["low", t("Low")]]} />
        <SelectField label={t("Topic")} value={f.topic} onChange={(v) => setF({ ...f, topic: v })} options={[["", t("All")], ...Object.entries(d.topics)]} />
        <Button busy={act.busy} onClick={reload}>{act.busy ? t("Fetching sources") : t("Refresh sources")}</Button>
      </div>
      <FreshnessLine f={d.freshness} /><ErrorNote text={act.error} />
      <p className="mb-6 mt-2 max-w-[75ch] text-sm text-muted">{t("Relevance measures how much a subject touches your budget, goals and location. It is not the probability that you lose money. The analysis applies written rules to the subject of the article; it does not read between the lines.")}</p>
      {!d.items.length ? <Empty title={d.freshness.articles ? t("Nothing matches these filters") : t("No news has been fetched yet")} text={d.freshness.articles ? t("Try a longer period or another topic.") : t("Fetch the configured public feeds. Nothing about you is sent to them.")}><Button look="main" busy={act.busy} onClick={reload}>{t("Refresh sources")}</Button></Empty> : (
        <ul className="divide-y divide-line border-y border-line">{d.items.map((e) => <Development key={e.id} e={e} />)}</ul>)}
    </>
  );
}

function Development({ e }: { e: News["items"][number] }) {
  const { t } = useT();
  const refresh = useRefresh();
  const i = e.impact;
  const rows: [string, string][] = [["Why it matters", i.why], ["Your income", i.income], ["Your expenses", i.expenses], ["Your purchasing power", i.power], ["Employment", i.employment], ["Savings and goals", i.savings], ["What to watch next", i.monitor]];
  return (
    <li className="py-5">
      <div className="flex flex-wrap items-start justify-between gap-2"><h2 className="min-w-0 flex-1 basis-72 font-serif text-[1.25rem] !font-medium leading-snug"><a href={e.articles[0].url} target="_blank" rel="noopener noreferrer" className="hover:underline">{e.title}</a></h2><Tag tone={LEVEL[i.relevance.level][1]}>{t(LEVEL[i.relevance.level][0])}</Tag></div>
      <EventMeta e={e} />
      {e.summary && <p className="mt-2 line-clamp-3 max-w-[75ch] text-muted">{e.summary}</p>}
      {i.your_numbers && <p className="mt-2 max-w-[75ch]">{i.your_numbers}</p>}
      <details className="mt-2"><summary className="w-fit text-muted hover:text-ink">{t("What it could change for you")}</summary>
        <dl className="mt-3 max-w-[75ch] space-y-2">{rows.filter(([, v]) => v).map(([l, v]) => <div key={l} className="grid gap-x-4 sm:grid-cols-[11rem_1fr]"><dt className="text-muted">{t(l)}</dt><dd>{v}</dd></div>)}
          <div className="grid gap-x-4 sm:grid-cols-[11rem_1fr]"><dt className="text-muted">{t("Scope")}</dt><dd>{i.scope}</dd></div><div className="grid gap-x-4 sm:grid-cols-[11rem_1fr]"><dt className="text-muted">{t("Confidence")}</dt><dd>{t(`conf_${i.confidence}`)}</dd></div>
          <div className="grid gap-x-4 sm:grid-cols-[11rem_1fr]"><dt className="text-muted">{t("Score")}</dt><dd><span className="num">{i.relevance.score}/100</span><ul className="mt-1 text-sm text-muted">{i.relevance.factors.map((f) => <li key={f.label}>{f.label}: {num(f.points)} / {f.max}{f.detail && ` (${f.detail})`}</li>)}</ul></dd></div></dl>
        <div className="-ml-2 mt-2 flex gap-1"><Button look="quiet" onClick={async () => { await send("PUT", `/events/${e.id}/state`, { state: e.state === "following" ? "new" : "following" }); await refresh(); }}>{e.state === "following" ? t("Stop following") : t("Follow")}</Button><Button look="quiet" onClick={async () => { await send("PUT", `/events/${e.id}/state`, { state: "dismissed" }); await refresh(); }}>{t("Not relevant to me")}</Button></div>
      </details>
    </li>
  );
}

function fmtInd(v: number, unit: string) {
  if (unit.startsWith("%")) return `${num(v, 2)} %`;
  return num(v, Math.abs(v) < 10 ? 4 : 1);
}

function period(p: string, f: string, lang: "en" | "fr") {
  if (f === "annual") return p.slice(0, 4);
  if (f === "quarterly") return `${lang === "fr" ? "T" : "Q"}${Math.ceil(Number(p.slice(5, 7)) / 3)} ${p.slice(0, 4)}`;
  return day(p, lang, f === "monthly" ? "month" : "short");
}

function Indicators() {
  const { t, lang } = useT();
  const refresh = useRefresh();
  const act = useAction();
  const { data: d, error } = useApi<Ind[]>("/indicators");
  const [sel, setSel] = useState("hicp_fr");
  if (!d) return <Loading error={error} />;
  const i = d.find((x) => x.key === sel) ?? d[0];
  const reload = () => act.run(async () => { await send("POST", "/indicators/refresh"); await refresh(); });
  const any = d.some((x) => x.latest);
  return (
    <>
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3"><p className="max-w-[70ch] text-sm text-muted">{t("Official statistics, stored with their reference period. None of these is live: each shows how often its source publishes.")}</p><Button busy={act.busy} onClick={reload}>{act.busy ? t("Fetching sources") : t("Refresh indicators")}</Button></div><ErrorNote text={act.error} />
      {!any ? <Empty title={t("No indicator has been downloaded yet")} text={t("They come from Eurostat, the ECB, the World Bank, the OECD and the IMF, without any key.")}><Button look="main" busy={act.busy} onClick={reload}>{t("Refresh indicators")}</Button></Empty> : (
        <div className="grid gap-8 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
          <div className="overflow-x-auto"><table className="data w-full"><thead><tr><th scope="col">{t("Indicator")}</th><th scope="col" className="r">{t("Latest")}</th><th scope="col" className="r">{t("Before")}</th><th scope="col" className="r hidden sm:table-cell">{t("Period")}</th></tr></thead><tbody>{d.map((x) => (
            <tr key={x.key} className={cx(x.key === i.key && "bg-panel")}><td><button type="button" aria-pressed={x.key === i.key} className="text-left hover:underline" onClick={() => setSel(x.key)}>{x.name}</button><span className="block text-sm text-muted">{t(`freq_${x.frequency}`)}{x.latest?.projection && <>. {t("IMF projection")}</>}{x.status === "error" && <span className="text-red">. {t("Last fetch failed")}</span>}</span></td><td className="r num font-medium">{x.latest ? fmtInd(x.latest.value, x.unit) : "–"}</td><td className="r num text-muted">{x.previous ? fmtInd(x.previous.value, x.unit) : "–"}</td><td className="r hidden text-muted sm:table-cell">{x.latest && period(x.latest.period, x.frequency, lang)}</td></tr>))}</tbody></table></div>
          <div className="xl:sticky xl:top-8 xl:self-start"><Chart title={i.name} zero={false} fmt={(v) => fmtInd(v, i.unit)} rows={i.points.map(([p, v], k) => { const year = Number(p.slice(0, 4)); const from = i.projected_from ?? Infinity; const next = i.points[k + 1]; return { label: period(p, i.frequency, lang), v: year < from ? v : null, p: year >= from || (next && Number(next[0].slice(0, 4)) >= from) ? v : null }; })} series={[{ key: "v", name: i.projected_from ? t("Published figure") : t(i.unit), color: C.green }, ...(i.projected_from ? [{ key: "p", name: t("IMF projection"), color: C.orange, dash: true }] : [])]} note={<>{i.projected_from && <>{t("From {y} on, these are projections by the IMF, not results.", { y: i.projected_from })}<br /></>}<Source name={i.source} url={i.url} /><br />{t("Last updated here")}{t(":")} {day(i.last_success, lang)}. {t("Unit")}{t(":")} {t(i.unit)}.{i.error && <span className="block text-red">{i.error}</span>}</>} /></div>
        </div>)}
    </>
  );
}

type Result = { basis_months: number; before: { income: number; expense: number; net: number }; after: { income: number; expense: number; net: number }; monthly_change: number; annual_change: number; months_of_reserve: number | null; real_income: number | null; liquid: number; calc: string; notes: string[] };
type WK = "inflation" | "rent" | "currency" | "job_loss" | "pay_and_prices";

function WhatIf() {
  const { t } = useT();
  const [k, setK] = useState<WK>("inflation");
  const [v, setV] = useState({ inflation: 0.05, rent: 0.1, currency: -0.08, pay: 0.05, expenses: 0.03, benefit: 1200, cut: 0.5, import_share: 0.15, pass_through: 0.4 });
  const value = { inflation: v.inflation, rent: v.rent, currency: v.currency, job_loss: 0, pay_and_prices: v.pay }[k];
  const { data: r, error } = useCalc<Result>("/economy/scenario", { kind: k, value, expenses: v.expenses, benefit: v.benefit, cut: v.cut, import_share: v.import_share, pass_through: v.pass_through });
  const fig = (value: number, how: string, kind: Kind = "projection") => ({ value, kind, how, unit: "eur" });
  const pc = (x: number) => percent(x, 1, true);
  return (
    <div className="space-y-7">
      <Segmented label={t("Scenario")} value={k} onChange={setK} options={[["inflation", t("Inflation changes")], ["rent", t("Rent changes")], ["currency", t("The euro moves")], ["job_loss", t("I lose my job")], ["pay_and_prices", t("Pay and prices both move")]]} />
      <div className="grid gap-10 lg:grid-cols-[minmax(0,22rem)_minmax(0,1fr)]">
        <div className="space-y-5">
          {k === "inflation" && <Slider label={t("Inflation over one year")} value={v.inflation} min={0} max={0.15} step={0.005} onChange={(x) => setV({ ...v, inflation: x })} format={pc} />}
          {k === "rent" && <Slider label={t("Rent change")} value={v.rent} min={-0.2} max={0.5} step={0.01} onChange={(x) => setV({ ...v, rent: x })} format={pc} />}
          {k === "currency" && <><Slider label={t("Euro against the dollar")} value={v.currency} min={-0.3} max={0.3} step={0.01} onChange={(x) => setV({ ...v, currency: x })} format={pc} /><PercentField label={t("Share of goods priced in dollars")} value={v.import_share} onChange={(x) => setV({ ...v, import_share: Math.min(Math.max(x ?? 0, 0), 1) })} /><PercentField label={t("Part of the change that reaches shop prices")} value={v.pass_through} onChange={(x) => setV({ ...v, pass_through: Math.min(Math.max(x ?? 0, 0), 1) })} /></>}
          {k === "job_loss" && <><NumberField label={t("Unemployment benefit, monthly")} value={v.benefit} onChange={(x) => setV({ ...v, benefit: Math.max(x ?? 0, 0) })} hint={t("Use the France Travail simulator for your own amount.")} /><Slider label={t("Cut in non-essential spending")} value={v.cut} min={0} max={1} step={0.05} onChange={(x) => setV({ ...v, cut: x })} format={(x) => percent(x)} /></>}
          {k === "pay_and_prices" && <><Slider label={t("Pay change")} value={v.pay} min={-0.2} max={0.3} step={0.005} onChange={(x) => setV({ ...v, pay: x })} format={pc} /><Slider label={t("Change in expenses")} value={v.expenses} min={-0.2} max={0.3} step={0.005} onChange={(x) => setV({ ...v, expenses: x })} format={pc} /></>}
          <p className="text-sm text-muted">{t("This is a hypothetical you control, not a forecast of what will happen.")}</p>
        </div>
        {!r ? <Loading error={error} /> : !r.basis_months ? <Empty title={t("Not enough data")} text={t("This needs at least one full month of transactions.")} /> : (
          <div><p className="max-w-[40rem] font-serif text-[1.6rem] leading-[1.45]">{t("You would keep")} <Figure className="font-medium" f={fig(r.after.net, "income after − expenses after")} /> {t("each month instead of")} <Figure f={fig(r.before.net, "average income − average spending", "recorded")} />{Math.abs(r.annual_change) >= 1 && <>, {t("a difference of")} <Figure sign f={fig(r.annual_change, "12 × monthly change")} /> {t("over a year")}</>}.{" "}
            {r.months_of_reserve !== null && t("Your reserve would last {n} months.", { n: num(r.months_of_reserve, 1) })}{r.real_income !== null && <> {t("Your income would buy what")} <Figure f={fig(r.real_income, "income ÷ (1 + inflation)")} /> {t("buys today.")}</>}</p>
            <table className="data mt-6 w-full max-w-2xl"><thead><tr><th scope="col">{t("Per month")}</th><th scope="col" className="r">{t("Now")}</th><th scope="col" className="r">{t("Then")}</th></tr></thead><tbody>{(["income", "expense", "net"] as const).map((x) => <tr key={x} className={x === "net" ? "font-semibold" : undefined}><td>{t({ income: "Income", expense: "Expenses", net: "Net saved" }[x])}</td><td className="r">{money(r.before[x])}</td><td className="r">{money(r.after[x])}</td></tr>)}</tbody></table>
            <div className="mt-4 max-w-2xl space-y-1 text-sm text-muted">{r.notes.map((n) => <p key={n}>{n}</p>)}<p>{t("Calculation")}{t(":")} <span className="num whitespace-normal">{r.calc}</span></p><p>{t("Based on averages over {n} full months.", { n: r.basis_months })}</p></div></div>)}
      </div>
    </div>
  );
}
