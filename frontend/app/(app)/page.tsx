"use client";
import Link from "next/link";
import { type ReactNode, useState } from "react";
import { C, Chart } from "@/components/charts";
import { InsightList } from "@/components/insights";
import { TransactionsDialog } from "@/components/transactions";
import { Empty, Figure, Loading, Progress, ProvenanceKey, Section, Segmented, Button } from "@/components/ui";
import { Start } from "@/components/start";
import { useApi } from "@/lib/api";
import { day, iso, money, percent, type Lang } from "@/lib/format";
import { useCategories } from "@/lib/hooks";
import { useT } from "@/lib/i18n";
import type { Fig, Overview } from "@/lib/types";

type Gran = "day" | "week" | "month" | "quarter" | "year";

export function periodName(label: string, start: string, lang: Lang, t: (s: string, v?: Record<string, string | number>) => string): string {
  if (label.includes("W")) return t("Week of {d}", { d: day(start, lang) });
  if (label.includes("Q")) return `${lang === "fr" ? "T" : "Q"}${label.at(-1)} ${label.slice(0, 4)}`;
  if (label.length === 4) return label;
  return day(label, lang, label.length === 7 ? "month" : "short");
}

function step(start: string, g: Gran, n: number): string {
  const d = new Date(`${start}T12:00:00`);
  if (g === "day") d.setDate(d.getDate() + n);
  else if (g === "week") d.setDate(d.getDate() + 7 * n);
  else d.setMonth(d.getMonth() + n * { month: 1, quarter: 3, year: 12 }[g]);
  return iso(d);
}

