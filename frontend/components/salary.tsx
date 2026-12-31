"use client";
import { useState } from "react";
import { useSWRConfig } from "swr";
import { send, useApi, useCalc } from "@/lib/api";
import { money, num, percent } from "@/lib/format";
import { useCategories } from "@/lib/hooks";
import { useT } from "@/lib/i18n";
import type { Fig, Me, SalaryInput } from "@/lib/types";
import { Button, Check, ErrorNote, Figure, Loading, NumberField, PercentField, Section, SelectField, Slider, TextField, useAction } from "./ui";

type Calc = {
  gross_annual: number; gross_monthly: number; hourly_gross: number; contributions: { key: string; base: number; rate: number; amount: number }[]; contributions_annual: number; health_plan_annual: number; contribution_rate: number;
  net_before_tax_annual: number; net_before_tax_monthly: number; withholding_rate: number; withholding_source: string; withheld_annual: number; net_after_tax_annual: number; net_after_tax_monthly: number; tax_settlement: number;
  income_tax: { tax: number; marginal_rate: number }; warnings: string[]; parameters: { label: string; checked_on: string };
  life: { income: Fig; disposable: Fig | null; savings_capacity: Fig | null; flexibility: Fig | null; housing_max: Fig; basis_months: number };
};
type Params = { sources: { name?: string; title?: string; url: string }[] };
const DEFAULT: SalaryInput = { status: "private", gross_monthly: 2500, months: 12, bonus_annual: 0, monthly_hours: 151.67, health_plan_monthly: 0, civil_bonus_share: 0.2, withholding_rate: null, parts: 1, couple: false, other_taxable_annual: 0 };
export const salaryOf = (me: Me): SalaryInput => ({ ...DEFAULT, ...(me.profile.salary ?? {}) });
const est = (value: number, how: string, unit = "eur"): Fig => ({ value, kind: "estimate", how, unit });

const LINES: Record<string, string> = {
  old_age_capped: "Old-age insurance, up to the ceiling", old_age_uncapped: "Old-age insurance, whole salary", agirc_t1: "Supplementary pension, band 1", agirc_t2: "Supplementary pension, band 2", ceg_t1: "General balance contribution, band 1", ceg_t2: "General balance contribution, band 2",
  cet: "Technical balance contribution", apec: "Executive employment agency", csg_deductible: "CSG, deductible", csg_non_deductible: "CSG, not deductible", crds: "CRDS", civil_pension: "Civil service pension", civil_rafp: "Additional civil service pension", micro: "Micro-enterprise contributions",
};
const WARN: Record<string, string> = {
  below_minimum_wage: "This hourly rate is below the French minimum wage.", part_time_ceiling: "The social security ceiling is not reduced for part time here, so contributions may differ slightly.",
  neutral_rate: "Withholding uses the default rate for a single person. Your personal rate, shown on your payslip or on impots.gouv.fr, gives a better result.",
};

function StatusFields({ s, set }: { s: SalaryInput; set: (p: Partial<SalaryInput>) => void }) {
  const { t } = useT();
  return (
    <>
      <SelectField label={t("Employment status")} value={s.status} onChange={(v) => set({ status: v })} options={[["private", t("Private sector employee")], ["executive", t("Private sector executive (cadre)")], ["civil_servant", t("Civil servant")], ["micro_sales", t("Micro-enterprise, sales")], ["micro_services_bic", t("Micro-enterprise, commercial services")], ["micro_services_bnc", t("Micro-enterprise, professional services")], ["micro_cipav", t("Micro-enterprise, Cipav professions")]]} />
      <PercentField label={t("Your withholding rate")} value={s.withholding_rate} allowEmpty onChange={(v) => set({ withholding_rate: v })} hint={t("Leave empty to use the default grid.")} />
    </>
  );
}

