"use client";
import { useState } from "react";
import { C, Chart } from "@/components/charts";
import { Button, Empty, ErrorNote, Figure, Loading, NumberField, PageHead, PercentField, ProvenanceKey, Section, Slider, TextField, cx } from "@/components/ui";
import { useApi, useCalc } from "@/lib/api";
import { day, money, num, percent } from "@/lib/format";
import { useT } from "@/lib/i18n";
import type { Recurring } from "@/lib/types";

type Name = "conservative" | "realistic" | "optimistic";
type Assume = { income_growth: number; expense_growth: number; variable_factor: number; unexpected_monthly: number; savings_yield: number };
type Decision = { label: string; month: number; monthly: number; one_off: number };
type Scenario = { assumptions: Assume; path: { month: string; income: number; expense: number; net: number; balance: number }[]; end_balance: number; goes_negative: string | null; year_income: number; year_expense: number; year_net: number; decision_effect: number; without_decisions: number[] | null };
type Forecast = {
  baseline: { months: number; income: number; fixed: number; variable: number; from?: string; to?: string }; start_balance: number; inflation: number; enough_history: boolean; scenarios: Record<Name, Scenario>; band: { low: number; high: number }[] | null; today: string;
  inflation_source: { value: number; period: string; source: string; url: string };
  emergency: { essential_monthly: number; target: number; liquid: number; gap: number; months_covered: number | null; runway_full: number | null; months_to_fill: number | null; basis_months: number };
};
const NAMES: [Name, string, string][] = [["conservative", "Conservative", C.orange], ["realistic", "Realistic", C.green], ["optimistic", "Optimistic", C.blue]];

