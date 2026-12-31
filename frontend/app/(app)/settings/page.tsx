"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useSWRConfig } from "swr";
import { Button, Check, Dialog, ErrorNote, Loading, PageHead, Section, SelectField, TextField, useAction } from "@/components/ui";
import { download, send, useApi } from "@/lib/api";
import { today } from "@/lib/format";
import { useCategories } from "@/lib/hooks";
import { useT } from "@/lib/i18n";
import type { Me } from "@/lib/types";

const COUNTRIES = ["FR", "BE", "CH", "LU", "DE", "ES", "IT", "PT", "NL", "IE", "AT", "GR", "PL", "CZ", "SE", "DK", "FI", "NO", "RO", "HU", "GB", "US", "CA", "MA", "TN", "DZ"];

export default function Settings() {
  const { t, lang } = useT();
  const { mutate } = useSWRConfig();
  const { data: me, error } = useApi<Me>("/me");
  const cats = useCategories();
  const [f, setF] = useState({ name: "", country: "FR", city: "", housing: "", employment: "", contract: "", currencies: "" });
  const [pw, setPw] = useState({ current: "", new: "" });
  const [done, setDone] = useState("");
  const [cat, setCat] = useState({ name: "", kind: "expense", nature: "variable", essential: false });
  const [del, setDel] = useState(false);
  const [word, setWord] = useState("");
  const a = useAction(), b = useAction(), c = useAction(), d = useAction();
  useEffect(() => { if (me) setF({ name: me.name, country: me.profile.country ?? "FR", city: me.profile.city ?? "", housing: me.profile.housing ?? "", employment: me.profile.employment ?? "", contract: me.profile.contract ?? "", currencies: (me.profile.currencies ?? []).join(", ") }); }, [me]);
  if (!me) return <Loading error={error} />;
  const patch = async (x: unknown) => { await send("PATCH", "/me", x); await mutate(() => true); };
  const names = new Intl.DisplayNames(lang, { type: "region" });
  return (
    <div className="max-w-4xl space-y-12">
      <PageHead title={t("Settings")} />
      <Section title={t("Language")}><SelectField hideLabel label={t("Language")} className="!w-56" value={lang} onChange={(v) => a.run(() => patch({ language: v }))} options={[["en", "English"], ["fr", "Français"]]} /></Section>
      <Section title={t("Your situation")} note={t("Used to rank news and to compare cities. It stays on this server.")}>
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); a.run(async () => { const { name, currencies, ...p } = f; await patch({ name, profile: { ...p, currencies: currencies.toUpperCase().split(/[ ,;]+/).filter((x) => /^[A-Z]{3}$/.test(x)) } }); setDone("profile"); }); }}>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <TextField label={t("Name")} value={f.name} onChange={(v) => setF({ ...f, name: v })} maxLength={120} />
            <SelectField label={t("Country")} value={f.country} onChange={(v) => setF({ ...f, country: v })} options={COUNTRIES.map((x): [string, string] => [x, names.of(x) ?? x]).sort((x, y) => x[1].localeCompare(y[1]))} />
            <TextField label={t("City")} value={f.city} onChange={(v) => setF({ ...f, city: v })} maxLength={80} />
            <SelectField label={t("Housing")} value={f.housing} onChange={(v) => setF({ ...f, housing: v })} options={[["", t("Not specified")], ["tenant", t("I rent")], ["mortgage", t("I own, with a mortgage")], ["owner", t("I own, paid off")], ["family", t("I live with family")]]} />
            <SelectField label={t("Work")} value={f.employment} onChange={(v) => setF({ ...f, employment: v })} options={[["", t("Not specified")], ["employed", t("Employed")], ["self_employed", t("Self-employed")], ["student", t("Student")], ["unemployed", t("Looking for work")], ["retired", t("Retired")]]} />
            <SelectField label={t("Contract")} value={f.contract} onChange={(v) => setF({ ...f, contract: v })} options={[["", t("Not specified")], ["cdi", t("Permanent (CDI)")], ["cdd", t("Fixed-term (CDD)")], ["interim", t("Temporary agency")], ["apprentice", t("Apprentice")], ["freelance", t("Freelance")], ["civil_servant", t("Civil servant")]]} />
            <TextField label={t("Other currencies you earn or spend")} value={f.currencies} onChange={(v) => setF({ ...f, currencies: v })} placeholder="USD, GBP" />
          </div><ErrorNote text={a.error} /><Button look="main" type="submit" busy={a.busy}>{done === "profile" ? t("Saved") : t("Save")}</Button></form>
      </Section>
      <Section title={t("AI and privacy")} note={me.ai.configured ? t("An AI provider is configured on this server (Anthropic, {m}). Nothing is sent until you turn it on here.", { m: me.ai.model ?? "" }) : t("No AI provider is configured on this server, so nothing is ever sent to one. The switches below take effect only if a key is added.")}>
        <div className="space-y-4">
          <Check label={t("Let the analyst use an AI model")} checked={!!me.settings.ai_enabled} onChange={(v) => a.run(() => patch({ ai_enabled: v }))} hint={t("Sends your questions and calculated totals, such as average spending, balances and goals, to the provider. Individual transactions are not sent.")} />
          <Check label={t("Also allow individual transactions")} checked={!!me.settings.ai_transactions} disabled={!me.settings.ai_enabled} onChange={(v) => a.run(() => patch({ ai_transactions: v }))} hint={t("Lets the model search dates, amounts and merchants when a question needs them.")} />
          <Check label={t("Let an AI model read your ideas")} checked={!!me.settings.ai_intellect} onChange={(v) => a.run(() => patch({ ai_intellect: v }))} hint={t("Applies to the worldview conversation and the companion. Sends what you write there, your saved positions and matching notes. Your finances are never included.")} />
          <p className="text-sm">{t("What the app remembers about your ideas is on its own page.")} <Link className="link" href="/worldview?view=memory">{t("Open memory settings")}</Link></p>
        </div>
      </Section>
      <Section title={t("Categories")} note={t("Fixed or variable and essential or not drive the statement, the emergency fund and the simulator.")}>
        <details><summary className="mb-2 text-muted hover:text-ink">{t("Show all {n}", { n: cats.list.length })}</summary><div className="overflow-x-auto"><table className="data w-full"><thead><tr><th scope="col">{t("Category")}</th><th scope="col">{t("Type")}</th><th scope="col">{t("Rhythm")}</th><th scope="col">{t("Essential")}</th></tr></thead><tbody>{cats.list.map((x) => (
          <tr key={x.id}><td>{cats.label(x)}</td><td className="text-muted">{t({ income: "Income", expense: "Expense", transfer: "Transfer" }[x.kind])}</td><td>{x.kind === "expense" && <SelectField hideLabel label={t("Rhythm of {c}", { c: cats.label(x) })} className="!min-h-8 !w-32 !py-0.5" value={x.nature} onChange={(v) => c.run(async () => { await send("PATCH", `/categories/${x.id}`, { nature: v }); await mutate(() => true); })} options={[["fixed", t("Fixed")], ["variable", t("Variable")]]} />}</td><td>{x.kind === "expense" && <input type="checkbox" aria-label={t("{c} is essential", { c: cats.label(x) })} checked={x.essential} onChange={(e) => c.run(async () => { await send("PATCH", `/categories/${x.id}`, { essential: e.target.checked }); await mutate(() => true); })} />}</td></tr>))}</tbody></table></div></details>
        <form className="mt-4 flex flex-wrap items-end gap-3" onSubmit={(e) => { e.preventDefault(); c.run(async () => { await send("POST", "/categories", cat); setCat({ ...cat, name: "" }); await mutate(() => true); }); }}><TextField label={t("New category")} value={cat.name} onChange={(v) => setCat({ ...cat, name: v })} required maxLength={80} /><SelectField label={t("Type")} value={cat.kind} onChange={(v) => setCat({ ...cat, kind: v })} options={[["expense", t("Expense")], ["income", t("Income")], ["transfer", t("Transfer")]]} /><Button type="submit" busy={c.busy}>{t("Add")}</Button></form><ErrorNote text={c.error} />
      </Section>
      <Section title={t("Password")} note={t("Changing it signs out every other device.")}>
        <form className="grid max-w-2xl items-start gap-4 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); b.run(async () => { await send("POST", "/me/password", pw); setPw({ current: "", new: "" }); setDone("password"); }); }}><TextField label={t("Current password")} type="password" autoComplete="current-password" value={pw.current} onChange={(v) => setPw({ ...pw, current: v })} required /><TextField label={t("New password")} type="password" autoComplete="new-password" minLength={12} value={pw.new} onChange={(v) => setPw({ ...pw, new: v })} required hint={t("At least 12 characters.")} /><div><Button type="submit" busy={b.busy}>{done === "password" ? t("Password changed") : t("Change password")}</Button><ErrorNote text={b.error} /></div></form>
      </Section>
      <Section title={t("Your data")} note={t("The export holds everything stored about you, as JSON files.")}>
        <div className="flex flex-wrap gap-2"><Button busy={d.busy} onClick={() => d.run(() => download("/me/export", null, `quasar-${today()}.zip`))}>{t("Export everything")}</Button><Button look="danger" onClick={() => setDel(true)}>{t("Delete my account")}</Button></div><ErrorNote text={del ? "" : d.error} />
      </Section>
      {del && <Dialog title={t("Delete my account")} onClose={() => setDel(false)}><p className="mb-4 text-muted">{t("This erases your account and all of its data from the database, permanently. Export first if you want a copy. Backups made by the server's operator are not affected.")}</p><form className="space-y-4" onSubmit={(e) => { e.preventDefault(); d.run(async () => { await send("POST", "/me/delete", { password: word }); location.assign("/login"); }); }}><TextField label={t("Your password")} type="password" autoComplete="current-password" value={word} onChange={setWord} required /><ErrorNote text={d.error} /><div className="flex justify-end"><Button look="danger" type="submit" busy={d.busy}>{t("Delete everything")}</Button></div></form></Dialog>}
    </div>
  );
}