export function Calculator({ me }: { me: Me }) {
  const { t } = useT();
  const { mutate } = useSWRConfig();
  const [s, setS] = useState(salaryOf(me));
  const [other, setOther] = useState(0);
  const [known, setKnown] = useState<number | null>(null);
  const [saved, setSaved] = useState(false);
  const { busy, error: saveError, run } = useAction();
  const set = (p: Partial<SalaryInput>) => { setS({ ...s, ...p }); setSaved(false); };
  const { data: r, error } = useCalc<Calc>("/salary/calculate", { ...s, other_income_monthly: other, known_net_monthly: known });
  const { data: params } = useApi<Params>("/salary/parameters");
  const micro = s.status.startsWith("micro_");
  const abroad = me.profile.country && me.profile.country !== "FR";
  return (
    <div className="grid gap-10 lg:grid-cols-[minmax(0,22rem)_minmax(0,1fr)]">
      <form className="space-y-4" onSubmit={(e) => e.preventDefault()}>
        {abroad && <p className="rounded-md bg-[#2b2210] px-3 py-2 text-amber">{t("Only French payroll rules are built in. For another country, enter your known net salary below.")}</p>}
        <NumberField label={micro ? t("Monthly revenue") : t("Gross salary per month")} value={s.gross_monthly} onChange={(v) => set({ gross_monthly: v ?? 0 })} />
        <StatusFields s={s} set={set} />
        <div className="grid grid-cols-2 gap-4">
          <NumberField label={t("Months paid per year")} suffix="" value={s.months} onChange={(v) => set({ months: Math.min(Math.max(v ?? 12, 1), 16) })} />
          <NumberField label={t("Bonuses per year")} value={s.bonus_annual} onChange={(v) => set({ bonus_annual: v ?? 0 })} />
          <NumberField label={t("Hours per month")} suffix="h" value={s.monthly_hours} onChange={(v) => set({ monthly_hours: v || 151.67 })} />
          <NumberField label={t("Health plan, your share")} value={s.health_plan_monthly} onChange={(v) => set({ health_plan_monthly: v ?? 0 })} />
          <NumberField label={t("Tax shares (parts)")} suffix="" value={s.parts} onChange={(v) => set({ parts: Math.min(Math.max(v ?? 1, 1), 10) })} />
          <NumberField label={t("Other taxable income, yearly")} value={s.other_taxable_annual} onChange={(v) => set({ other_taxable_annual: v ?? 0 })} />
          <NumberField label={t("Other income or benefits, monthly")} value={other} onChange={(v) => setOther(v ?? 0)} />
          <NumberField label={t("Net you actually receive")} allowEmpty value={known} onChange={setKnown} hint={t("Optional. Replaces the estimate below.")} />
        </div>
        {s.status === "civil_servant" && <PercentField label={t("Share of pay made of bonuses")} value={s.civil_bonus_share} onChange={(v) => set({ civil_bonus_share: v ?? 0 })} />}
        <Check label={t("Taxed as a couple")} checked={s.couple} onChange={(v) => set({ couple: v })} />
        <Button busy={busy} onClick={() => run(async () => { await send("POST", "/salary/calculate", { ...s, save: true }); await mutate("/me"); setSaved(true); })}>{saved ? t("Saved to your profile") : t("Save to my profile")}</Button>
        <ErrorNote text={saveError} />
      </form>
      {!r ? <Loading error={error} /> : (
        <div className="min-w-0 space-y-9">
          <p className="max-w-[42rem] font-serif text-[1.6rem] leading-[1.45]">{micro ? t("Revenue of") : t("A gross salary of")} {money(r.gross_monthly)} {t("becomes")} <Figure className="font-medium" f={est(r.net_before_tax_monthly, "gross − employee contributions − health plan")} /> {t("net before income tax, and")} <Figure className="font-medium" f={est(r.net_after_tax_monthly, "net before tax − withholding on taxable pay")} /> {t("in your account after withholding.")}</p>
          <table className="data w-full"><thead><tr><th scope="col">{t("Item")}</th><th scope="col" className="r">{t("Per month")}</th><th scope="col" className="r">{t("Per year")}</th></tr></thead><tbody>
            <tr><td>{micro ? t("Revenue") : t("Gross")}</td><td className="r">{money(r.gross_annual / 12, { cents: true })}</td><td className="r">{money(r.gross_annual)}</td></tr>
            <tr><td>{t("Contributions")} <span className="text-muted">({percent(r.contribution_rate, 1)})</span></td><td className="r">{money(-r.contributions_annual / 12, { cents: true })}</td><td className="r">{money(-r.contributions_annual)}</td></tr>
            {r.health_plan_annual > 0 && <tr><td>{t("Health plan")}</td><td className="r">{money(-r.health_plan_annual / 12, { cents: true })}</td><td className="r">{money(-r.health_plan_annual)}</td></tr>}
            <tr className="font-medium"><td>{t("Net before income tax")}</td><td className="r">{money(r.net_before_tax_monthly, { cents: true })}</td><td className="r">{money(r.net_before_tax_annual)}</td></tr>
            <tr><td>{t("Income tax withheld")} <span className="text-muted">({percent(r.withholding_rate, 1)}, {t(`rate_${r.withholding_source}`)})</span></td><td className="r">{money(-r.withheld_annual / 12, { cents: true })}</td><td className="r">{money(-r.withheld_annual)}</td></tr>
            <tr className="font-semibold"><td>{t("Net after income tax")}</td><td className="r">{money(r.net_after_tax_monthly, { cents: true })}</td><td className="r">{money(r.net_after_tax_annual)}</td></tr>
          </tbody></table>
          <div className="space-y-1 text-sm text-muted">
            <p>{t("Tax for the whole year is estimated at {a}, with a marginal rate of {m}.", { a: money(r.income_tax.tax), m: percent(r.income_tax.marginal_rate) })} {Math.abs(r.tax_settlement) >= 1 && (r.tax_settlement > 0 ? t("You would owe about {a} at settlement.", { a: money(r.tax_settlement) }) : t("You would get about {a} back at settlement.", { a: money(-r.tax_settlement) }))}</p>
            {r.warnings.map((w) => <p key={w}>{t(WARN[w] ?? w)}</p>)}
          </div>
          <details><summary className="text-muted hover:text-ink">{t("Contribution by contribution")}</summary>
            <table className="data mt-2 w-full"><thead><tr><th scope="col">{t("Contribution")}</th><th scope="col" className="r">{t("Base")}</th><th scope="col" className="r">{t("Rate")}</th><th scope="col" className="r">{t("Per year")}</th></tr></thead><tbody>{r.contributions.map((c) => <tr key={c.key}><td>{t(LINES[c.key] ?? c.key)}</td><td className="r">{money(c.base)}</td><td className="r">{percent(c.rate, 2)}</td><td className="r">{money(c.amount, { cents: true })}</td></tr>)}</tbody></table></details>
          <Section title={t("What it means for your life")} note={r.life.basis_months ? t("Compared with your average spending over {n} full months.", { n: r.life.basis_months }) : t("Import transactions to see what would be left after your own spending.")}>
            <dl className="grid gap-x-8 gap-y-4 sm:grid-cols-2">{([["After fixed costs", r.life.disposable], ["You could save, per month", r.life.savings_capacity], ["Income beyond essentials", r.life.flexibility], ["Rent most landlords would accept", r.life.housing_max]] as [string, Fig | null][]).map(([l, f]) => f && <div key={l}><dt className="text-sm text-muted">{t(l)}</dt><dd className="text-lg font-semibold"><Figure f={f} /></dd></div>)}</dl>
          </Section>
          <p className="text-sm text-muted">{t("Rates")}{t(":")} {r.parameters.label}. {t("Your payslip prevails.")} {params?.sources?.slice(0, 8).map((x, i) => <span key={x.url}>{i > 0 && ", "}<a className="link" href={x.url} target="_blank" rel="noopener noreferrer">{x.name ?? x.title ?? new URL(x.url).hostname}</a></span>)}</p>
        </div>
      )}
    </div>
  );
}