export default function OverviewPage() {
  const { t, lang } = useT();
  const [g, setG] = useState<Gran>("month");
  const [anchor, setAnchor] = useState<string | null>(null);
  const { data: o, error } = useApi<Overview>(`/overview?granularity=${g}${anchor ? `&anchor=${anchor}` : ""}`);
  const cats = useCategories();
  const [view, setView] = useState<"flow" | "position" | "rate">("flow");
  const [detail, setDetail] = useState<{ title: string; query: string } | null>(null);
  if (!o) return <Loading error={error} />;
  if (!o.has_transactions) return <Start hasAccount={o.has_accounts} />;
  const f = o.figures;
  const name = periodName(o.label, o.start, lang, t);
  const rows = o.series.map((s) => ({ label: periodName(s.label, s.start, lang, t), income: s.income, expense: s.expense, liquid: s.liquid, savings: s.savings_balance, rate: s.savings_rate, net: s.net }));
  const line = (label: string, key: string, o2: { strong?: boolean; indent?: boolean; goodUp?: boolean } = {}) => {
    const cur = f[key].value ?? 0;
    const prev = o.has_previous ? (o.previous as unknown as Record<string, number>)[key] : null;
    const diff = prev === null ? null : cur - prev;
    return (
      <tr className={o2.strong ? "font-semibold" : undefined}>
        <th scope="row" className={o2.indent ? "!pl-4 !text-[0.93rem] !border-line" : "!text-[0.95rem] !text-ink !border-line"}>{label}</th>
        <td className="r"><Figure f={f[key]} cents /></td>
        <td className="r text-muted">{prev === null ? "–" : money(prev, { cents: true })}</td>
        <td className="r hidden sm:table-cell">{diff === null || Math.abs(diff) < 0.5 ? <span className="text-muted">=</span> : money(diff, { sign: true })}</td>
      </tr>
    );
  };
  const end = step(o.end, "day", -1);
  return (
    <>
      <div className="mb-8 flex flex-wrap items-center justify-between gap-3">
        <h1 className="!text-lg !font-medium !tracking-normal text-muted">{name}</h1>
        <div className="flex flex-wrap items-center gap-2">
          <Button look="quiet" onClick={() => setAnchor(step(o.start, g, -1))} aria-label={t("Previous period")}>‹</Button>
          <Button look="quiet" onClick={() => setAnchor(null)} disabled={o.partial}>{t("Today")}</Button>
          <Button look="quiet" onClick={() => setAnchor(step(o.start, g, 1))} disabled={o.partial} aria-label={t("Next period")}>›</Button>
          <Segmented label={t("Reporting period")} value={g} onChange={(v) => { setG(v); setAnchor(null); }} options={[["day", t("Day")], ["week", t("Week")], ["month", t("Month")], ["quarter", t("Quarter")], ["year", t("Year")]]} />
        </div>
      </div>

      <p className="mb-3 max-w-[46rem] font-serif text-[1.6rem] leading-[1.45] sm:text-[1.9rem]">
        {t("You have")} <Figure f={f.liquid} className="font-medium" /> {t("available, of which")} <Figure f={f.savings_balance} /> {t("in savings.")}{" "}
        {o.partial ? t("So far this period") : t("In this period")} <Figure f={f.income} /> {t("came in and")} <Figure f={f.expense} /> {t("went out.")}{" "}
        {f.runway_months.value !== null && <>{t("At your usual pace of spending, that reserve lasts")} <Figure f={f.runway_months} />.</>}
      </p>
      <div className="mb-10"><ProvenanceKey /></div>

      <div className="grid gap-x-10 gap-y-10 xl:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
        <Section title={t("Statement")} note={o.partial && o.has_previous ? t("Compared with the first {n} days of the previous period.", { n: o.days_compared }) : undefined}>
          <table className="data w-full">
            <thead><tr><th scope="col">{t("Item")}</th><th scope="col" className="r">{t("This period")}</th><th scope="col" className="r">{t("Previous")}</th><th scope="col" className="r hidden sm:table-cell">{t("Change")}</th></tr></thead>
            <tbody>
              {line(t("Income"), "income")}
              {line(t("Expenses"), "expense")}
              {line(t("Fixed"), "fixed", { indent: true })}
              {line(t("Variable"), "variable", { indent: true })}
              {line(t("Net saved"), "net", { strong: true })}
            </tbody>
          </table>
          <dl className="mt-5 grid grid-cols-2 gap-x-8 gap-y-3 sm:grid-cols-3">
            <Stat label={t("Savings rate")} f={f.savings_rate} /><Stat label={t("Current accounts")} f={f.available} /><Stat label={t("Net position")} f={f.net_position} />
            <Stat label={t("Recurring, per month")} f={f.recurring_monthly} /><Stat label={t("Essential")} f={f.essential} /><Stat label={t("Discretionary")} f={f.discretionary} />
          </dl>
        </Section>
        <Chart title={{ flow: t("Income and expenses"), position: t("Cash and savings"), rate: t("Savings rate") }[view]} rows={rows} kind={view === "flow" ? "bar" : "line"} height={300}
          fmt={view === "rate" ? (v) => percent(v, 1) : undefined}
          series={view === "flow" ? [{ key: "income", name: t("Income"), color: C.green }, { key: "expense", name: t("Expenses"), color: C.orange }]
            : view === "position" ? [{ key: "liquid", name: t("Cash and savings"), color: C.green }, { key: "savings", name: t("Savings accounts only"), color: C.blue }] : [{ key: "rate", name: t("Savings rate"), color: C.green }]}
          aside={<Segmented label={t("Chart")} value={view} onChange={setView} options={[["flow", t("Cash flow")], ["position", t("Balances")], ["rate", t("Rate")]]} />} />

        <Section title={t("What stands out")} note={t("Each finding is calculated from your transactions.")}>
          <InsightList items={o.insights} limit={5} onShow={(i) => setDetail({ title: i.title, query: `ids=${i.transaction_ids.join(",")}&size=60` })} />
        </Section>
        <Section title={t("Where the money went")}>
          {o.distribution.length === 0 ? <p className="text-muted">{t("No expenses in this period.")}</p> : <Distribution rows={o.distribution} name={cats.nameOf} prev={o.has_previous}
            onPick={(k) => { const c = cats.byKey.get(k); if (c) setDetail({ title: cats.label(c), query: `category_id=${c.id}&start=${o.start}&end=${end}&size=200` }); }} />}
        </Section>

        <Section title={t("Coming up in the next month")} note={t("Expected from payments that repeat. Amounts and dates are estimates.")}>
          {o.upcoming.length === 0 ? <p className="text-muted">{t("No recurring payment detected yet. Two to three months of history are needed.")}</p> : (
            <table className="data w-full"><tbody>{o.upcoming.slice(0, 12).map((u, i) => (
              <tr key={i}><td className="w-28 text-muted">{day(u.date, lang)}</td><td>{u.name}</td><td className="r"><Figure f={est(u.direction === "in" ? u.amount : -u.amount)} cents sign={u.direction === "in"} /></td></tr>))}
              <tr className="font-medium"><td /><td>{t("To pay")}</td><td className="r">{money(-o.upcoming.filter((u) => u.direction === "out").reduce((a, u) => a + u.amount, 0), { cents: true })}</td></tr></tbody></table>
          )}
        </Section>
        <Section title={t("Goals")} aside={<Link className="link text-sm" href="/goals">{t("Manage goals")}</Link>}>
          {o.goals.length === 0 ? <Empty title={t("No goal yet")} text={t("Set a target and a date to see what it takes each month.")} /> : (
            <ul className="space-y-4">{o.goals.map((x) => (
              <li key={x.id}><div className="mb-1.5 flex flex-wrap justify-between gap-x-4"><span>{x.name}</span><span className="num text-muted">{money(x.saved_amount)} / {money(x.target_amount)}</span></div>
                <Progress value={x.progress} label={x.name} />
                <p className="mt-1 text-sm text-muted">{x.projected_date.value ? <>{t("Projected")} <Figure f={x.projected_date} />{x.months_late > 0 && `, ${x.months_late === 1 ? t("one month after your date") : t("{n} months after your date", { n: x.months_late })}`}</> : t("No contribution planned.")}</p></li>))}</ul>
          )}
        </Section>
      </div>
      {detail && <TransactionsDialog title={detail.title} query={detail.query} onClose={() => setDetail(null)} />}
    </>
  );
}

