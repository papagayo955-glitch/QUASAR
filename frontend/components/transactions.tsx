"use client";
import { useState } from "react";
import { send, useApi } from "@/lib/api";
import { day, money, parseNumber, today } from "@/lib/format";
import { useCategories, useRefresh } from "@/lib/hooks";
import { useT } from "@/lib/i18n";
import type { Account, Tx } from "@/lib/types";
import { Button, Check, cx, Dialog, ErrorNote, Loading, NumberField, Segmented, SelectField, TextField, useAction } from "./ui";

export type TxPage = { total: number; money_in: number; money_out: number; page: number; size: number; items: Tx[] };

export function TxTable({ items, onEdit, accounts }: { items: Tx[]; onEdit?: (t: Tx) => void; accounts?: Account[] }) {
  const { t, lang } = useT();
  const cats = useCategories();
  return (
    <div className="overflow-x-auto">
      <table className="data w-full">
        <thead><tr><th scope="col">{t("Date")}</th><th scope="col">{t("Description")}</th><th scope="col" className="hidden md:table-cell">{t("Category")}</th>{accounts && <th scope="col" className="hidden xl:table-cell">{t("Account")}</th>}<th scope="col" className="r">{t("Amount")}</th></tr></thead>
        <tbody>{items.map((x) => (
          <tr key={x.id} className={cx(onEdit && "hover:bg-panel")}>
            <td className="whitespace-nowrap text-muted">{day(x.date, lang)}</td>
            <td className="min-w-0 max-w-[26rem]">
              {onEdit ? <button type="button" className="block max-w-full truncate text-left hover:underline" onClick={() => onEdit(x)}>{x.merchant || x.description || t("No description")}</button> : x.merchant || x.description}
              {x.description && x.description !== x.merchant && <span className="block truncate text-sm text-muted">{x.description}</span>}
              <span className="block text-sm text-muted md:hidden">{cats.name(x.category_id)}</span>
            </td>
            <td className="hidden md:table-cell">{cats.name(x.category_id)}</td>
            {accounts && <td className="hidden text-muted xl:table-cell">{accounts.find((a) => a.id === x.account_id)?.name}</td>}
            <td className={cx("r num", x.amount > 0 && "text-green-ink")}>{money(x.amount, { cents: true, sign: x.amount > 0, currency: x.currency })}</td>
          </tr>))}</tbody>
      </table>
    </div>
  );
}

export function TransactionsDialog({ title, query, onClose }: { title: string; query: string; onClose: () => void }) {
  const { t } = useT();
  const { data, error } = useApi<TxPage>(`/transactions?${query}`);
  return (
    <Dialog title={title} onClose={onClose} wide>
      {data ? <><p className="mb-2 text-muted">{t("{n} transactions, {out} spent, {in} received.", { n: data.total, out: money(data.money_out, { cents: true }), in: money(data.money_in, { cents: true }) })}</p><TxTable items={data.items} /></> : <Loading error={error} />}
    </Dialog>
  );
}

export function TxDialog({ tx, accounts, onClose }: { tx: Tx | null; accounts: Account[]; onClose: () => void }) {
  const { t } = useT();
  const cats = useCategories();
  const refresh = useRefresh();
  const { busy, error, run } = useAction();
  const [dir, setDir] = useState<"out" | "in">(tx && tx.amount > 0 ? "in" : "out");
  const [amount, setAmount] = useState<number | null>(tx ? Math.abs(tx.amount) : 0);
  const [f, setF] = useState({ account_id: String(tx?.account_id ?? accounts[0]?.id ?? ""), date: tx?.date ?? today(), merchant: tx?.merchant ?? "", description: tx?.description ?? "", category_id: String(tx?.category_id ?? ""), notes: tx?.notes ?? "", currency: tx?.currency ?? "" });
  const [spread, setSpread] = useState(false);
  const set = (k: keyof typeof f) => (v: string) => setF({ ...f, [k]: v });
  const changed = tx && f.category_id !== String(tx.category_id ?? "");
  const save = () => run(async () => {
    const body = { ...f, account_id: Number(f.account_id), category_id: f.category_id ? Number(f.category_id) : null, amount: (dir === "out" ? -1 : 1) * Math.abs(amount ?? 0), description: f.description || f.merchant, currency: f.currency || null, apply_to_merchant: spread };
    await send(tx ? "PUT" : "POST", tx ? `/transactions/${tx.id}` : "/transactions", body);
    await refresh();
    onClose();
  });
  return (
    <Dialog title={tx ? t("Edit transaction") : t("Add transaction")} onClose={onClose}>
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save(); }}>
        <Segmented label={t("Direction")} value={dir} onChange={setDir} options={[["out", t("Expense")], ["in", t("Income")]]} />
        <div className="grid gap-4 sm:grid-cols-2">
          <NumberField label={t("Amount")} value={amount} onChange={setAmount} suffix={f.currency || accounts.find((a) => String(a.id) === f.account_id)?.currency || "EUR"} />
          <TextField label={t("Date")} type="date" value={f.date} onChange={set("date")} required />
          <TextField label={t("Merchant")} value={f.merchant} onChange={set("merchant")} maxLength={160} />
          <SelectField label={t("Category")} value={f.category_id} onChange={set("category_id")} options={[["", tx ? t("Uncategorised") : t("Suggest one for me")], ...cats.options()]} />
          <TextField label={t("Description")} value={f.description} onChange={set("description")} maxLength={500} />
          <SelectField label={t("Account")} value={f.account_id} onChange={set("account_id")} options={accounts.map((a) => [String(a.id), a.name])} />
          <TextField label={t("Currency")} value={f.currency} onChange={(v) => set("currency")(v.toUpperCase().slice(0, 3))} placeholder={t("Same as the account")} />
        </div>
        <TextField label={t("Notes")} value={f.notes} onChange={set("notes")} />
        {changed && f.merchant && f.category_id && <Check label={t("Use this category for every payment to {m}", { m: f.merchant })} checked={spread} onChange={setSpread} hint={t("Past ones are updated and future imports will suggest it.")} />}
        {tx?.original && <details className="text-sm"><summary className="text-muted">{t("Original line from the bank file")}</summary><dl className="mt-2 rounded bg-page p-3">{Object.entries(tx.original).map(([k, v]) => <div key={k} className="flex justify-between gap-4"><dt className="text-muted">{k}</dt><dd className="break-all text-right">{v}</dd></div>)}</dl></details>}
        <ErrorNote text={error} />
        <div className="flex justify-between gap-2">
          {tx ? <Button look="danger" busy={busy} onClick={() => run(async () => { await send("DELETE", `/transactions/${tx.id}`); await refresh(); onClose(); })}>{t("Delete")}</Button> : <span />}
          <Button look="main" type="submit" busy={busy} disabled={!amount || !f.account_id}>{t("Save")}</Button>
        </div>
      </form>
    </Dialog>
  );
}

