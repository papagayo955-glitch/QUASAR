"use client";
import { useState } from "react";
import { C, Chart } from "@/components/charts";
import { Button, ErrorNote, Loading, PageHead, SelectField, TextField, useAction } from "@/components/ui";
import { download, useCalc } from "@/lib/api";
import { day, money, parseNumber, today } from "@/lib/format";
import { useT } from "@/lib/i18n";

type Block = { type: "text"; text: string } | { type: "table"; title: string; columns: string[]; rows: (string | number | null)[][]; money: number[] } | { type: "chart"; title: string; kind: "bar" | "line"; labels: string[]; series: { name: string; values: number[] }[] };
type Report = { title: string; period: string; generated: string; blocks: Block[]; basis: string[] };
const KINDS: [string, string][] = [["monthly", "Monthly report"], ["quarterly", "Quarterly report"], ["annual", "Annual review"], ["income_expense", "Income and expense statement"], ["savings", "Savings report"], ["subscriptions", "Subscription report"], ["forecast", "Forecast report"], ["salary", "Salary comparison"], ["lifestyle", "Lifestyle simulations"], ["economic", "Economic impact"]];
const COLORS = [C.green, C.orange, C.blue, C.violet];

export default function Reports() {
  const { t, lang } = useT();
  const [kind, setKind] = useState("monthly");
  const [anchor, setAnchor] = useState(today());
  const [gran, setGran] = useState("month");
  const [nets, setNets] = useState("1700; 2000; 2500; 3000");
  const act = useAction();
  const dated = ["monthly", "quarterly", "annual", "income_expense"].includes(kind);
  const options = kind === "income_expense" ? { granularity: gran } : kind === "salary" ? { nets: nets.split(";").map(parseNumber).filter((x) => x && x > 0) } : {};
  const body = { kind, anchor: anchor || today(), options };
  const { data: r, error } = useCalc<Report>("/reports/preview", body);
  const cellText = (c: string | number | null) => (typeof c === "string" && /^\d{4}-\d{2}(-\d{2})?$/.test(c) ? day(c, lang) : c);
  const right = (b: Extract<Block, { type: "table" }>, j: number) => b.money.includes(j) || (b.rows.length > 0 && b.rows.every((x) => typeof x[j] === "number" || (typeof x[j] === "string" && (x[j] as string).endsWith("%"))));
  return (
    <>
      <PageHead title={t("Reports")} intro={t("Preview a report, then export it with its tables, charts and calculation notes.")} />
      <div className="mb-8 flex flex-wrap items-end gap-3">
        <SelectField className="w-full sm:w-64" label={t("Report")} value={kind} onChange={setKind} options={KINDS.map(([k, l]) => [k, t(l)])} />
        {dated && <TextField label={t("Period containing")} type="date" value={anchor} onChange={setAnchor} />}
        {kind === "income_expense" && <SelectField label={t("Length")} value={gran} onChange={setGran} options={[["month", t("Month")], ["quarter", t("Quarter")], ["year", t("Year")]]} />}
        {kind === "salary" && <TextField className="w-72" label={t("Net salaries, separated by ;")} value={nets} onChange={setNets} />}
        <div className="flex gap-2">{(["pdf", "xlsx", "csv"] as const).map((f) => <Button key={f} look={f === "pdf" ? "main" : "plain"} busy={act.busy} onClick={() => act.run(() => download(`/reports/${f}`, body, `report.${f}`))}>{{ pdf: "PDF", xlsx: "Excel", csv: "CSV" }[f]}</Button>)}</div>
      </div>
      <ErrorNote text={act.error} />
      {!r ? <Loading error={error} /> : (
        <article className="max-w-4xl space-y-7"><header><h2 className="font-serif !text-[1.7rem] !font-medium">{r.title}</h2><p className="text-muted">{cellText(r.period)}{r.period && ", "}{t("generated on")} {day(r.generated, lang)}</p></header>
          {r.blocks.map((b, i) => b.type === "text" ? <p key={i} className="max-w-[75ch] break-words">{b.text}</p> : b.type === "chart" ? b.labels.length > 0 && <Chart key={i} title={b.title} kind={b.kind} rows={b.labels.map((l, j) => ({ label: day(l, lang), ...Object.fromEntries(b.series.map((s, k) => [`s${k}`, s.values[j]])) }))} series={b.series.map((s, k) => ({ key: `s${k}`, name: s.name, color: COLORS[k % 4], dash: kind === "forecast" }))} /> : (
            <section key={i}><h3 className="mb-1">{b.title}</h3><div className="overflow-x-auto"><table className="data w-full"><thead><tr>{b.columns.map((c, j) => <th key={j} scope="col" className={right(b, j) ? "r" : undefined}>{c}</th>)}</tr></thead><tbody>{b.rows.map((row, k) => <tr key={k}>{row.map((c, j) => <td key={j} className={right(b, j) ? "r num" : undefined}>{typeof c === "number" && b.money.includes(j) ? money(c, { cents: true }) : cellText(c)}</td>)}</tr>)}</tbody></table></div></section>))}
          <footer className="border-t border-line pt-3 text-sm text-muted">{r.basis.map((x) => <p key={x}>{x}</p>)}</footer></article>)}
    </>
  );
}
