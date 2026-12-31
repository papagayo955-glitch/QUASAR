"use client";
import Link from "next/link";
import { useState } from "react";
import { FreshnessLine, type Freshness } from "@/components/events";
import { ConsentCard, EventRow, type MyEvent, type Named, type ResourceItem, ResourceRow } from "@/components/mind";
import { Empty, Loading, PageHead, Section, Tabs } from "@/components/ui";
import { useApi } from "@/lib/api";
import { day } from "@/lib/format";
import { useT } from "@/lib/i18n";
import { BriefingBody, type BriefingItem } from "@/components/briefing";

type View = "world" | "global" | "philosophy" | "science" | "economics" | "geopolitics" | "technology" | "society" | "history";
type Home = { consent: boolean; briefing: BriefingItem | null; developing: MyEvent[]; science: MyEvent[]; latest: MyEvent[]; recommendations: ResourceItem[]; interests: (Named & { reasons: string[] })[]; unresolved: { text: string; href: string; from: string }[];
  graph: { notes: { ref: string; title: string; at: string; concepts: string[] }[]; gaps: { key: string; name: string; why: string }[] }; recent: Named[]; challenge: { key: string; title: string; question: { key: string; text: string } };
  ideas: { key: string; name: string; summary: string }[]; followed_changes: { event_id: number; title: string; at: string; change: Record<string, unknown> }[]; freshness: Freshness };
const VIEWS: [View, string][] = [["world", "My world"], ["global", "Global intelligence"], ["philosophy", "Philosophy"], ["science", "Science"], ["economics", "Economics"], ["geopolitics", "Geopolitics"], ["technology", "Technology"], ["society", "Society and culture"], ["history", "History"]];

export default function Intelligence() {
  const { t, lang } = useT();
  const [v, setV] = useState<View>("world");
  const { data: d, error } = useApi<Home>(`/intelligence?view_=${v}`);
  const mine = v === "world";
  return (
    <>
      <PageHead title={t("Intelligence")} intro={t("What is happening in the world, and what you are thinking through.")} />
      <Tabs label={t("View")} value={v} onChange={setV} options={VIEWS.map(([k, l]) => [k, t(l)])} />
      {!d ? <div className="pt-7"><Loading error={error} /></div> : (
        <div className="grid gap-x-14 gap-y-12 pt-7 xl:grid-cols-[minmax(0,1fr)_21rem]">
          <div className="min-w-0 space-y-12">
            {d.briefing && (mine || v === "global") && <Section title={t("Today's briefing")} aside={<Link className="link text-sm" href="/observatory?view=briefing">{t("Full briefing and settings")}</Link>}><BriefingBody b={d.briefing} short /></Section>}
            {!d.freshness.articles && <Empty title={t("No news has been fetched yet")} text={t("Fetch the configured public feeds. Nothing about you is sent to them.")}><Link className="link" href="/observatory">{t("Open the observatory")}</Link></Empty>}
            {d.developing.length > 0 && <Section title={t("Important developing events")} note={t("Ranked by number of independent sources, their reliability and the stakes in the headline. Popularity is not used.")}><ul className="divide-y divide-line border-y border-line">{d.developing.map((e, i) => <EventRow key={e.id} e={e} big={i === 0} />)}</ul></Section>}
            {d.science.length > 0 && (mine || v === "science" || v === "global") && <Section title={t("New in science")}><ul className="divide-y divide-line border-y border-line">{d.science.map((e) => <EventRow key={e.id} e={e} />)}</ul></Section>}
            {!mine && v !== "global" && v !== "science" && <Section title={t("Latest in this field")}>{d.latest.length ? <ul className="divide-y divide-line border-y border-line">{d.latest.map((e) => <EventRow key={e.id} e={e} />)}</ul> : <p className="text-muted">{t("No event in the last seven days.")}</p>}</Section>}
            {d.consent ? d.recommendations.length > 0 && <Section title={t("Suggested reading")} aside={<Link className="link text-sm" href="/learn">{t("All suggestions")}</Link>}><ul className="divide-y divide-line border-y border-line">{d.recommendations.map((r) => <ResourceRow key={r.key} r={r} />)}</ul></Section> : mine && <ConsentCard />}
          </div>
          <aside className="space-y-9 xl:border-l xl:border-line xl:pl-8">
            <section><h2>{t("Today's challenge")}</h2><p className="mt-2 font-serif text-[1.2rem] leading-snug">{d.challenge.question.text}</p><p className="mt-2 space-x-4 text-sm"><Link className="link" href={`/worldview?question=${d.challenge.question.key}`}>{t("Think it through")}</Link><Link className="link" href={`/learn?exercise=${d.challenge.key}`}>{t("Or take apart an argument")}</Link></p></section>
            {d.unresolved.length > 0 && <section><h2>{t("Questions you left open")}</h2><ul className="mt-2 space-y-2.5">{d.unresolved.map((q, i) => <li key={i}><Link className="hover:underline" href={q.href}>{q.text}</Link><span className="block text-sm text-muted">{t("From")} {q.from}</span></li>)}</ul></section>}
            {d.interests.length > 0 && <section><h2>{t("What you are exploring")}</h2><p className="text-sm text-muted">{t("Worked out from what you opened, read and wrote. It is a guess, not a statement about you.")}</p><ul className="mt-2 space-y-1.5">{d.interests.slice(0, 5).map((x) => <li key={x.key}><Link className="link" href={`/knowledge?concept=${x.key}`}>{x.name}</Link><span className="text-sm text-muted"> {x.reasons[0]}</span></li>)}</ul><Link className="mt-2 inline-block text-sm text-muted hover:text-ink" href="/worldview?view=memory">{t("Correct or remove")}</Link></section>}
            {d.followed_changes.length > 0 && <section><h2>{t("Changes in events you follow")}</h2><ul className="mt-2 space-y-2">{d.followed_changes.map((x, i) => <li key={i}><Link className="hover:underline" href={`/observatory?event=${x.event_id}`}>{x.title}</Link><span className="block text-sm text-muted">{day(x.at, lang)}</span></li>)}</ul></section>}
            {(d.graph.notes.length > 0 || d.graph.gaps.length > 0) && <section><h2>{t("On your knowledge map")}</h2><ul className="mt-2 space-y-2">{d.graph.notes.slice(0, 3).map((n) => <li key={n.ref}><span className="line-clamp-2">{n.title}</span><span className="text-sm text-muted">{n.concepts.length ? t("linked to {x}", { x: n.concepts.join(", ") }) : t("not linked to an idea yet")}</span></li>)}{d.graph.gaps.map((g) => <li key={g.key}><Link className="link" href={`/knowledge?concept=${g.key}`}>{g.name}</Link><span className="block text-sm text-muted">{g.why}</span></li>)}</ul></section>}
            {d.recent.length > 0 && <section><h2>{t("Recently explored")}</h2><p className="mt-2">{d.recent.map((c, i) => <span key={c.key}>{i > 0 && ", "}<Link className="link" href={`/knowledge?concept=${c.key}`}>{c.name}</Link></span>)}</p></section>}
            {d.ideas.length > 0 && <section><h2>{t("Ideas in this field")}</h2><ul className="mt-2 space-y-2.5">{d.ideas.map((x) => <li key={x.key}><Link className="link" href={`/knowledge?concept=${x.key}`}>{x.name}</Link><span className="block text-sm text-muted">{x.summary}</span></li>)}</ul></section>}
            <FreshnessLine f={d.freshness} />
          </aside>
        </div>)}
    </>
  );
}
