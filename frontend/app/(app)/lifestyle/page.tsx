"use client";
import { useDeferredValue, useState } from "react";
import { C, Chart } from "@/components/charts";
import { Button, cx, ErrorNote, Figure, Loading, NumberField, PageHead, ProvenanceKey, Section, SelectField, Slider, Tag, TextField, useAction } from "@/components/ui";
import { send, useApi, useCalc } from "@/lib/api";
import { money, num, percent } from "@/lib/format";
import { useCategories, useRefresh } from "@/lib/hooks";
import { useT } from "@/lib/i18n";
import type { Fig } from "@/lib/types";

type Change = { category: string; label: string; monthly: number; replaces: boolean };
type Sim = { name: string; upfront: number; changes: Change[]; income_change: number; loan_amount: number; loan_rate: number; loan_months: number; save_amount: number; save_months: number; buffer_months: number; opportunity_yield: number; horizon_years: number; manual_income: number | null; manual_expense: number | null };
type Result = { verdict: string; checks: { key: string; state: "ok" | "warn" | "fail" | "unknown"; text: string }[]; lines: { category: string; new: number; replaced: number; delta: number }[]; current_by_category: Record<string, number>; basis: { recorded: boolean; months: number }; figures: Record<string, Fig>; goal_effects: { id: number; name: string; before_months: number | null; after_months: number | null; delay_months: number | null; stops: boolean }[]; path: { month: number; with: number; without: number }[] };
type Saved = { id: number; name: string; data: Sim; result: Result };

const EMPTY: Sim = { name: "", upfront: 0, changes: [], income_change: 0, loan_amount: 0, loan_rate: 0.04, loan_months: 0, save_amount: 0, save_months: 0, buffer_months: 3, opportunity_yield: 0.02, horizon_years: 5, manual_income: null, manual_expense: null };
const ch = (category: string, monthly: number, replaces = false): Change => ({ category, label: "", monthly, replaces });
const TEMPLATES: [string, string, Partial<Sim>][] = [
  ["move", "Move to a new apartment", { upfront: 1100, changes: [ch("rent", 1100, true)] }],
  ["car", "Buy a car", { upfront: 12000, loan_amount: 9000, loan_rate: 0.05, loan_months: 48, changes: [ch("transport", 180), ch("insurance", 60)] }],
  ["trip", "Take a trip", { upfront: 2800 }], ["buy", "Buy a laptop", { upfront: 1500 }], ["save", "Save an amount by a date", { save_amount: 10000, save_months: 18 }],
  ["alone", "Live on my own", { upfront: 2000, changes: [ch("rent", 750, true), ch("utilities", 90, true), ch("telecom", 30, true), ch("insurance", 15, true)] }],
];
const VERDICT: Record<string, [string, "good" | "watch" | "risk" | "note", string]> = {
  comfortable: ["Comfortable", "good", "Every check passes."], tight: ["Tight", "watch", "It works, with little room for surprises."], strained: ["Strained", "watch", "At least one safeguard breaks."],
  unsustainable: ["Not sustainable", "risk", "Your current figures do not support this."], unknown: ["Cannot say yet", "note", "Your income is missing."],
};
const STATE = { ok: ["good", "Pass"], warn: ["watch", "Borderline"], fail: ["risk", "Fail"], unknown: ["note", "Unknown"] } as const;