type Line = { category: string; label: string; amount: number; saving: boolean };
type Target = { spending: Fig; savings: Fig; buffer: Fig; net_monthly: Fig; gross_monthly: Fig; gross_annual: Fig; net_annual: Fig; current_net: Fig; gap: Fig };

export function TargetTab({ me }: { me: Me }) {
  const { t } = useT();
  const cats = useCategories();
  const [lines, setLines] = useState<Line[]>([
    { category: "rent", label: "", amount: 900, saving: false }, { category: "groceries", label: "", amount: 300, saving: false }, { category: "transport", label: "", amount: 100, saving: false }, { category: "sport", label: "", amount: 40, saving: false },
    { category: "entertainment", label: "", amount: 200, saving: false }, { category: "travel", label: "", amount: 200, saving: false }, { category: "other_expense", label: "", amount: 150, saving: false }, { category: "", label: t("Savings"), amount: 500, saving: true }]);
  const [buffer, setBuffer] = useState(0);
  const [current, setCurrent] = useState<number | null>(null);
  const { data: r, error } = useCalc<Target>("/salary/target", { lines: lines.map((l) => ({ ...l, category: l.category || "savings" })), buffer_pct: buffer, current_net: current, salary: salaryOf(me) });
  const edit = (i: number, p: Partial<Line>) => setLines(lines.map((x, j) => (j === i ? { ...x, ...p } : x)));
  return (
    <div className="grid gap-10 lg:grid-cols-2">
      <Section title={t("The life you want, per month")} note={t("These amounts are examples to start from. Replace them with yours.")} aside={<Button look="quiet" onClick={() => setLines([...lines, { category: "other_expense", label: "", amount: 0, saving: false }])}>{t("Add a line")}</Button>}>
        <ul className="space-y-2">{lines.map((l, i) => (
          <li key={i} className="grid grid-cols-[1fr_8.5rem_auto] items-end gap-2">
            {l.saving ? <TextField label={i ? "" : t("Item")} value={l.label} onChange={(v) => edit(i, { label: v })} /> : <SelectField label={t("Item")} hideLabel value={l.category} onChange={(v) => edit(i, { category: v })} options={cats.list.filter((c) => c.kind === "expense").map((c) => [c.key, cats.label(c)])} />}
            <NumberField label="" value={l.amount} onChange={(v) => edit(i, { amount: Math.max(v ?? 0, 0) })} /><Button look="quiet" aria-label={t("Remove line {n}", { n: i + 1 })} onClick={() => setLines(lines.filter((_, j) => j !== i))}>✕</Button></li>))}</ul>
        <div className="mt-5 grid gap-4 sm:grid-cols-2"><Slider label={t("Safety margin on spending")} value={buffer} min={0} max={0.3} step={0.01} onChange={setBuffer} format={(v) => percent(v)} />
          <NumberField label={t("Your current net income")} allowEmpty value={current} onChange={setCurrent} hint={t("Empty uses the average from your transactions.")} /></div>
      </Section>
      {!r ? <Loading error={error} /> : (
        <div>
          <p className="max-w-[36rem] font-serif text-[1.6rem] leading-[1.45]">{t("This life takes")} <Figure className="font-medium" f={r.net_monthly} /> {t("net per month, about")} <Figure f={r.gross_monthly} /> {t("gross.")}{" "}
            {r.gap.value !== null && (r.gap.value > 0 ? <>{t("You receive")} <Figure f={r.current_net} />, {t("so the gap is")} <Figure className="font-medium text-amber" f={r.gap} /> {t("per month.")}</> : <>{t("You receive")} <Figure f={r.current_net} />, {t("which already covers it.")}</>)}</p>
          <table className="data mt-6 w-full"><tbody>{([["Spending", r.spending], ["Savings", r.savings], ["Safety margin", r.buffer], ["Net income required, monthly", r.net_monthly], ["Net income required, yearly", r.net_annual], ["Gross salary required, monthly", r.gross_monthly], ["Gross salary required, yearly", r.gross_annual], ["Current net income", r.current_net], ["Salary gap, net per month", r.gap]] as [string, Fig][]).map(([l, f]) => <tr key={l}><td>{t(l)}</td><td className="r"><Figure f={f} /></td></tr>)}</tbody></table>
          <p className="mt-3 text-sm text-muted">{t("Gross uses the status and withholding rate saved in the salary calculator, for France.")}</p>
        </div>
      )}
    </div>
  );
}

