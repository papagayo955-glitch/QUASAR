"use client";
import { useRef, useState } from "react";
import { send } from "@/lib/api";
import { day, money } from "@/lib/format";
import { useCategories, useRefresh } from "@/lib/hooks";
import { useT } from "@/lib/i18n";
import type { Account } from "@/lib/types";
import { Button, Check, cx, Dialog, ErrorNote, Field, SelectField, Tag, useAction } from "./ui";

type Row = { row: number; date: string | null; amount: number | null; description: string; merchant: string; currency: string; category_id: number | null; category_reason: string; problem: string; duplicate: boolean; repeat: boolean };
type Mapping = Record<"date" | "description" | "amount" | "debit" | "credit" | "type" | "merchant" | "currency", number | null> & { date_order: string; date_ambiguous?: boolean; invert: boolean };
type Preview = { batch_id: number; filename: string; header: string[]; mapping: Mapping; ready: boolean; rows: Row[]; sample: string[][]; summary: { total: number; importable: number; duplicates: number; repeats: number; problems: number; money_in: number; money_out: number } };
const FIELDS = [["date", "Date"], ["description", "Description"], ["amount", "Amount"], ["debit", "Debit"], ["credit", "Credit"], ["merchant", "Merchant"], ["type", "Type"], ["currency", "Currency"]] as const;

