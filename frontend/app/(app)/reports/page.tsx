"use client";
import { useState } from "react";
import { C, Chart } from "@/components/charts";
import { Button, Empty, ErrorNote, Loading, PageHead, Section, SelectField, Tabs, Tag, TextField, useAction } from "@/components/ui";
import { download, send, useApi, useCalc } from "@/lib/api";
import { day, type Lang, money, parseNumber, today } from "@/lib/format";
import { useRefresh } from "@/lib/hooks";
import { useT } from "@/lib/i18n";
import { useQuery } from "@/lib/query";

type Block = { type: "text"; text: string } | { type: "table"; title: string; columns: string[]; rows: (string | number | null)[][]; money: number[] } | { type: "chart"; title: string; kind: "bar" | "line"; labels: string[]; series: { name: string; values: number[] }[] };
type Report = { kind: string; title: string; period: string; generated: string; blocks: Block[]; basis: string[] };
const KINDS: [string, string][] = [["monthly", "Monthly report"], ["quarterly", "Quarterly report"], ["annual", "Annual review"], ["income_expense", "Income and expense statement"], ["savings", "Savings report"], ["subscriptions", "Subscription report"], ["forecast", "Forecast report"], ["salary", "Salary comparison"], ["lifestyle", "Lifestyle simulations"], ["economic", "Economic impact"]];
const EVERY: Record<string, string> = { week: "Every week", month: "Every month", quarter: "Every quarter", year: "Every year" };
const cell = (c: string | number | null, lang: Lang) => (typeof c === "string" && /^\d{4}-\d{2}(-\d{2})?$/.test(c) ? day(c, lang) : c);
const when = (p: string, lang: Lang) => p.split(" – ").map((x) => cell(x, lang)).join(" – ");
const COLORS = [C.green, C.orange, C.blue, C.violet];

export default function Reports() {
  const { t } = useT();
  const q = useQuery();
  const tab = q.get("view") === "regular" ? "regular" : "create";
  return (
    <>
      <PageHead title={t("Reports")} intro={t("Preview a report, then export it with its tables, charts and calculation notes.")} />
      <Tabs label={t("View")} value={tab} onChange={(v) => q.set({ view: v === "create" ? null : v })} options={[["create", t("Create a report")], ["regular", t("Regular reports")]]} />
      <div className="pt-7">{tab === "create" ? <Create /> : <Regular open={q.get("report")} onOpen={(id) => q.set({ view: "regular", report: id })} />}</div>
    </>
  );
}

function Create() {
  const { t } = useT();
  const [kind, setKind] = useState("monthly");
  const [anchor, setAnchor] = useState(today());
  const [gran, setGran] = useState("month");
  const [nets, setNets] = useState("1700; 2000; 2500; 3000");
  const act = useAction();
  const dated = ["monthly", "quarterly", "annual", "income_expense"].includes(kind);
  const options = kind === "income_expense" ? { granularity: gran } : kind === "salary" ? { nets: nets.split(";").map(parseNumber).filter((x) => x && x > 0) } : {};
  const body = { kind, anchor: anchor || today(), options };
  const { data: r, error } = useCalc<Report>("/reports/preview", body);
  return (
    <>
      <div className="mb-8 flex flex-wrap items-end gap-3">
        <SelectField className="w-full sm:w-64" label={t("Report")} value={kind} onChange={setKind} options={KINDS.map(([k, l]) => [k, t(l)])} />
        {dated && <TextField label={t("Period containing")} type="date" value={anchor} onChange={setAnchor} />}
        {kind === "income_expense" && <SelectField label={t("Length")} value={gran} onChange={setGran} options={[["month", t("Month")], ["quarter", t("Quarter")], ["year", t("Year")]]} />}
        {kind === "salary" && <TextField className="w-72" label={t("Net salaries, separated by ;")} value={nets} onChange={setNets} />}
        <Exports busy={act.busy} go={(f) => act.run(() => download(`/reports/${f}`, body, `report.${f}`))} />
      </div>
      <ErrorNote text={act.error} />
      {!r ? <Loading error={error} /> : <View r={r} />}
    </>
  );
}

function View({ r }: { r: Report }) {
  const { t, lang } = useT();
  const right = (b: Extract<Block, { type: "table" }>, j: number) => b.money.includes(j) || (b.rows.length > 0 && b.rows.every((x) => typeof x[j] === "number" || (typeof x[j] === "string" && (x[j] as string).endsWith("%"))));
  return (
    <article className="max-w-4xl space-y-7"><header><h2 className="font-serif !text-[1.7rem] !font-medium">{r.title}</h2><p className="text-muted">{when(r.period, lang)}{r.period && ", "}{t("generated on")} {day(r.generated, lang)}</p></header>
          {r.blocks.map((b, i) => b.type === "text" ? <p key={i} className="max-w-[75ch] break-words">{b.text}</p> : b.type === "chart" ? b.labels.length > 0 && <Chart key={i} title={b.title} kind={b.kind} rows={b.labels.map((l, j) => ({ label: day(l, lang), ...Object.fromEntries(b.series.map((s, k) => [`s${k}`, s.values[j]])) }))} series={b.series.map((s, k) => ({ key: `s${k}`, name: s.name, color: COLORS[k % 4], dash: r.kind === "forecast" }))} /> : (
            <section key={i}><h3 className="mb-1">{b.title}</h3><div className="overflow-x-auto"><table className="data w-full"><thead><tr>{b.columns.map((c, j) => <th key={j} scope="col" className={right(b, j) ? "r" : undefined}>{c}</th>)}</tr></thead><tbody>{b.rows.map((row, k) => <tr key={k}>{row.map((c, j) => <td key={j} className={right(b, j) ? "r num" : undefined}>{typeof c === "number" && b.money.includes(j) ? money(c, { cents: true }) : cell(c, lang)}</td>)}</tr>)}</tbody></table></div></section>))}
          <footer className="border-t border-line pt-3 text-sm text-muted">{r.basis.map((x) => <p key={x}>{x}</p>)}</footer></article>
  );
}

