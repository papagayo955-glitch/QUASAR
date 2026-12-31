"use client";
import { useState } from "react";
import { send, useApi } from "@/lib/api";
import { day, moment } from "@/lib/format";
import { useRefresh } from "@/lib/hooks";
import { useT } from "@/lib/i18n";
import { Button, ErrorNote, Loading, Section, SelectField, Tag, TextField, useAction } from "./ui";

export type ArticleItem = { id: number; title: string; summary: string; url: string; author: string; published_at: string; event_date: string | null; source: string; source_type: string; reliability: string; language: string; nature: string };
export type EventItem = { id: number; title: string; summary: string; domain: string; topics: string[]; scope: string; status: string; evidence_quality: string; uncertainty: string; actors: string[]; significance: number; first_published: string; last_published: string; articles: ArticleItem[] };
export type Freshness = { last_success: string | null; sources: number; enabled: number; failing: number; articles: number };

export const STATUS: Record<string, [string, "good" | "watch" | "note" | "risk"]> = { confirmed: ["Confirmed", "good"], developing: ["Developing", "watch"], allegation: ["Allegation", "risk"], analysis: ["Analysis", "note"], speculation: ["Speculation", "note"], research: ["Research", "note"] };
export const TYPES: Record<string, string> = { official: "Official", research: "Peer-reviewed journal", preprint: "Preprint, not yet reviewed", journalism: "Journalism", investigative: "Investigative journalism", essay: "Essay" };

export function EventMeta({ e }: { e: EventItem }) {
  const { t, lang } = useT();
  const s = STATUS[e.status] ?? [e.status, "note"];
  const a = e.articles[0];
  return (
    <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted">
      <Tag tone={s[1]}>{t(s[0])}</Tag>
      <span>{a.source} ({t(TYPES[a.source_type] ?? a.source_type)}), {t("published")} {day(a.published_at, lang)}{a.event_date && `, ${t("event on")} ${day(a.event_date, lang)}`}</span>
      {e.articles.length > 1 && <details className="basis-full"><summary className="w-fit">{t("{n} articles on this", { n: e.articles.length })}</summary><ul className="mt-1 space-y-0.5">{e.articles.map((x) => <li key={x.id}><a className="link" href={x.url} target="_blank" rel="noopener noreferrer">{x.title}</a>, {x.source}, {day(x.published_at, lang)}</li>)}</ul></details>}
    </div>
  );
}

export function FreshnessLine({ f }: { f: Freshness }) {
  const { t, lang } = useT();
  return <p className="text-sm text-muted">{f.last_success ? t("Last fetched {d}. {n} articles stored from {s} sources.", { d: moment(f.last_success, lang), n: f.articles, s: f.enabled }) : t("Sources have not been fetched yet.")} {f.failing > 0 && <span className="text-amber">{t("{n} sources failed on the last attempt.", { n: f.failing })}</span>}</p>;
}

type SourceRow = { id: number; name: string; url: string; homepage: string; source_type: string; reliability: string; domains: string[]; language: string; enabled: boolean; status: string; error: string; last_success: string | null };

export function SourcesPanel() {
  const { t, lang } = useT();
  const refresh = useRefresh();
  const { data, error } = useApi<SourceRow[]>("/sources");
  const { data: domains } = useApi<Record<string, string>>("/domains");
  const act = useAction();
  const [n, setN] = useState({ name: "", url: "", source_type: "journalism", domain: "economy", language: "en" });
  if (!data) return <Loading error={error} />;
  return (
    <div className="space-y-10">
      <Section title={t("Sources")} note={t("Public feeds, read as their publishers offer them. Only headlines, summaries and links are stored. Reliability describes the kind of publisher, not each article.")}>
        <div className="overflow-x-auto"><table className="data w-full"><thead><tr><th scope="col">{t("Source")}</th><th scope="col" className="hidden sm:table-cell">{t("Type")}</th><th scope="col" className="hidden md:table-cell">{t("Categories")}</th><th scope="col" className="hidden lg:table-cell">{t("Last fetched")}</th><th scope="col" className="r">{t("Used")}</th></tr></thead><tbody>{data.map((s) => (
          <tr key={s.id}><td><a className="hover:underline" href={s.homepage} target="_blank" rel="noopener noreferrer">{s.name}</a>{s.status === "error" && <span className="block text-sm text-red">{s.error}</span>}</td><td className="hidden sm:table-cell">{t(TYPES[s.source_type] ?? s.source_type)}<span className="block text-sm text-muted">{t(`rel_${s.reliability}`)}</span></td><td className="hidden text-muted md:table-cell">{s.domains.map((d) => domains?.[d] ?? d).join(", ")}</td><td className="hidden text-muted lg:table-cell">{moment(s.last_success, lang)}</td>
            <td className="r"><input type="checkbox" aria-label={t("Use {s}", { s: s.name })} checked={s.enabled} onChange={(e) => act.run(async () => { await send("PATCH", `/sources/${s.id}`, { enabled: e.target.checked }); await refresh(); })} /></td></tr>))}</tbody></table></div>
      </Section>
      <Section title={t("Add a feed")} note={t("RSS or Atom. The address is tested before it is added. New feeds start at medium reliability.")}>
        <form className="grid items-end gap-3 sm:grid-cols-2 lg:grid-cols-[1fr_2fr_1fr_1fr_auto]" onSubmit={(e) => { e.preventDefault(); act.run(async () => { await send("POST", "/sources", n); setN({ ...n, name: "", url: "" }); await refresh(); }); }}>
          <TextField label={t("Name")} value={n.name} onChange={(v) => setN({ ...n, name: v })} required maxLength={120} /><TextField label={t("Feed address")} type="url" value={n.url} onChange={(v) => setN({ ...n, url: v })} required placeholder="https://" />
          <SelectField label={t("Type")} value={n.source_type} onChange={(v) => setN({ ...n, source_type: v })} options={Object.entries(TYPES).map(([k, l]) => [k, t(l)])} /><SelectField label={t("Category")} value={n.domain} onChange={(v) => setN({ ...n, domain: v })} options={Object.entries(domains ?? {})} /><Button type="submit" busy={act.busy}>{t("Test and add")}</Button>
        </form><ErrorNote text={act.error} />
      </Section>
    </div>
  );
}
