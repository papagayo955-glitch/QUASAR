"use client";
import Link from "next/link";
import { type ReactNode, useState } from "react";
import { send, useApi } from "@/lib/api";
import { day } from "@/lib/format";
import { useRefresh } from "@/lib/hooks";
import { useT } from "@/lib/i18n";
import type { Me } from "@/lib/types";
import type { EventItem } from "./events";
import { STATUS, TYPES } from "./events";
import { Button, cx, ErrorNote, Field, Loading, Tag, useAction } from "./ui";

export type Named = { key: string; name: string };
export type NoteItem = { id: number; item_id: number | null; kind: string; text: string; chapter: string; page: string; concepts: Named[]; resolved: boolean; created_at: string };
export type ResourceItem = { key: string; kind: string; title: string; authors: string; year: number | null; url: string; level: number; checked: string; why: string; learn: string; before: string; connects: Named[]; versus: { key: string; title: string; authors: string }[]; questions: string[]; item_id: number | null };
export type State = { consent_at: string | null; memory_off: string[]; categories: string[]; ai: boolean; ai_configured: boolean };
export type MyEvent = EventItem & { own_fields?: string[]; state: string };

/** Shows the explanation and the consent button until the person has agreed. Nothing about their ideas is stored before that. */
export function Consent({ children }: { children: ReactNode }) {
  const { data, error } = useApi<State>("/intellect");
  if (!data) return <Loading error={error} />;
  return data.consent_at ? <>{children}</> : <ConsentCard />;
}

export function ConsentCard() {
  const { t } = useT();
  const refresh = useRefresh();
  const act = useAction();
  return (
    <section className="max-w-[44rem] rounded-xl bg-panel p-6 sm:p-8">
      <h2 className="font-serif text-[1.5rem] !font-medium">{t("Before you write down what you think")}</h2>
      <p className="mt-3">{t("This part of the app keeps your notes, your reading, the positions you choose to save and your conversations. Ideas about ethics, politics and religion are sensitive, so nothing is stored until you agree.")}</p>
      <ul className="mt-4 list-disc space-y-1.5 pl-5 marker:text-muted">
        <li>{t("Only you can see it. It is stored in this app's own database, apart from your finances.")}</li>
        <li>{t("The financial side never reads it, and it is never used to sell or to persuade.")}</li>
        <li>{t("The app never guesses your politics, religion or identity. A position is recorded only when you save it.")}</li>
        <li>{t("Nothing goes to an AI provider unless you turn that on separately in Settings.")}</li>
        <li>{t("You can inspect, correct, export or erase all of it at any time.")}</li>
      </ul>
      <ErrorNote text={act.error} />
      <div className="mt-6 flex flex-wrap items-center gap-4"><Button look="main" busy={act.busy} onClick={() => act.run(async () => { await send("POST", "/intellect/consent"); await refresh(); })}>{t("I agree, start")}</Button><Link className="link" href="/observatory">{t("Browse world events without it")}</Link></div>
    </section>
  );
}

export function Concepts({ list, className }: { list: Named[]; className?: string }) {
  return <>{list.map((c, i) => <span key={c.key}>{i > 0 && ", "}<Link className={cx("link", className)} href={`/knowledge?concept=${c.key}`}>{c.name}</Link></span>)}</>;
}

export function EventRow({ e, big, children }: { e: MyEvent; big?: boolean; children?: ReactNode }) {
  const { t, lang } = useT();
  const { data: domains } = useApi<Record<string, string>>("/domains");
  const s = STATUS[e.status] ?? [e.status, "note"];
  const a = e.articles[0];
  return (
    <li className="py-3.5">
      <Link href={`/observatory?event=${e.id}`} className={cx("font-serif leading-snug hover:underline", big ? "text-[1.3rem]" : "text-[1.08rem]")}>{e.title}</Link>
      {big && e.summary && <p className="mt-1 line-clamp-2 max-w-[70ch] text-muted">{e.summary}</p>}
      <p className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted"><Tag tone={s[1]}>{t(s[0])}</Tag><span>{[domains?.[e.domain], ...(e.own_fields ?? [])].filter(Boolean).join(", ")}</span><span>{e.articles.length > 1 ? t("{n} articles", { n: e.articles.length }) : `${a.source} (${t(TYPES[a.source_type] ?? a.source_type)})`}, {day(e.last_published, lang)}</span>{e.state === "following" && <span className="text-green-ink">{t("Following")}</span>}</p>
      {children}
    </li>
  );
}

const LEVELS: Record<number, string> = { 1: "Accessible", 2: "Needs some background", 3: "Demanding" };