export default function Planning() {
  const { t, lang } = useT();
  const [months, setMonths] = useState(24);
  const [em, setEm] = useState(3);
  const [over, setOver] = useState<Partial<Record<Name, Assume>>>({});
  const [decisions, setDecisions] = useState<Decision[]>([]);
  const { data: f, error } = useCalc<Forecast>("/forecast", { months, emergency_months: em, overrides: over, decisions });
  const { data: pat } = useApi<{ recurring: Recurring[] }>("/patterns");
  if (!f) return <Loading error={error} />;
  const set = (n: Name, k: keyof Assume, v: number | null) => setOver({ ...over, [n]: { ...f.scenarios[n].assumptions, [k]: v ?? 0 } });
  const edit = (i: number, d: Partial<Decision>) => setDecisions(decisions.map((x, j) => (j === i ? { ...x, ...d } : x)));
  const r = f.scenarios.realistic;
  const rows = [{ label: t("Today"), conservative: f.start_balance, realistic: f.start_balance, optimistic: f.start_balance, base: f.start_balance, band: [f.start_balance, f.start_balance] as [number, number] },
    ...r.path.map((p, i) => ({ label: day(p.month, lang), conservative: f.scenarios.conservative.path[i].balance, realistic: p.balance, optimistic: f.scenarios.optimistic.path[i].balance, base: r.without_decisions?.[i] ?? null, band: f.band ? ([f.band[i].low, f.band[i].high] as [number, number]) : null }))];
  const rec = pat?.recurring.filter((x) => x.active) ?? [];
  return (
    <>
      <PageHead title={t("Financial planning")} intro={t("Three calculations of where your cash and savings could go. They extend your past months under stated assumptions and are not guarantees.")} />
      {!f.enough_history && <div className="mb-6"><Empty title={t("Not enough history yet")} text={t("Forecasts need three full months of transactions. What you see below uses the {n} available.", { n: f.baseline.months })} /></div>}
      <ErrorNote text={error?.message} />
      <div className="mb-4 max-w-sm"><Slider label={t("How far ahead")} value={months} min={3} max={120} onChange={setMonths} format={(v) => (v % 12 === 0 ? t("{n} years", { n: v / 12 }) : t("{n} months", { n: v }))} /></div>
      <Chart title={t("Projected cash and savings")} rows={rows} height={330}
        series={[{ key: "realistic", name: t("Realistic"), color: C.green, dash: true }, { key: "conservative", name: t("Conservative"), color: C.orange, dash: true }, { key: "optimistic", name: t("Optimistic"), color: C.blue, dash: true }, ...(decisions.length ? [{ key: "base", name: t("Realistic without your decisions"), color: C.violet }] : [])]}
        band={f.band ? { key: "band", name: t("8 in 10 simulated outcomes") } : undefined}
        note={f.band ? t("The shaded band replays the ups and downs of your own past months 2 000 times around the realistic line. 8 in 10 of those runs stay inside it. It cannot foresee events that never happened to you.") : t("An uncertainty band appears once you have six full months of history.")} />

      <Section title={t("Assumptions")} className="mt-10" aside={Object.keys(over).length > 0 && <Button look="quiet" onClick={() => setOver({})}>{t("Restore defaults")}</Button>}
        note={t("Starting point: {i} income, {f} fixed and {v} variable spending per month, the medians of {n} full months.", { i: money(f.baseline.income), f: money(f.baseline.fixed), v: money(f.baseline.variable), n: f.baseline.months })}>
        <div className="grid gap-4 lg:grid-cols-3">{NAMES.map(([n, label, color]) => {
          const s = f.scenarios[n];
          return (
            <div key={n} className="panel space-y-3">
              <div className="flex items-baseline justify-between border-b-2 pb-2" style={{ borderColor: color }}><h3>{t(label)}</h3><Figure className="text-lg font-semibold" f={{ value: s.end_balance, kind: "projection", how: "starting balance + every projected month", unit: "eur" }} /></div>
              <p className="text-sm text-muted">{t("First year: {a} in, {b} out, {c} kept.", { a: money(s.year_income), b: money(s.year_expense), c: money(s.year_net) })}</p>
              {s.goes_negative && <p className="text-sm text-red">{t("Runs out in {m}.", { m: day(s.goes_negative, lang) })}</p>}
              <div className="grid grid-cols-2 gap-3">
                <PercentField label={t("Income growth, yearly")} value={s.assumptions.income_growth} onChange={(v) => set(n, "income_growth", v)} />
                <PercentField label={t("Price growth, yearly")} value={s.assumptions.expense_growth} onChange={(v) => set(n, "expense_growth", v)} />
                <PercentField label={t("Variable spending level")} value={s.assumptions.variable_factor} onChange={(v) => set(n, "variable_factor", v)} />
                <NumberField label={t("Unexpected, monthly")} value={s.assumptions.unexpected_monthly} onChange={(v) => set(n, "unexpected_monthly", v)} />
                <PercentField label={t("Return on savings")} value={s.assumptions.savings_yield} onChange={(v) => set(n, "savings_yield", v)} />
              </div>
            </div>);
        })}</div>
        <p className="mt-3 text-sm text-muted">{t("Default price growth builds on French inflation of {p} ({m}).", { p: percent(f.inflation_source.value, 1), m: day(f.inflation_source.period, lang) })} <a className="link" href={f.inflation_source.url} target="_blank" rel="noopener noreferrer">{f.inflation_source.source}</a></p>
      </Section>

      <Section title={t("Your decisions")} className="mt-10" note={t("Add a change and see its effect on every line above. Costs are negative, gains positive.")}
        aside={<Button onClick={() => setDecisions([...decisions, { label: "", month: 1, monthly: 0, one_off: 0 }])}>{t("Add a decision")}</Button>}>
        {!decisions.length && <p className="text-muted">{t("For example a raise of +150 per month from the sixth month, or a one-off purchase of −1 500.")}</p>}
        <ul className="space-y-3">{decisions.map((d, i) => (
          <li key={i} className="grid items-end gap-3 sm:grid-cols-[2fr_1fr_1fr_1fr_auto]">
            <TextField label={t("Decision")} value={d.label} onChange={(v) => edit(i, { label: v })} maxLength={120} />
            <NumberField label={t("Starts in month")} suffix="" value={d.month} onChange={(v) => edit(i, { month: Math.min(Math.max(Math.round(v ?? 1), 1), 120) })} />
            <NumberField label={t("Each month")} value={d.monthly} onChange={(v) => edit(i, { monthly: v ?? 0 })} />
            <NumberField label={t("One time")} value={d.one_off} onChange={(v) => edit(i, { one_off: v ?? 0 })} />
            <Button look="quiet" onClick={() => setDecisions(decisions.filter((_, j) => j !== i))}>{t("Remove")}</Button>
          </li>))}</ul>
        {decisions.length > 0 && <p className="mt-4">{t("After {n} months, these decisions change the realistic balance by", { n: months })} <Figure className="font-semibold" sign f={{ value: r.decision_effect, kind: "projection", how: "balance with decisions − balance without them", unit: "eur" }} />.</p>}
      </Section>

      <div className="mt-10 grid gap-10 lg:grid-cols-2">
        <Section title={t("Emergency fund")}>
          <Slider label={t("Months of essential spending to cover")} value={em} min={1} max={12} step={0.5} onChange={setEm} format={(v) => num(v, 1)} />
          <table className="data mt-3 w-full"><tbody>
            <tr><td>{t("Essential spending per month")}</td><td className="r"><Figure f={{ value: f.emergency.essential_monthly, kind: "recorded", how: `average over ${f.emergency.basis_months} full months`, unit: "eur" }} /></td></tr>
            <tr><td>{t("Fund needed")}</td><td className="r"><Figure f={{ value: f.emergency.target, kind: "estimate", how: "essential spending × months to cover", unit: "eur" }} /></td></tr>
            <tr><td>{t("Available today")}</td><td className="r"><Figure f={{ value: f.emergency.liquid, kind: "recorded", how: "current + savings accounts", unit: "eur" }} /></td></tr>
            <tr className="font-medium"><td>{f.emergency.gap > 0 ? t("Still missing") : t("Months covered")}</td><td className="r">{f.emergency.gap > 0 ? money(f.emergency.gap) : num(f.emergency.months_covered, 1)}</td></tr>
            {f.emergency.gap > 0 && f.emergency.months_to_fill !== null && <tr><td>{t("Months to fill it at your average savings")}</td><td className="r">{num(f.emergency.months_to_fill, 1)}</td></tr>}
          </tbody></table>
        </Section>
        <Section title={t("Expected recurring payments")} note={t("Detected in your history.")}>
          {!rec.length ? <p className="text-muted">{t("None detected yet.")}</p> : <table className="data w-full"><tbody>{rec.map((x) => <tr key={x.key + x.direction}><td>{x.name}<span className="block text-sm text-muted">{t(x.cadence)}, {t("next")} {day(x.next, lang)}</span></td><td className={cx("r num", x.direction === "in" && "text-green-ink")}>{money(x.direction === "in" ? x.amount : -x.amount, { cents: true, sign: x.direction === "in" })}</td></tr>)}</tbody></table>}
        </Section>
      </div>
      <div className="mt-10"><ProvenanceKey /></div>
    </>
  );
}