export function AccountDialog({ account, onClose }: { account: Account | null; onClose: (id?: number) => void }) {
  const { t } = useT();
  const refresh = useRefresh();
  const { busy, error, run } = useAction();
  const [f, setF] = useState({ name: account?.name ?? "", kind: account?.kind ?? "checking", currency: account?.currency ?? "EUR", opening_balance: account?.opening_balance ?? 0, opening_date: account?.opening_date ?? today() });
  const [real, setReal] = useState("");
  const [sure, setSure] = useState(false);
  return (
    <Dialog title={account ? t("Edit account") : t("Add account")} onClose={() => onClose()}>
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); run(async () => { const r = await send<{ id: number } | undefined>(account ? "PUT" : "POST", account ? `/accounts/${account.id}` : "/accounts", f); await refresh(); onClose(r?.id); }); }}>
        <TextField label={t("Name")} value={f.name} onChange={(v) => setF({ ...f, name: v })} required maxLength={120} placeholder={t("For example Current account")} />
        <div className="grid gap-4 sm:grid-cols-2">
          <SelectField label={t("Type")} value={f.kind} onChange={(v) => setF({ ...f, kind: v })} options={[["checking", t("Current account")], ["savings", t("Savings")], ["investment", t("Investments")], ["loan", t("Loan")]]} />
          <TextField label={t("Currency")} value={f.currency} onChange={(v) => setF({ ...f, currency: v.toUpperCase().slice(0, 3) })} />
          <NumberField label={t("Opening balance")} value={f.opening_balance} onChange={(v) => setF({ ...f, opening_balance: v ?? 0 })} suffix={f.currency} hint={f.kind === "loan" ? t("Enter what you still owe as a negative amount.") : undefined} />
          <TextField label={t("On this date")} type="date" value={f.opening_date} onChange={(v) => setF({ ...f, opening_date: v })} hint={t("Transactions before it are not added to the balance.")} />
        </div>
        <ErrorNote text={error} />
        <div className="flex justify-end"><Button look="main" type="submit" busy={busy}>{t("Save")}</Button></div>
      </form>
      {account && (
        <div className="mt-5 space-y-4 border-t border-line pt-4">
          <div className="flex items-end gap-2"><TextField className="flex-1" label={t("Balance your bank shows today")} value={real} onChange={setReal} hint={t("Adjusts the opening balance so both agree.")} />
            <Button className="mb-7" busy={busy} disabled={parseNumber(real) === null} onClick={() => run(async () => { await send("POST", `/accounts/${account.id}/reconcile`, { balance: parseNumber(real) }); await refresh(); onClose(); })}>{t("Match")}</Button></div>
          {sure ? <p>{t("This also deletes its {n} transactions.", { n: account.transactions })} <Button look="danger" busy={busy} onClick={() => run(async () => { await send("DELETE", `/accounts/${account.id}`); await refresh(); onClose(); })}>{t("Delete account and transactions")}</Button></p> : <Button look="danger" onClick={() => setSure(true)}>{t("Delete account")}</Button>}
        </div>
      )}
    </Dialog>
  );
}
