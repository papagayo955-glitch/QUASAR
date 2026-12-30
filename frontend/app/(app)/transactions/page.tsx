"use client";
import { useDeferredValue, useState } from "react";
import { ImportDialog } from "@/components/import";
import { AccountDialog, TxDialog, type TxPage, TxTable } from "@/components/transactions";
import { Button, Confirm, Empty, Loading, PageHead, Section, SelectField, TextField } from "@/components/ui";
import { send, useApi } from "@/lib/api";
import { day, money } from "@/lib/format";
import { useCategories, useRefresh } from "@/lib/hooks";
import { useT } from "@/lib/i18n";
import type { Account, Tx } from "@/lib/types";

type Batch = { id: number; filename: string; created_at: string; rows: number; account_id: number };
const KIND = { checking: "Current account", savings: "Savings", investment: "Investments", loan: "Loan" } as Record<string, string>;

export default function Transactions() {
  const { t, lang } = useT();
  const cats = useCategories();
  const refresh = useRefresh();
  const [f, setF] = useState({ q: "", category_id: "", account_id: "", start: "", end: "", direction: "" });
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState<"tx" | "import" | "account" | null>(null);
  const [tx, setTx] = useState<Tx | null>(null);
  const [acc, setAcc] = useState<Account | null>(null);
  const [undo, setUndo] = useState<Batch | null>(null);
  const q = useDeferredValue(f);
  const qs = new URLSearchParams(Object.entries(q).filter(([, v]) => v)).toString();
  const { data, error } = useApi<TxPage>(`/transactions?${qs}&page=${page}`);
  const { data: accounts } = useApi<Account[]>("/accounts");
  const { data: batches } = useApi<Batch[]>("/imports");
  const set = (k: keyof typeof f) => (v: string) => { setF({ ...f, [k]: v }); setPage(1); };
  const pages = data ? Math.max(1, Math.ceil(data.total / data.size)) : 1;
  return (
    <>
      <PageHead title={t("Transactions")}>
        <div className="flex flex-wrap gap-2"><Button disabled={!accounts?.length} onClick={() => { setTx(null); setOpen("tx"); }}>{t("Add transaction")}</Button><Button look="main" disabled={!accounts?.length} onClick={() => setOpen("import")}>{t("Import a CSV file")}</Button></div>
      </PageHead>
      <Section title={t("Accounts")} className="mb-9" aside={<Button look="quiet" onClick={() => { setAcc(null); setOpen("account"); }}>{t("Add account")}</Button>}>
        {accounts && !accounts.length && <Empty title={t("No account yet")} text={t("Transactions belong to an account. Add your current account first.")}><Button look="main" onClick={() => setOpen("account")}>{t("Add account")}</Button></Empty>}
        <ul className="flex flex-wrap gap-3">{accounts?.map((a) => (
          <li key={a.id}><button type="button" className="panel min-w-56 !px-4 !py-3 text-left hover:bg-raised" onClick={() => { setAcc(a); setOpen("account"); }}>
            <span className="block">{a.name}</span><span className="num block text-lg font-semibold">{a.balance === null ? t("No exchange rate") : money(a.balance, { cents: true })}</span><span className="block text-sm text-muted">{t(KIND[a.kind])}, {t("{n} transactions", { n: a.transactions })}</span></button></li>))}</ul>
      </Section>
      <div className="mb-4 grid grid-cols-2 gap-3 md:grid-cols-6">
        <TextField className="col-span-2" label={t("Search")} type="search" value={f.q} onChange={set("q")} />
        <SelectField label={t("Category")} value={f.category_id} onChange={set("category_id")} options={[["", t("All")], ...cats.options()]} />
        <SelectField label={t("Direction")} value={f.direction} onChange={set("direction")} options={[["", t("All")], ["out", t("Expenses")], ["in", t("Income")]]} />
        <TextField label={t("From")} type="date" value={f.start} onChange={set("start")} />
        <TextField label={t("To")} type="date" value={f.end} onChange={set("end")} />
      </div>
      {!data ? <Loading error={error} /> : (
        <>
          <p className="mb-2 text-muted">{t("{n} transactions, {out} spent, {in} received.", { n: data.total, out: money(data.money_out, { cents: true }), in: money(data.money_in, { cents: true }) })}</p>
          <TxTable items={data.items} accounts={accounts} onEdit={(x) => { setTx(x); setOpen("tx"); }} />
          {pages > 1 && <nav aria-label={t("Pages")} className="mt-4 flex items-center gap-3"><Button disabled={page <= 1} onClick={() => setPage(page - 1)}>{t("Previous")}</Button><span className="num text-muted">{t("Page {a} of {b}", { a: page, b: pages })}</span><Button disabled={page >= pages} onClick={() => setPage(page + 1)}>{t("Next")}</Button></nav>}
        </>
      )}
      {!!batches?.length && <Section title={t("Imported files")} className="mt-10"><table className="data w-full max-w-3xl"><tbody>{batches.map((b) => <tr key={b.id}><td>{b.filename}</td><td className="text-muted">{day(b.created_at, lang)}</td><td className="r">{t("{n} transactions", { n: b.rows })}</td><td className="r"><Button look="quiet" onClick={() => setUndo(b)}>{t("Undo import")}</Button></td></tr>)}</tbody></table></Section>}
      {open === "tx" && accounts && <TxDialog tx={tx} accounts={accounts} onClose={() => setOpen(null)} />}
      {open === "import" && accounts && <ImportDialog accounts={accounts} onClose={() => setOpen(null)} />}
      {open === "account" && <AccountDialog account={acc} onClose={() => setOpen(null)} />}
      {undo && <Confirm title={t("Undo import")} text={t("The {n} transactions from {f} will be deleted, including any you edited.", { n: undo.rows, f: undo.filename })} action={t("Delete them")} onClose={() => setUndo(null)} onConfirm={async () => { await send("DELETE", `/imports/${undo.id}`); await refresh(); }} />}
    </>
  );
}
