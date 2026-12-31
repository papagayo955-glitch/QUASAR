"use client";
import { useState } from "react";
import { TransactionsDialog } from "@/components/transactions";
import { Button, cx, Dialog, Empty, ErrorNote, Figure, Loading, NumberField, PageHead, Section, SelectField, Tag, TextField, useAction } from "@/components/ui";
import { send, useApi } from "@/lib/api";
import { day, money, percent } from "@/lib/format";
import { useCategories, useRefresh } from "@/lib/hooks";
import { useT } from "@/lib/i18n";
import type { Recurring } from "@/lib/types";

type Sub = { id: number; name: string; provider: string; price: number; currency: string; cadence: string; annual: number; category_id: number | null; next_payment: string | null; renewal_date: string | null; cancelled_on: string | null; payment_method: string; status: string; merchant_key: string; last_used: string | null; notes: string; detected: Recurring | null };
type Flag = { type: string; name?: string; id?: number; key?: string; days?: number; annual?: number; from?: number; to?: number; last?: string; count?: number; group?: string; names?: string[] };
type Data = { items: Sub[]; candidates: Recurring[]; flags: Flag[]; annual_tracked: number; annual_detected: number };
const CADENCE: [string, string][] = [["weekly", "weekly"], ["monthly", "monthly"], ["quarterly", "quarterly"], ["semiannual", "semiannual"], ["annual", "annual"]];
type Draft = Partial<Sub> & { name: string; price: number; cadence: string };

function SubDialog({ sub, onClose }: { sub: Draft; onClose: () => void }) {
  const { t } = useT();
  const cats = useCategories();
  const refresh = useRefresh();
  const { busy, error, run } = useAction();
  const [s, setS] = useState({ name: sub.name, provider: sub.provider ?? "", merchant_key: sub.merchant_key ?? "", price: sub.price, currency: sub.currency ?? "EUR", cadence: sub.cadence, category_id: sub.category_id ?? null, next_payment: sub.next_payment ?? "", renewal_date: sub.renewal_date ?? "", cancelled_on: sub.cancelled_on ?? "", payment_method: sub.payment_method ?? "", status: sub.status ?? "active", last_used: sub.last_used ?? "", notes: sub.notes ?? "" });
  const set = (p: Partial<typeof s>) => setS({ ...s, ...p });
  const body = { ...s, next_payment: s.next_payment || null, renewal_date: s.renewal_date || null, cancelled_on: s.cancelled_on || null, last_used: s.last_used || null };
  return (
    <Dialog title={sub.id ? t("Edit subscription") : t("Track a subscription")} onClose={onClose}>
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); run(async () => { await send(sub.id ? "PUT" : "POST", sub.id ? `/subscriptions/${sub.id}` : "/subscriptions", body); await refresh(); onClose(); }); }}>
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField label={t("Name")} value={s.name} onChange={(v) => set({ name: v })} required maxLength={120} /><TextField label={t("Provider")} value={s.provider} onChange={(v) => set({ provider: v })} maxLength={120} />
          <NumberField label={t("Price")} value={s.price} onChange={(v) => set({ price: v ?? 0 })} suffix={s.currency} /><SelectField label={t("Paid")} value={s.cadence} onChange={(v) => set({ cadence: v })} options={CADENCE.map(([k, l]) => [k, t(l)])} />
          <SelectField label={t("Category")} value={String(s.category_id ?? "")} onChange={(v) => set({ category_id: v ? Number(v) : null })} options={[["", t("Uncategorised")], ...cats.options(["expense"])]} /><TextField label={t("Payment method")} value={s.payment_method} onChange={(v) => set({ payment_method: v })} maxLength={60} />
          <TextField label={t("Next payment")} type="date" value={s.next_payment} onChange={(v) => set({ next_payment: v })} hint={s.merchant_key ? t("Empty uses the detected date.") : undefined} /><TextField label={t("Contract renewal")} type="date" value={s.renewal_date} onChange={(v) => set({ renewal_date: v })} />
          <TextField label={t("Last used")} type="date" value={s.last_used} onChange={(v) => set({ last_used: v })} hint={t("Only you know this. After 60 days it is flagged as unused.")} /><SelectField label={t("Status")} value={s.status} onChange={(v) => set({ status: v })} options={[["active", t("Active")], ["cancelled", t("Cancelled")]]} />
          {s.status === "cancelled" && <TextField label={t("Cancelled on")} type="date" value={s.cancelled_on} onChange={(v) => set({ cancelled_on: v })} />}
        </div><TextField label={t("Notes")} value={s.notes} onChange={(v) => set({ notes: v })} /><ErrorNote text={error} />
        <div className="flex justify-between">{sub.id ? <Button look="danger" busy={busy} onClick={() => run(async () => { await send("DELETE", `/subscriptions/${sub.id}`); await refresh(); onClose(); })}>{t("Delete")}</Button> : <span />}<Button look="main" type="submit" busy={busy}>{t("Save")}</Button></div>
      </form>
    </Dialog>
  );
}