export function ImportDialog({ accounts, onClose }: { accounts: Account[]; onClose: () => void }) {
  const { t, lang } = useT();
  const cats = useCategories();
  const refresh = useRefresh();
  const { busy, error, run } = useAction();
  const file = useRef<HTMLInputElement>(null);
  const [account, setAccount] = useState(String(accounts[0]?.id ?? ""));
  const [p, setP] = useState<Preview | null>(null);
  const [skip, setSkip] = useState<Set<number>>(new Set());
  const [dup, setDup] = useState<Set<number>>(new Set());
  const [chosen, setChosen] = useState<Record<number, number>>({});
  const [shown, setShown] = useState(100);
  const [done, setDone] = useState<{ imported: number; before_opening: boolean } | null>(null);

  const upload = () => run(async () => {
    const f = file.current?.files?.[0];
    if (!f) throw new Error("Choose a file first.");
    const body = new FormData();
    body.set("account_id", account);
    body.set("file", f);
    setP(await send<Preview>("POST", "/imports", body));
  });
  const remap = (m: Partial<Mapping>) => run(async () => {
    setP(await send<Preview>("POST", `/imports/${p!.batch_id}/preview`, { ...p!.mapping, ...m }));
    setSkip(new Set()); setDup(new Set()); setChosen({});
  });
  const cancel = () => { if (p && !done) void send("DELETE", `/imports/${p.batch_id}`).catch(() => {}); onClose(); };
  const included = (r: Row) => !r.problem && (r.duplicate ? dup.has(r.row) : !skip.has(r.row));
  const count = p?.rows.filter(included).length ?? 0;
  const toggle = (r: Row) => { const [s, set] = r.duplicate ? [dup, setDup] : [skip, setSkip]; const n = new Set(s); if (!n.delete(r.row)) n.add(r.row); set(n); };

  if (done) return (
    <Dialog title={t("Import finished")} onClose={onClose}>
      <p>{t("{n} transactions were added. You can undo this import at any time from the Transactions page.", { n: done.imported })}</p>
      {done.before_opening && <p className="mt-3 rounded-md bg-[#2b2210] px-3 py-2 text-amber">{t("Some are older than the account's opening date, so they do not count in its balance. Open the account and enter the balance your bank shows today to fix this.")}</p>}
      <div className="mt-5 flex justify-end"><Button look="main" onClick={onClose}>{t("Close")}</Button></div>
    </Dialog>
  );
  if (!p) return (
    <Dialog title={t("Import a CSV file")} onClose={onClose}>
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); upload(); }}>
        <SelectField label={t("Account")} value={account} onChange={setAccount} options={accounts.map((a) => [String(a.id), a.name])} />
        <Field label={t("File")} hint={t("CSV with ; , or tab separators, up to 5 MB. French formats such as 1 234,56 and 31/12/2026 are recognised.")}>{(id, d) => <input ref={file} id={id} aria-describedby={d} type="file" accept=".csv,.txt,.tsv,text/csv" required className="input file:mr-3 file:border-0 file:bg-transparent file:text-green-ink" />}</Field>
        <p className="text-sm text-muted">{t("Nothing is saved until you confirm the preview.")}</p>
        <ErrorNote text={error} />
        <div className="flex justify-end"><Button look="main" type="submit" busy={busy}>{t("Preview")}</Button></div>
      </form>
    </Dialog>
  );
  const cols: [string, string][] = [["", t("Not in this file")], ...p.header.map((h, i): [string, string] => [String(i), h])];
  return (
    <Dialog title={t("Check before importing")} onClose={cancel} wide>
      <details open={!p.ready || p.mapping.date_ambiguous} className="mb-4 rounded-lg bg-page p-3">
        <summary className="font-medium">{t("Columns")}</summary>
        <div className="mt-3 grid grid-cols-2 gap-3 md:grid-cols-4">
          {FIELDS.map(([k, l]) => <SelectField key={k} label={t(l)} value={p.mapping[k] === null ? "" : String(p.mapping[k])} options={cols} onChange={(v) => remap({ [k]: v === "" ? null : Number(v) })} />)}
          <SelectField label={t("Date order")} value={p.mapping.date_order} onChange={(v) => remap({ date_order: v })} options={[["dmy", t("Day, month, year")], ["mdy", t("Month, day, year")], ["ymd", t("Year, month, day")]]} hint={p.mapping.date_ambiguous ? t("Dates in this file can be read two ways. Check this.") : undefined} />
          <div className="self-end pb-2"><Check label={t("Reverse the sign of amounts")} checked={p.mapping.invert} onChange={(v) => remap({ invert: v })} /></div>
        </div>
      </details>
      {!p.ready ? <p className="text-amber">{t("Choose which columns hold the date and the amount.")}</p> : (
        <>
          <p className="mb-3">{t("{n} rows: {ok} new, {dup} already recorded, {bad} unreadable.", { n: p.summary.total, ok: p.summary.importable, dup: p.summary.duplicates, bad: p.summary.problems })} <span className="text-muted">{t("New rows add {in} in and {out} out.", { in: money(p.summary.money_in, { cents: true }), out: money(p.summary.money_out, { cents: true }) })}</span></p>
          <div className="max-h-[45dvh] overflow-auto rounded-lg border border-line px-3">
            <table className="data w-full min-w-[44rem]">
              <thead className="sticky top-0 bg-panel"><tr><th scope="col"><span className="sr-only">{t("Include")}</span></th><th scope="col">{t("Date")}</th><th scope="col">{t("Description")}</th><th scope="col">{t("Category")}</th><th scope="col" className="r">{t("Amount")}</th></tr></thead>
              <tbody>{p.rows.slice(0, shown).map((r) => (
                <tr key={r.row} className={cx(!included(r) && "opacity-55")}>
                  <td><input type="checkbox" aria-label={t("Include row {n}", { n: r.row + 1 })} checked={included(r)} disabled={!!r.problem} onChange={() => toggle(r)} /></td>
                  <td className="whitespace-nowrap">{day(r.date, lang)}</td>
                  <td><span className="block max-w-[22rem] truncate" title={r.description}>{r.description}</span>{r.problem && <Tag tone="risk">{r.problem === "date" ? t("Unreadable date") : t("Unreadable amount")}</Tag>}{r.duplicate && <Tag tone="watch">{t("Already recorded")}</Tag>}{r.repeat && <Tag>{t("Identical to another row")}</Tag>}</td>
                  <td><SelectField hideLabel label={t("Category for row {n}", { n: r.row + 1 })} className="!min-h-8 !py-0.5 text-sm" value={String(chosen[r.row] ?? r.category_id ?? "")} onChange={(v) => setChosen({ ...chosen, [r.row]: Number(v) })} options={[["", t("Uncategorised")], ...cats.options()]} /></td>
                  <td className="r num">{money(r.amount, { cents: true, currency: r.currency })}</td>
                </tr>))}</tbody>
            </table>
            {p.rows.length > shown && <Button look="quiet" className="my-2" onClick={() => setShown(shown + 200)}>{t("Show more rows ({n} left)", { n: p.rows.length - shown })}</Button>}
          </div>
        </>
      )}
      <ErrorNote text={error} />
      <div className="mt-4 flex justify-end gap-2"><Button onClick={cancel}>{t("Cancel")}</Button>
        <Button look="main" busy={busy} disabled={!p.ready || !count} onClick={() => run(async () => {
          const r = await send<{ imported: number; before_opening: boolean }>("POST", `/imports/${p.batch_id}/commit`, { skip: [...skip], include_duplicates: [...dup], categories: chosen });
          await refresh();
          setDone(r);
        })}>{t("Import {n} transactions", { n: count })}</Button></div>
    </Dialog>
  );
}