export default function Lifestyle() {
  const { t } = useT();
  const cats = useCategories();
  const refresh = useRefresh();
  const [tpl, setTpl] = useState("move");
  const [s, setS] = useState<Sim>({ ...EMPTY, ...TEMPLATES[0][2] });
  const live = useDeferredValue(s);
  const { data: r, error } = useCalc<Result>("/simulate", live);
  const { data: saved } = useApi<Saved[]>("/scenarios?kind=lifestyle");
  const act = useAction();
  const set = (p: Partial<Sim>) => setS({ ...s, ...p });
  const edit = (i: number, p: Partial<Change>) => set({ changes: s.changes.map((c, j) => (j === i ? { ...c, ...p } : c)) });
  const title = t(TEMPLATES.find((x) => x[0] === tpl)?.[1] ?? "");
  const v = VERDICT[r?.verdict ?? "unknown"];
  const cap = (x: number, floor: number) => Math.max(floor, Math.ceil((x * 1.6) / 100) * 100);
  return (
    <>
      <PageHead title={t("Lifestyle simulator")} intro={t("Try a decision before making it. Move a slider and every figure follows.")} />
      <div className="mb-7 flex flex-wrap gap-2" role="group" aria-label={t("Start from")}>{TEMPLATES.map(([k, l, p]) => <Button key={k} aria-pressed={k === tpl} className={cx(k === tpl && "!border-green bg-green-wash")} onClick={() => { setTpl(k); setS({ ...EMPTY, manual_income: s.manual_income, manual_expense: s.manual_expense, ...p }); }}>{t(l)}</Button>)}</div>
      <p className="mb-5 text-sm text-muted">{t("Starting amounts are examples, not market prices. Set them to your case.")}</p>
      <div className="grid gap-10 lg:grid-cols-[minmax(0,25rem)_minmax(0,1fr)]">
        <div className="space-y-6">
          {(s.upfront > 0 || tpl !== "save") && <Slider label={t("Paid at the start")} value={s.upfront} min={0} max={cap(s.upfront, 5000)} step={50} onChange={(x) => set({ upfront: x })} format={(x) => money(x)} />}
          {s.changes.map((c, i) => (
            <div key={i} className="panel space-y-2 !p-4">
              <Slider label={cats.nameOf(c.category)} value={c.monthly} min={0} max={cap(c.monthly, c.category === "rent" ? 2000 : 400)} step={c.category === "rent" ? 10 : 5} onChange={(x) => edit(i, { monthly: x })} format={(x) => `${money(x)} ${t("per month")}`} />
              <div className="flex flex-wrap items-center gap-2"><SelectField hideLabel label={t("Category")} className="!w-auto text-sm" value={c.category} onChange={(x) => edit(i, { category: x })} options={cats.list.filter((k) => k.kind === "expense").map((k) => [k.key, cats.label(k)])} />
                <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={c.replaces} onChange={(e) => edit(i, { replaces: e.target.checked })} />{t("Replaces what I pay now")}{c.replaces && r && ` (${money(r.current_by_category[c.category] ?? 0)})`}</label><Button look="quiet" className="ml-auto text-sm" onClick={() => set({ changes: s.changes.filter((_, j) => j !== i) })}>{t("Remove")}</Button></div>
            </div>))}
          <Button onClick={() => set({ changes: [...s.changes, ch("other_expense", 50)] })}>{t("Add a monthly cost")}</Button>
          <Slider label={t("Change in net income, monthly")} value={s.income_change} min={-1500} max={2000} step={25} onChange={(x) => set({ income_change: x })} format={(x) => money(x, { sign: true })} />
          <details open={s.loan_amount > 0 || undefined}><summary className="text-muted hover:text-ink">{t("Borrow part of it")}</summary><div className="mt-3 space-y-4">
            <Slider label={t("Amount borrowed")} value={s.loan_amount} min={0} max={Math.max(s.upfront, 1000)} step={100} onChange={(x) => set({ loan_amount: x, loan_months: s.loan_months || 48 })} format={(x) => money(x)} /><Slider label={t("Interest rate")} value={s.loan_rate} min={0} max={0.12} step={0.001} onChange={(x) => set({ loan_rate: x })} format={(x) => percent(x, 1)} /><Slider label={t("Duration")} value={s.loan_months} min={0} max={120} step={6} onChange={(x) => set({ loan_months: x })} format={(x) => t("{n} months", { n: x })} /></div></details>
          <details open={s.save_amount > 0 || undefined}><summary className="text-muted hover:text-ink">{t("Save towards an amount")}</summary><div className="mt-3 space-y-4">
            <Slider label={t("Target")} value={s.save_amount} min={0} max={cap(s.save_amount, 20000)} step={100} onChange={(x) => set({ save_amount: x, save_months: s.save_months || 12 })} format={(x) => money(x)} /><Slider label={t("In")} value={s.save_months} min={0} max={60} onChange={(x) => set({ save_months: x })} format={(x) => t("{n} months", { n: x })} /></div></details>
          <details><summary className="text-muted hover:text-ink">{t("Other settings")}</summary><div className="mt-3 space-y-4">
            <Slider label={t("Buffer you want to keep")} value={s.buffer_months} min={0} max={12} step={0.5} onChange={(x) => set({ buffer_months: x })} format={(x) => t("{n} months", { n: num(x, 1) })} /><Slider label={t("Return if the money were kept instead")} value={s.opportunity_yield} min={0} max={0.1} step={0.0025} onChange={(x) => set({ opportunity_yield: x })} format={(x) => percent(x, 2)} /><Slider label={t("Horizon")} value={s.horizon_years} min={1} max={30} onChange={(x) => set({ horizon_years: x })} format={(x) => t("{n} years", { n: x })} /></div></details>
          {r && !r.basis.recorded && <div className="panel grid gap-3 sm:grid-cols-2"><p className="text-sm text-muted sm:col-span-2">{t("There is no full month of transactions yet. Enter your figures instead.")}</p><NumberField label={t("Net income, monthly")} allowEmpty value={s.manual_income} onChange={(x) => set({ manual_income: x })} /><NumberField label={t("Spending, monthly")} allowEmpty value={s.manual_expense} onChange={(x) => set({ manual_expense: x })} /></div>}
        </div>
        {!r ? <Loading error={error} /> : (
          <div className="min-w-0 space-y-8">
            <div>
              <Tag tone={v[1]}>{t(v[0])}</Tag>
              <p className="mt-2 max-w-[40rem] font-serif text-[1.6rem] leading-[1.45]">{t("You would keep")} <Figure className="font-medium" f={r.figures.margin_after} /> {t("each month instead of")} <Figure f={r.figures.margin_before} />. <span className="text-muted">{t(v[2])}</span></p>
            </div>
            <ul className="divide-y divide-line border-y border-line">{r.checks.map((c) => <li key={c.key} className="flex items-start gap-3 py-2.5"><span className="w-20 shrink-0"><Tag tone={STATE[c.state][0]}>{t(STATE[c.state][1])}</Tag></span><span>{c.text}</span></li>)}</ul>
            <table className="data w-full"><tbody>{([["Initial cost", "upfront"], ["Cash needed after borrowing", "cash_needed"], ["Monthly effect", "monthly_impact"], ["First-year effect", "annual_impact"], ["Net income required", "required_income"], ["Loan repayment, monthly", "loan_payment"], ["Cost of the loan", "loan_cost"], ["Savings plan, monthly", "saving_plan"], ["Savings rate after", "savings_rate_after"], ["Emergency cover before", "buffer_before"], ["Emergency cover after", "buffer_after"], ["Opportunity cost", "opportunity"]] as const).filter(([, k]) => !["loan_payment", "loan_cost", "saving_plan"].includes(k) || (r.figures[k].value ?? 0) > 0).map(([l, k]) => <tr key={k}><td>{t(l)}</td><td className="r"><Figure f={r.figures[k]} /></td></tr>)}</tbody></table>
            <Chart title={t("Cash and savings, month by month")} rows={r.path.map((p) => ({ label: t("Month {n}", { n: p.month }), with: p.with, without: p.without }))} series={[{ key: "with", name: t("With this decision"), color: C.green, dash: true }, { key: "without", name: t("Without it"), color: C.blue, dash: true }]} note={t("Constant income and spending, no inflation. Use Financial planning for full scenarios.")} />
            {r.goal_effects.length > 0 && <Section title={t("Effect on your goals")}><table className="data w-full"><tbody>{r.goal_effects.map((g) => <tr key={g.id}><td>{g.name}</td><td className="r">{g.stops ? <span className="text-red">{t("No longer funded")}</span> : g.delay_months ? g.delay_months > 0 ? t("{n} months later", { n: g.delay_months }) : t("{n} months sooner", { n: -g.delay_months }) : t("Unchanged")}</td></tr>)}</tbody></table></Section>}
            <form className="flex items-end gap-2" onSubmit={(e) => { e.preventDefault(); act.run(async () => { await send("POST", "/scenarios", { kind: "lifestyle", name: s.name || title, data: { ...s, name: s.name || title } }); await refresh(); }); }}><TextField className="flex-1" label={t("Name")} value={s.name} onChange={(x) => set({ name: x })} placeholder={title} maxLength={120} /><Button type="submit" look="main" busy={act.busy}>{t("Save to compare")}</Button></form><ErrorNote text={act.error} />
          </div>
        )}
      </div>
      {!!saved?.length && <Section title={t("Side by side")} className="mt-12" note={t("Recalculated with your latest figures.")}><div className="overflow-x-auto"><table className="data w-full min-w-[40rem]"><thead><tr><th scope="col" />{saved.map((x) => <th key={x.id} scope="col" className="r !text-ink">{x.name}</th>)}</tr></thead><tbody>
        <tr><td>{t("Result")}</td>{saved.map((x) => <td key={x.id} className="r"><Tag tone={VERDICT[x.result.verdict][1]}>{t(VERDICT[x.result.verdict][0])}</Tag></td>)}</tr>
        {([["Initial cost", "upfront"], ["Monthly effect", "monthly_impact"], ["Left each month", "margin_after"], ["Net income required", "required_income"], ["Emergency cover after", "buffer_after"], ["Opportunity cost", "opportunity"]] as const).map(([l, k]) => <tr key={k}><td>{t(l)}</td>{saved.map((x) => <td key={x.id} className="r"><Figure f={x.result.figures[k]} /></td>)}</tr>)}
        <tr><td /><>{saved.map((x) => <td key={x.id} className="r"><Button look="quiet" onClick={() => { setTpl(""); setS({ ...EMPTY, ...x.data }); scrollTo({ top: 0 }); }}>{t("Open")}</Button><Button look="quiet" onClick={() => act.run(async () => { await send("DELETE", `/scenarios/${x.id}`); await refresh(); })}>{t("Delete")}</Button></td>)}</></tr></tbody></table></div></Section>}
      <div className="mt-10"><ProvenanceKey /></div>
    </>
  );
}