export default function Subscriptions() {
  const { t, lang } = useT();
  const cats = useCategories();
  const refresh = useRefresh();
  const { data: d, error } = useApi<Data>("/subscriptions");
  const [edit, setEdit] = useState<Draft | null>(null);
  const [show, setShow] = useState<Recurring | null>(null);
  const act = useAction();
  if (!d) return <Loading error={error} />;
  const flag = (f: Flag): [string, "watch" | "risk" | "note"] => ({
    price: [t("{n} went from {a} to {b}.", { n: f.name ?? "", a: money(f.from, { cents: true }), b: money(f.to, { cents: true }) }), "watch"], unused: [t("{n} has not been used for {d} days and costs {a} per year.", { n: f.name ?? "", d: f.days ?? 0, a: money(f.annual) }), "watch"],
    renewal: [t("{n} renews in {d} days, for {a} per year.", { n: f.name ?? "", d: f.days ?? 0, a: money(f.annual) }), "note"], still_charged: [t("{n} is marked as cancelled but was charged {a} on {d}.", { n: f.name ?? "", a: money(f.to, { cents: true }), d: day(f.last, lang) }), "risk"],
    review: [t("{n} has been charged {c} times. Do you still use it? It costs {a} per year.", { n: f.name ?? "", c: f.count ?? 0, a: money(f.annual) }), "note"], overlap: [t("Similar services running together: {n}.", { n: f.names?.join(", ") ?? "" }), "watch"],
  } as Record<string, [string, "watch" | "risk" | "note"]>)[f.type] ?? [f.type, "note"];
  const total = d.annual_tracked + d.annual_detected;
  const digital = d.candidates.filter((c) => ["subscriptions", "sport", "telecom"].includes(c.category));
  const rest = d.candidates.filter((c) => !digital.includes(c));
  const table = (rows: Recurring[]) => (
    <div className="overflow-x-auto"><table className="data w-full"><thead><tr><th scope="col">{t("Name")}</th><th scope="col" className="hidden md:table-cell">{t("Category")}</th><th scope="col" className="r">{t("Amount")}</th><th scope="col" className="r hidden sm:table-cell">{t("Per year")}</th><th scope="col" className="r hidden sm:table-cell">{t("Next")}</th><th scope="col" /></tr></thead><tbody>{rows.map((c) => (
      <tr key={c.key}><td><button type="button" className="text-left hover:underline" onClick={() => setShow(c)}>{c.name}</button><span className="block text-sm text-muted">{t(c.cadence)}, {t("{n} payments", { n: c.count })}{c.price_change && c.price_change.pct > 0 && `, ${percent(c.price_change.pct, 0, true)}`}</span></td><td className="hidden md:table-cell">{cats.nameOf(c.category)}</td><td className="r num">{money(c.amount, { cents: true })}</td><td className="r hidden sm:table-cell"><Figure f={{ value: c.annual, kind: "estimate", how: "latest typical amount × payments per year", unit: "eur" }} /></td><td className="r hidden sm:table-cell">{day(c.next, lang)}</td>
        <td className="r"><Button look="quiet" onClick={() => setEdit({ name: c.name, merchant_key: c.key, price: c.last_amount, cadence: c.cadence, category_id: c.category_id })}>{t("Track")}</Button><Button look="quiet" busy={act.busy} onClick={() => act.run(async () => { await send("POST", "/subscriptions", { name: c.name, merchant_key: c.key, price: c.last_amount, cadence: c.cadence, status: "dismissed" }); await refresh(); })}>{t("Hide")}</Button></td></tr>))}</tbody></table></div>);
  return (
    <>
      <PageHead title={t("Subscriptions")} intro={t("Everything that leaves your account on a schedule.")}><Button look="main" onClick={() => setEdit({ name: "", price: 0, cadence: "monthly" })}>{t("Track a subscription")}</Button></PageHead>
      <p className="mb-9 max-w-[42rem] font-serif text-[1.6rem] leading-[1.45] sm:text-[1.9rem]">{t("Recurring payments cost you")} <Figure className="font-medium" f={{ value: total, kind: "estimate", how: "sum of annual costs, tracked and detected, counted once", unit: "eur" }} /> {t("per year, or")} <Figure f={{ value: total / 12, kind: "estimate", how: "annual cost ÷ 12", unit: "eur" }} /> {t("per month.")}</p>
      <ErrorNote text={act.error} />
      {d.flags.length > 0 && <Section title={t("Worth a look")} className="mb-10"><ul className="divide-y divide-line border-y border-line">{d.flags.map((f, i) => { const [text, tone] = flag(f); return <li key={i} className="flex flex-wrap items-center gap-x-3 gap-y-1 py-2.5"><span className="w-28 shrink-0"><Tag tone={tone}>{t(`flag_${f.type}`)}</Tag></span><span className="min-w-0 flex-1">{text}</span></li>; })}</ul></Section>}
      <Section title={t("Tracked by you")} className="mb-10">
        {!d.items.length ? <Empty title={t("Nothing tracked yet")} text={t("Track a detected payment below to add its renewal date, note when you last used it, or mark it as cancelled.")} /> : (
          <div className="overflow-x-auto"><table className="data w-full"><thead><tr><th scope="col">{t("Name")}</th><th scope="col" className="r">{t("Price")}</th><th scope="col" className="r hidden sm:table-cell">{t("Per year")}</th><th scope="col" className="r hidden md:table-cell">{t("Next payment")}</th><th scope="col" className="r hidden md:table-cell">{t("Renewal")}</th><th scope="col" className="r">{t("Status")}</th></tr></thead><tbody>{d.items.map((s) => (
            <tr key={s.id} className={cx(s.status !== "active" && "text-muted")}><td><button type="button" className="text-left hover:underline" onClick={() => setEdit(s)}>{s.name}</button>{s.provider && <span className="block text-sm text-muted">{s.provider}</span>}</td><td className="r num">{money(s.price, { cents: true, currency: s.currency })}<span className="block text-sm text-muted">{t(s.cadence)}</span></td><td className="r num hidden sm:table-cell">{money(s.annual, { currency: s.currency })}</td><td className="r hidden md:table-cell">{day(s.next_payment, lang)}</td><td className="r hidden md:table-cell">{day(s.renewal_date, lang)}</td><td className="r">{s.status === "active" ? <Tag tone="good">{t("Active")}</Tag> : <Tag>{t("Cancelled")}</Tag>}</td></tr>))}</tbody></table></div>)}
      </Section>
      {digital.length > 0 && <Section title={t("Subscriptions detected in your transactions")} className="mb-10">{table(digital)}</Section>}
      {rest.length > 0 && <Section title={t("Other recurring payments")}>{table(rest)}</Section>}
      {edit && <SubDialog sub={edit} onClose={() => setEdit(null)} />}
      {show && <TransactionsDialog title={show.name} query={`ids=${show.transaction_ids.join(",")}`} onClose={() => setShow(null)} />}
    </>
  );
}
