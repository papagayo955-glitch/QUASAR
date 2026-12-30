"use client";
import { useState } from "react";
import { Button, Confirm, Dialog, Empty, ErrorNote, Figure, Loading, NumberField, PageHead, Progress, Section, SelectField, Slider, Tag, TextField, useAction } from "@/components/ui";
import { send, useApi } from "@/lib/api";
import { day, money, num, percent } from "@/lib/format";
import { useRefresh } from "@/lib/hooks";
import { useT } from "@/lib/i18n";
import type { Goal } from "@/lib/types";

type Data = { goals: Goal[]; capacity_months: number; conflicts: { planned: number; required: number; capacity: number | null; over_planned: boolean; over_required: boolean; funding: { id: number; name: string; wants: number; gets: number; months: number | null; months_planned: number | null }[] }; shift: { id: number; name: string; before_months: number | null; after_months: number | null; delay_months: number | null; stops: boolean }[] };
const KINDS: [string, string][] = [["emergency", "Emergency fund"], ["moving", "Moving to a new home"], ["property", "Buying a home"], ["car", "Buying a car"], ["equipment", "Equipment"], ["travel", "Travel"], ["education", "Education"], ["career", "Career change"], ["savings", "Long-term savings"], ["independence", "Financial independence"]];

function GoalDialog({ goal, next, onClose }: { goal: Goal | null; next: number; onClose: () => void }) {
  const { t } = useT();
  const refresh = useRefresh();
  const { busy, error, run } = useAction();
  const [g, setG] = useState({ name: goal?.name ?? "", kind: goal?.kind ?? "emergency", target_amount: goal?.target_amount ?? 0, saved_amount: goal?.saved_amount ?? 0, monthly_contribution: goal?.monthly_contribution ?? 0, target_date: goal?.target_date ?? "", priority: goal?.priority ?? next, status: goal?.status ?? "active" });
  return (
    <Dialog title={goal ? t("Edit goal") : t("New goal")} onClose={onClose}>
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); run(async () => { await send(goal ? "PUT" : "POST", goal ? `/goals/${goal.id}` : "/goals", { ...g, name: g.name || t(KINDS.find((k) => k[0] === g.kind)![1]), target_date: g.target_date || null }); await refresh(); onClose(); }); }}>
        <div className="grid gap-4 sm:grid-cols-2">
          <SelectField label={t("Type")} value={g.kind} onChange={(v) => setG({ ...g, kind: v })} options={KINDS.map(([k, l]) => [k, t(l)])} /><TextField label={t("Name")} value={g.name} onChange={(v) => setG({ ...g, name: v })} placeholder={t(KINDS.find((k) => k[0] === g.kind)![1])} maxLength={120} />
          <NumberField label={t("Target amount")} value={g.target_amount} onChange={(v) => setG({ ...g, target_amount: v ?? 0 })} /><NumberField label={t("Already saved")} value={g.saved_amount} onChange={(v) => setG({ ...g, saved_amount: v ?? 0 })} />
          <NumberField label={t("Planned each month")} value={g.monthly_contribution} onChange={(v) => setG({ ...g, monthly_contribution: v ?? 0 })} /><TextField label={t("Target date")} type="date" value={g.target_date} onChange={(v) => setG({ ...g, target_date: v })} />
          <NumberField label={t("Priority")} suffix="" value={g.priority} onChange={(v) => setG({ ...g, priority: Math.max(1, Math.round(v ?? 1)) })} hint={t("1 is funded first.")} /><SelectField label={t("Status")} value={g.status} onChange={(v) => setG({ ...g, status: v })} options={[["active", t("Active")], ["paused", t("Paused")], ["done", t("Reached")]]} />
        </div><ErrorNote text={error} /><div className="flex justify-end"><Button look="main" type="submit" busy={busy} disabled={g.target_amount <= 0}>{t("Save")}</Button></div>
      </form>
    </Dialog>
  );
}