/** A recommendation always answers the same six questions. */
export function ResourceRow({ r, open }: { r: ResourceItem; open?: boolean }) {
  const { t, lang } = useT();
  const refresh = useRefresh();
  const act = useAction();
  const rows: [string, ReactNode][] = [["Why it is suggested", r.why], ["What you will learn", r.learn], ["Useful beforehand", r.before], ["Connects to", r.connects.length ? <Concepts list={r.connects} /> : ""],
    ["Competing view", r.versus.map((v) => `${v.title} (${v.authors})`).join(", ")], ["Questions it helps with", r.questions.length ? <ul className="space-y-1">{r.questions.map((q) => <li key={q}>{q}</li>)}</ul> : ""]];
  return (
    <li className="py-4">
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2"><div className="min-w-0 flex-1 basis-64"><a className="font-serif text-[1.12rem] leading-snug hover:underline" href={r.url} target="_blank" rel="noopener noreferrer">{r.title}</a><p className="text-sm text-muted">{r.authors}{r.year ? `, ${r.year}` : ""}. {t(`kind_${r.kind}`)}. {t(LEVELS[r.level])}.</p></div>
        {r.item_id ? <Link className="text-sm text-green-ink" href={`/library?item=${r.item_id}`}>{t("In your library")}</Link> : <Button busy={act.busy} onClick={() => act.run(async () => { await send("POST", "/library", { catalogue_key: r.key }); await refresh(); })}>{t("Add to library")}</Button>}</div>
      <p className="mt-1.5 max-w-[70ch]">{r.why || r.learn}</p><ErrorNote text={act.error} />
      <details className="mt-1.5" open={open}><summary className="w-fit text-sm text-muted hover:text-ink">{t("More about this suggestion")}</summary>
        <dl className="mt-2 max-w-[75ch] space-y-1.5 text-[0.95rem]">{rows.filter(([, v]) => v).map(([l, v]) => <div key={l} className="grid gap-x-4 sm:grid-cols-[11rem_1fr]"><dt className="text-muted">{t(l)}</dt><dd>{v}</dd></div>)}
          <div className="grid gap-x-4 sm:grid-cols-[11rem_1fr]"><dt className="text-muted">{t("Existence checked")}</dt><dd>{day(r.checked, lang)}</dd></div></dl></details>
    </li>
  );
}

/** Adds and removes ideas from the reference map. */
export function ConceptPicker({ value, onChange, all, label }: { value: string[]; onChange: (v: string[]) => void; all: Named[]; label: string }) {
  const { t } = useT();
  const [pick, setPick] = useState("");
  const names = new Map(all.map((c) => [c.key, c.name]));
  return (
    <Field label={label}>{(id) => (
      <div className="flex flex-wrap items-center gap-1.5">
        {value.map((k) => <span key={k} className="inline-flex items-center gap-1 rounded bg-raised py-0.5 pl-2 pr-1 text-sm">{names.get(k) ?? k}<button type="button" className="px-1 text-muted hover:text-ink" aria-label={t("Remove {x}", { x: names.get(k) ?? k })} onClick={() => onChange(value.filter((x) => x !== k))}>×</button></span>)}
        <select id={id} className="input !w-auto max-w-full" value={pick} onChange={(e) => { if (e.target.value) onChange([...value, e.target.value]); setPick(""); }}><option value="">{t("Add an idea or thinker")}</option>{all.filter((c) => !value.includes(c.key)).map((c) => <option key={c.key} value={c.key}>{c.name}</option>)}</select>
      </div>)}</Field>
  );
}

export function TextArea({ label, value, onChange, rows = 4, hint, required, placeholder }: { label: string; value: string; onChange: (v: string) => void; rows?: number; hint?: ReactNode; required?: boolean; placeholder?: string }) {
  return <Field label={label} hint={hint}>{(id, d) => <textarea id={id} aria-describedby={d} className="input" rows={rows} value={value} required={required} placeholder={placeholder} onChange={(e) => onChange(e.target.value)} />}</Field>;
}

/** What is stored in this browser session only: which AI state applies to the ideas side. */
export function AiLine() {
  const { t } = useT();
  const { data: me } = useApi<Me>("/me");
  const { data: st } = useApi<State>("/intellect");
  if (!st || !me) return null;
  return <p className="text-sm text-muted">{st.ai ? t("Your words here are sent to Anthropic ({m}) to prepare replies. You can stop this in Settings.", { m: me.ai.model ?? "" }) : t("Replies come from written rules and a reference map on this server. Nothing you write leaves it.")}</p>;
}