type Side = { net: number; annual_net: number; gross_monthly: number; gross_annual: number; withholding_rate: number; spending: number | null; saved_monthly: number | null; saved_annual: number | null; savings_rate: number | null; housing_max: number; goal_months: number | null };
type Compare = { a: Side; b: Side; difference_net: number; difference_gross: number; expenses_basis: "entered" | "recorded" | null; months: number };

export function CompareTab({ me }: { me: Me }) {
  const { t } = useT();
  const [v, setV] = useState({ a: 1700, b: 2000, goal_amount: 5000, spend_share: 0, expenses: null as number | null });
  const { data: r, error } = useCalc<Compare>("/salary/compare", v.a > 0 && v.b > 0 ? { ...v, salary: salaryOf(me) } : null);
  const row = (label: string, f: (s: Side) => string) => r && <tr><td>{t(label)}</td><td className="r">{f(r.a)}</td><td className="r">{f(r.b)}</td></tr>;
  return (
    <div className="grid gap-10 lg:grid-cols-[minmax(0,20rem)_minmax(0,1fr)]">
      <div className="space-y-4">
        <div className="flex flex-wrap gap-2">{([[1700, 2000], [2000, 2500], [2500, 3000]] as const).map(([a, b]) => <Button key={a} look="quiet" onClick={() => setV({ ...v, a, b })}>{num(a)} / {num(b)}</Button>)}</div>
        <NumberField label={t("Net salary A, monthly")} value={v.a} onChange={(x) => setV({ ...v, a: x ?? 0 })} /><NumberField label={t("Net salary B, monthly")} value={v.b} onChange={(x) => setV({ ...v, b: x ?? 0 })} />
        <NumberField label={t("A goal to reach")} value={v.goal_amount} onChange={(x) => setV({ ...v, goal_amount: x ?? 0 })} />
        <NumberField label={t("Monthly spending")} allowEmpty value={v.expenses} onChange={(x) => setV({ ...v, expenses: x })} hint={t("Empty uses the average from your transactions.")} />
        <Slider label={t("Part of the difference you would spend")} value={v.spend_share} min={0} max={1} step={0.05} onChange={(x) => setV({ ...v, spend_share: x })} format={(x) => percent(x)} />
      </div>
      {!r ? <Loading error={error} /> : (
        <div>
          <p className="max-w-[40rem] font-serif text-[1.6rem] leading-[1.45]">{t("Moving from {a} to {b} gives you {d} more each month, {y} per year.", { a: money(r.a.net), b: money(r.b.net), d: money(r.difference_net), y: money(r.difference_net * 12) })}{" "}
            {r.a.goal_months !== null && r.b.goal_months !== null && t("A goal of {g} takes {x} months instead of {y}.", { g: money(v.goal_amount), x: num(r.b.goal_months), y: num(r.a.goal_months) })}{r.a.goal_months === null && r.b.goal_months !== null && t("A goal of {g} becomes reachable in {x} months.", { g: money(v.goal_amount), x: num(r.b.goal_months) })}</p>
          <table className="data mt-6 w-full"><thead><tr><th scope="col">{t("Item")}</th><th scope="col" className="r">A</th><th scope="col" className="r">B</th></tr></thead><tbody>
            {row("Net per month", (s) => money(s.net))}{row("Net per year", (s) => money(s.annual_net))}{row("Gross per month, estimated", (s) => money(s.gross_monthly))}{row("Withholding rate", (s) => percent(s.withholding_rate, 1))}
            {row("Spending", (s) => money(s.spending))}{row("Left to save, monthly", (s) => money(s.saved_monthly))}{row("Left to save, yearly", (s) => money(s.saved_annual))}{row("Savings rate", (s) => percent(s.savings_rate))}{row("Rent most landlords would accept", (s) => money(s.housing_max))}{row("Months to reach the goal", (s) => (s.goal_months === null ? "–" : num(s.goal_months)))}
          </tbody></table>
          <p className="mt-3 text-sm text-muted">{r.expenses_basis === "recorded" ? t("Spending is your average over {n} full months.", { n: r.months }) : r.expenses_basis === "entered" ? t("Spending is the amount you entered.") : t("Enter a monthly spending, or import transactions, to see what would be left.")}</p>
        </div>
      )}
    </div>
  );
}