const est = (v: number): Fig => ({ value: v, kind: "estimate", how: "typical amount and rhythm of this recurring payment", unit: "eur" });

function Stat({ label, f }: { label: ReactNode; f: Fig }) {
  return <div><dt className="text-sm text-muted">{label}</dt><dd className="font-medium"><Figure f={f} /></dd></div>;
}

function Distribution({ rows, name, prev, onPick }: { rows: Overview["distribution"]; name: (k: string) => string; prev: boolean; onPick: (k: string) => void }) {
  const { t } = useT();
  const [all, setAll] = useState(false);
  const max = rows[0].amount;
  const total = rows.reduce((a, r) => a + r.amount, 0);
  return (
    <>
      <ul className="space-y-1">{(all ? rows : rows.slice(0, 9)).map((r) => (
        <li key={r.key}>
          <button type="button" onClick={() => onPick(r.key)} className="grid w-full grid-cols-[minmax(0,10rem)_1fr_auto] items-center gap-3 rounded-md px-1 py-1 text-left hover:bg-panel sm:grid-cols-[minmax(0,12rem)_1fr_auto_4.5rem]">
            <span className="truncate">{name(r.key)}</span>
            <span aria-hidden className="h-2.5 rounded-r-[4px] bg-green" style={{ width: `${Math.max((r.amount / max) * 100, 1)}%`, opacity: r.essential ? 1 : 0.55 }} />
            <span className="num text-right">{money(r.amount)} <span className="inline-block w-11 text-muted">{percent(r.amount / total)}</span></span>
            <span className="num hidden text-right text-sm text-muted sm:block">{prev && Math.abs(r.amount - r.previous) >= 1 ? money(r.amount - r.previous, { sign: true }) : ""}</span>
          </button>
        </li>))}</ul>
      <p className="mt-2 text-sm text-muted">{t("Full green marks essential categories, lighter green the others.")}{" "}
        {rows.length > 9 && <button type="button" className="link" onClick={() => setAll(!all)}>{all ? t("Show fewer") : t("Show all {n}", { n: rows.length })}</button>}</p>
    </>
  );
}