export default function Goals() {
  const { t, lang } = useT();
  const refresh = useRefresh();
  const [extra, setExtra] = useState(0);
  const { data: d, error } = useApi<Data>(`/goals?extra=${extra}`);
  const [open, setOpen] = useState<Goal | "new" | null>(null);
  const [del, setDel] = useState<Goal | null>(null);
  if (!d) return <Loading error={error} />;
  const c = d.conflicts;
  const span = (n: number | null) => (n === null ? t("never at this pace") : n >= 24 ? t("{n} years", { n: num(n / 12, 1) }) : t("{n} months", { n }));
  return (
    <>
      <PageHead title={t("Financial goals")} intro={t("What each goal takes, when it lands, and whether they fit together.")}><Button look="main" onClick={() => setOpen("new")}>{t("New goal")}</Button></PageHead>
      {!d.goals.length ? <Empty title={t("No goal yet")} text={t("An emergency fund of about three months of essential spending is a common first goal.")}><Button look="main" onClick={() => setOpen("new")}>{t("New goal")}</Button></Empty> : (
        <div className="grid gap-12 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
          <ul className="space-y-4">{d.goals.map((g) => (
            <li key={g.id} className="panel">
              <div className="flex flex-wrap items-start justify-between gap-3"><div><h2>{g.name}</h2><p className="text-sm text-muted">{t("Priority {n}", { n: g.priority })}{g.target_date && `, ${t("due")} ${day(g.target_date, lang)}`}</p></div>
                {g.status !== "active" ? <Tag>{g.status === "done" ? t("Reached") : t("Paused")}</Tag> : g.remaining === 0 ? <Tag tone="good">{t("Reached")}</Tag> : g.on_track ? <Tag tone="good">{t("On track")}</Tag> : <Tag tone="watch">{g.months_late > 0 ? t("{n} months late", { n: g.months_late }) : t("No contribution planned")}</Tag>}</div>
              <div className="my-3 flex items-center gap-3"><div className="flex-1"><Progress value={g.progress} label={g.name} /></div><span className="num text-sm">{percent(g.progress)}</span></div>
              <dl className="grid grid-cols-2 gap-x-6 gap-y-3 sm:grid-cols-4">
                <div><dt className="text-sm text-muted">{t("Saved so far")}</dt><dd className="num">{money(g.saved_amount)} / {money(g.target_amount)}</dd></div><div><dt className="text-sm text-muted">{t("Remaining")}</dt><dd className="num">{money(g.remaining)}</dd></div>
                <div><dt className="text-sm text-muted">{t("Needed each month")}</dt><dd><Figure f={g.required_monthly} /> <span className="text-sm text-muted">{t("planned")} {money(g.monthly_contribution)}</span></dd></div><div><dt className="text-sm text-muted">{t("Projected date")}</dt><dd><Figure f={g.projected_date} /></dd></div></dl>
              <div className="-ml-2 mt-3 flex gap-1"><Button look="quiet" onClick={() => setOpen(g)}>{t("Edit")}</Button><Button look="quiet" onClick={() => setDel(g)}>{t("Delete")}</Button></div>
            </li>))}</ul>
          <div className="space-y-10">
            <Section title={t("Do they fit together?")}>
              {c.capacity === null ? <p className="text-muted">{t("Import at least one full month of transactions to compare your goals with what you actually save.")}</p> : (
                <><p>{c.over_planned ? t("No. You plan {p} per month and save {s} on average. Goals lower in priority get less than planned.", { p: money(c.planned), s: money(c.capacity) }) : c.over_required ? t("Your plan fits what you save, but not the dates you chose. Meeting every date would take {r} per month and you save {s} on average.", { r: money(c.required), s: money(c.capacity) }) : t("Yes. You plan {p} per month and save {s} on average over {n} full months.", { p: money(c.planned), s: money(c.capacity), n: d.capacity_months })}</p>
                  <table className="data mt-3 w-full"><thead><tr><th scope="col">{t("Goal")}</th><th scope="col" className="r">{t("Planned")}</th><th scope="col" className="r">{t("Funded")}</th><th scope="col" className="r">{t("Time left")}</th></tr></thead><tbody>{c.funding.map((x) => <tr key={x.id}><td>{x.name}</td><td className="r">{money(x.wants)}</td><td className="r">{x.gets < x.wants ? <span className="text-amber">{money(x.gets)}</span> : money(x.gets)}</td><td className="r">{span(x.months)}</td></tr>)}</tbody></table></>)}
            </Section>
            {c.capacity !== null && <Section title={t("If you spent more elsewhere")}>
              <Slider label={t("Extra spending each month")} value={extra} min={0} max={1000} step={25} onChange={setExtra} format={(v) => money(v)} />
              {extra > 0 && <ul className="mt-2 space-y-1.5">{d.shift.map((x) => <li key={x.id}>{x.stops ? t("{g} would no longer be funded.", { g: x.name }) : x.delay_months ? t("{g} would be reached {n} months later.", { g: x.name, n: x.delay_months }) : t("{g} would not move.", { g: x.name })}</li>)}</ul>}
              <p className="mt-2 text-sm text-muted">{t("The lowest priority gives way first.")}</p></Section>}
          </div>
        </div>
      )}
      {open && <GoalDialog goal={open === "new" ? null : open} next={d.goals.length + 1} onClose={() => setOpen(null)} />}
      {del && <Confirm title={t("Delete goal")} text={t("“{n}” will be removed. Your transactions are not affected.", { n: del.name })} action={t("Delete")} onClose={() => setDel(null)} onConfirm={async () => { await send("DELETE", `/goals/${del.id}`); await refresh(); }} />}
    </>
  );
}