type Regular = { frequencies: Record<string, string[]>; schedules: { id: number; kind: string; frequency: string; active: boolean; error: string; next: string | null }[]; saved: { id: number; schedule_id: number | null; opened: boolean; created_at: string; kind: string; title: string; period: string; generated: string }[] };

function Regular({ open, onOpen }: { open: string | null; onOpen: (id: string | null) => void }) {
  const { t, lang } = useT();
  const refresh = useRefresh();
  const act = useAction();
  const { data: d, error } = useApi<Regular>("/report-schedules");
  const [n, setN] = useState({ kind: "monthly", frequency: "month" });
  if (open) return <Saved id={open} onBack={() => { onOpen(null); void refresh(); }} />;
  if (!d) return <Loading error={error} />;
  const go = (f: () => Promise<unknown>) => act.run(async () => { await f(); await refresh(); });
  const name = (k: string) => t(KINDS.find(([x]) => x === k)?.[1] ?? k);
  return (
    <div className="max-w-4xl space-y-11"><ErrorNote text={act.error} />
      <Section title={t("Prepared for you regularly")} note={t("Each report covers the last complete period and is prepared as soon as that period ends. The app has to be running that day; otherwise it is prepared at the next start.")}>
        {d.schedules.length > 0 && <ul className="mb-5 divide-y divide-line border-y border-line">{d.schedules.map((s) => (
          <li key={s.id} className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 py-3"><div><p className="font-medium">{name(s.kind)}</p><p className="text-sm text-muted">{t(EVERY[s.frequency])}. {s.active ? s.next && <>{t("Next")}{t(":")} {day(s.next, lang)}</> : t("Paused")}</p>{s.error && <p className="text-sm text-red">{t("The last attempt failed. It will be tried again.")}</p>}</div>
            <div className="-ml-3 sm:ml-0"><Button look="quiet" onClick={() => go(() => send("PATCH", `/report-schedules/${s.id}?active=${!s.active}`))}>{s.active ? t("Pause") : t("Resume")}</Button><Button look="quiet" onClick={() => go(() => send("DELETE", `/report-schedules/${s.id}`))}>{t("Stop")}</Button></div></li>))}</ul>}
        <form className="flex flex-wrap items-end gap-3" onSubmit={(e) => { e.preventDefault(); go(() => send("POST", "/report-schedules", n)); }}>
          <SelectField className="w-full sm:w-64" label={t("Report")} value={n.kind} onChange={(kind) => setN({ kind, frequency: d.frequencies[kind].includes(n.frequency) ? n.frequency : d.frequencies[kind][0] })} options={KINDS.map(([k, l]) => [k, t(l)])} />
          <SelectField label={t("How often")} value={n.frequency} onChange={(frequency) => setN({ ...n, frequency })} options={d.frequencies[n.kind].map((f) => [f, t(EVERY[f])])} />
          <Button type="submit" look="main" busy={act.busy}>{t("Prepare regularly")}</Button>
        </form>
        <p className="mt-2 text-sm text-muted">{t("The first one is prepared at once.")}</p>
      </Section>
      <Section title={t("Prepared reports")} note={t("Kept as they were on the day. Correcting a transaction later does not change them.")}>
        {!d.saved.length ? <Empty title={t("No report yet")} text={t("Choose a report above and it will appear here.")} /> : <ul className="divide-y divide-line border-y border-line">{d.saved.map((r) => (
          <li key={r.id} className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 py-3"><div><button type="button" className="text-left font-medium hover:underline" onClick={() => onOpen(String(r.id))}>{r.title}</button>{!r.opened && <span className="ml-2"><Tag tone="good">{t("New")}</Tag></span>}<p className="text-sm text-muted">{when(r.period, lang)}{r.period && ", "}{t("generated on")} {day(r.generated, lang)}</p></div>
            <Button look="quiet" className="-ml-3 sm:ml-0" aria-label={t("Delete {x}", { x: `${r.title}, ${when(r.period, lang)}` })} onClick={() => go(() => send("DELETE", `/saved-reports/${r.id}`))}>{t("Delete")}</Button></li>))}</ul>}
      </Section>
    </div>
  );
}

function Saved({ id, onBack }: { id: string; onBack: () => void }) {
  const { t } = useT();
  const act = useAction();
  const { data: r, error } = useApi<Report>(`/saved-reports/${id}`);
  return (
    <><div className="mb-7 flex flex-wrap items-center justify-between gap-3"><Button look="quiet" className="-ml-2" onClick={onBack}>{t("Back to regular reports")}</Button><Exports busy={act.busy} go={(f) => act.run(() => download(`/saved-reports/${id}/${f}`, null, `report.${f}`))} /></div><ErrorNote text={act.error} />
      {!r ? <Loading error={error} /> : <View r={r} />}</>
  );
}

function Exports({ busy, go }: { busy: boolean; go: (f: string) => void }) {
  return <div className="flex gap-2">{(["pdf", "xlsx", "csv"] as const).map((f) => <Button key={f} look={f === "pdf" ? "main" : "plain"} busy={busy} onClick={() => go(f)}>{{ pdf: "PDF", xlsx: "Excel", csv: "CSV" }[f]}</Button>)}</div>;
}
