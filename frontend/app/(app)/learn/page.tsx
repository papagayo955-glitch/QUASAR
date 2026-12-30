"use client";
import Link from "next/link";
import { useState } from "react";
import { Concepts, Consent, type Named, type ResourceItem, ResourceRow, TextArea } from "@/components/mind";
import { Button, cx, ErrorNote, Loading, PageHead, Section, SelectField, Tabs, Tag, useAction } from "@/components/ui";
import { send, useApi } from "@/lib/api";
import { day } from "@/lib/format";
import { useRefresh } from "@/lib/hooks";
import { useT } from "@/lib/i18n";
import { useQuery } from "@/lib/query";

type Tab = "read" | "reason" | "path" | "progress";
type Prog = { areas: { key: string; name: string; concepts: number; of: number; questions: number; questions_of: number }[]; weeks: { start: string; days: number }[]; books_done: { id: number; title: string; finished_on: string | null }[]; understood: Named[]; explored: number; questions_done: number; exercises: number; exercises_of: number; fallacies: { tried: number; right: number }; gaps: { key: string; name: string; why: string }[] };
type Learning = { recommendations: ResourceItem[]; progress: Prog; interests: Named[] };

export default function Learn() {
  const { t } = useT();
  const q = useQuery();
  const tab = (q.get("exercise") ? "reason" : q.get("path") ? "path" : q.get("view") || "read") as Tab;
  return (
    <>
      <PageHead title={t("Learning")} intro={t("What to read next, how to reason about it, and where the gaps are.")} />
      <Consent>
        <Tabs label={t("View")} value={tab} onChange={(v) => q.set({ view: v === "read" ? null : v })} options={[["read", t("Suggested reading")], ["reason", t("Reasoning practice")], ["path", t("Pathways")], ["progress", t("What you have covered")]]} />
        <div className="pt-7">{tab === "read" && <Read />}{tab === "reason" && <Reason first={q.get("exercise")} />}{tab === "path" && <Path start={q.get("path")} />}{tab === "progress" && <Progress />}</div>
      </Consent>
    </>
  );
}

function Read() {
  const { t } = useT();
  const [kind, setKind] = useState("");
  const { data: d, error } = useApi<Learning>(`/learning?kind=${kind}`);
  if (!d) return <Loading error={error} />;
  return (
    <div className="max-w-4xl"><div className="mb-4 flex flex-wrap items-end justify-between gap-4"><p className="max-w-[62ch] text-muted">{t("Every work was found in a library catalogue or on its publisher's site before it was listed. A rival view is always included, because agreeing with you is not the aim.")}</p><SelectField label={t("Type")} value={kind} onChange={setKind} options={[["", t("All")], ...["book", "paper", "essay", "article", "course", "lecture"].map((k) => [k, t(`kind_${k}`)] as [string, string])]} /></div>
      {d.recommendations.length ? <ul className="divide-y divide-line border-y border-line">{d.recommendations.map((r) => <ResourceRow key={r.key} r={r} />)}</ul> : <p className="text-muted">{t("No more works of this type in the catalogue.")}</p>}</div>
  );
}

type Ex = { fallacies: { key: string; text: string; tried: boolean; understood: string }[]; options: Record<string, string>; arguments: { key: string; title: string; passage: string; hints: number; tried: boolean; understood: string }[] };

function Reason({ first }: { first: string }) {
  const { t } = useT();
  const q = useQuery();
  const { data: d, error } = useApi<Ex>("/exercises");
  if (!d) return <Loading error={error} />;
  const a = d.arguments.find((x) => x.key === first);
  if (a) return <><Button look="quiet" className="-ml-2 mb-3" onClick={() => q.set({ view: "reason" })}>{t("All exercises")}</Button><Argument key={a.key} a={a} /></>;
  return (
    <div className="grid gap-x-14 gap-y-12 xl:grid-cols-2">
      <Section title={t("Take an argument apart")} note={t("Write the premises and conclusion yourself first. The analysis appears after your attempt.")}><ul className="divide-y divide-line border-y border-line">{d.arguments.map((x) => <li key={x.key} className="flex items-center justify-between gap-3 py-3"><button type="button" className="text-left font-serif text-[1.12rem] hover:underline" onClick={() => q.set({ exercise: x.key })}>{x.title}</button>{x.tried && <Tag tone={x.understood === "yes" ? "good" : "note"}>{t("Tried")}</Tag>}</li>)}</ul></Section>
      <Section title={t("Spot what goes wrong")} note={t("One of these arguments has no fallacy.")}><ul className="divide-y divide-line border-y border-line">{d.fallacies.map((x) => <Fallacy key={x.key} x={x} options={d.options} />)}</ul></Section>
    </div>
  );
}

function Fallacy({ x, options }: { x: Ex["fallacies"][number]; options: Record<string, string> }) {
  const { t } = useT();
  const act = useAction();
  const [v, setV] = useState("");
  const [r, setR] = useState<{ right: boolean; answer: string; why: string } | null>(null);
  return (
    <li className="py-4"><p className="max-w-[62ch] font-serif text-[1.08rem]">{x.text}</p>
      <form className="mt-2 flex flex-wrap items-center gap-2" onSubmit={(e) => { e.preventDefault(); act.run(async () => setR(await send("POST", `/exercises/${x.key}`, { answer: v }))); }}><SelectField hideLabel className="!w-auto max-w-full" label={t("What is wrong?")} value={v} onChange={(k) => { setV(k); setR(null); }} options={[["", t("What is wrong?")], ...Object.entries(options)]} /><Button type="submit" disabled={!v} busy={act.busy}>{t("Check")}</Button>{x.tried && !r && <span className="text-sm text-muted">{t("Tried before")}</span>}</form>
      {r && <p role="status" className="mt-2 max-w-[62ch]"><strong className={r.right ? "text-green-ink" : "text-amber"}>{r.right ? t("Right.") : t("Not quite. It is: {x}.", { x: r.answer })}</strong> {r.why}</p>}<ErrorNote text={act.error} /></li>
  );
}

function Argument({ a }: { a: Ex["arguments"][number] }) {
  const { t } = useT();
  const refresh = useRefresh();
  const act = useAction();
  const [prem, setPrem] = useState("");
  const [conc, setConc] = useState("");
  const [weak, setWeak] = useState("");
  const [hints, setHints] = useState<string[]>([]);
  const [r, setR] = useState<{ premises: string[]; conclusion: string; weak: string; concepts: Named[]; found: number; expected: number; attempt_id: number } | null>(null);
  const [self, setSelf] = useState("");
  return (
    <div className="grid gap-x-14 gap-y-8 xl:grid-cols-2">
      <div><h2 className="font-serif !text-[1.6rem] !font-medium">{a.title}</h2><p className="mt-3 max-w-[62ch] font-serif text-[1.18rem] leading-relaxed">{a.passage}</p>
        {hints.length > 0 && <ul className="mt-5 space-y-2 border-l-2 border-line-strong pl-4 text-muted">{hints.map((h) => <li key={h}>{h}</li>)}</ul>}
        {!r && hints.length < a.hints && <Button className="mt-4" busy={act.busy} onClick={() => act.run(async () => { const h = await send<{ hint: string }>("GET", `/exercises/${a.key}/hint/${hints.length}`); setHints([...hints, h.hint]); })}>{hints.length ? t("Another hint") : t("Give me a hint")}</Button>}</div>
      <div className="space-y-4">
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); act.run(async () => { setR(await send("POST", `/exercises/${a.key}`, { premises: prem.split("\n").filter((x) => x.trim()).slice(0, 8), conclusion: conc, weak })); await refresh(); }); }}>
          <TextArea label={t("The premises")} hint={t("One per line")} rows={4} value={prem} onChange={setPrem} required /><TextArea label={t("The conclusion")} rows={2} value={conc} onChange={setConc} required /><TextArea label={t("Where would you attack it?")} rows={3} value={weak} onChange={setWeak} />
          {!r && <Button look="main" type="submit" busy={act.busy}>{t("Compare with the analysis")}</Button>}<ErrorNote text={act.error} />
        </form>
        {r && <section role="status" className="space-y-3 border-t border-line-strong pt-5"><h2>{t("One reconstruction")}</h2><p className="text-sm text-muted">{t("You found {a} premises, this version has {b}. Other fair versions exist.", { a: r.found, b: r.expected })}</p><ol className="list-decimal space-y-1 pl-5 marker:text-muted">{r.premises.map((p) => <li key={p}>{p}</li>)}</ol><p><span className="text-muted">{t("Therefore")}{t(":")}</span> {r.conclusion}</p><p><span className="text-muted">{t("Its weak point")}{t(":")}</span> {r.weak}</p><p className="text-muted">{t("Related ideas")}{t(":")} <Concepts list={r.concepts} /></p>
          <div className="flex flex-wrap items-center gap-2"><span className="text-sm text-muted">{t("Did you get it?")}</span>{([["yes", "Yes"], ["partly", "Partly"], ["no", "No"]] as const).map(([k, l]) => <Button key={k} className={cx(self === k && "!border-green")} aria-pressed={self === k} onClick={() => act.run(async () => { await send("PUT", `/attempts/${r.attempt_id}`, { understood: k }); setSelf(k); })}>{t(l)}</Button>)}</div></section>}
      </div>
    </div>
  );
}

type Step = { type: "article"; title: string; url: string; text: string } | ({ type: "resource" } & ResourceItem) | { type: "exercise" | "question"; key: string; title: string };

function Path({ start }: { start: string }) {
  const { t } = useT();
  const q = useQuery();
  const { data: lib } = useApi<{ concepts: Named[] }>("/library");
  const { data: l } = useApi<Learning>("/learning?kind=");
  const pick = start || l?.interests[0]?.key || l?.progress.gaps[0]?.key || (l ? "epistemology_field" : "");
  const all = lib?.concepts ?? [];
  const key = all.some((c) => c.key === pick) ? pick : all[0]?.key ?? "";
  const { data: d, error } = useApi<{ concept: { name: string; summary: string }; steps: Step[] }>(key ? `/learning/pathway/${key}` : null);
  if (!d) return <Loading error={error} />;
  return (
    <div className="max-w-4xl"><SelectField className="max-w-sm" label={t("Idea or thinker")} value={key} onChange={(v) => q.set({ path: v })} options={all.map((c) => [c.key, c.name])} />
      <p className="mt-6 max-w-[60ch] font-serif text-[1.3rem] leading-snug">{d.concept.summary}</p>
      <ol className="mt-6 space-y-1">{d.steps.map((s, i) => (
        <li key={i} className="grid grid-cols-[2rem_minmax(0,1fr)] gap-x-3 border-t border-line"><span className="num pt-4 text-muted">{i + 1}</span>
          {s.type === "resource" ? <ul><ResourceRow r={s} /></ul> : s.type === "article" ? <div className="py-4"><a className="font-serif text-[1.12rem] hover:underline" href={s.url} target="_blank" rel="noopener noreferrer">{t("Reference article: {x}", { x: s.title })}</a><p className="text-sm text-muted">{t("Start here to get the terms straight.")}</p></div>
            : s.type === "exercise" ? <div className="py-4"><Link className="font-serif text-[1.12rem] hover:underline" href={`/learn?exercise=${s.key}`}>{s.title}</Link><p className="text-sm text-muted">{t("Take this argument apart.")}</p></div> : <div className="py-4"><Link className="font-serif text-[1.12rem] hover:underline" href={`/worldview?question=${s.key}`}>{s.title}</Link><p className="text-sm text-muted">{t("Then say what you think.")}</p></div>}</li>))}</ol></div>
  );
}

function Progress() {
  const { t, lang } = useT();
  const { data: d, error } = useApi<Learning>("/learning?kind=");
  if (!d) return <Loading error={error} />;
  const p = d.progress;
  return (
    <div className="space-y-11">
      <p className="max-w-[70ch] text-muted">{t("These are counts of what you did here. They do not measure how well you understand something, and there is no overall score.")}</p>
      <Section title={t("Areas")}><div className="overflow-x-auto"><table className="data w-full max-w-3xl"><thead><tr><th scope="col">{t("Area")}</th><th scope="col" className="r">{t("Ideas explored")}</th><th scope="col" className="r">{t("Questions worked through")}</th></tr></thead><tbody>{p.areas.map((a) => <tr key={a.key}><td>{a.name}</td><td className="r">{t("{a} of {b}", { a: a.concepts, b: a.of })}</td><td className="r">{t("{a} of {b}", { a: a.questions, b: a.questions_of })}</td></tr>)}</tbody></table></div></Section>
      <Section title={t("Days with activity, last eight weeks")}><ul className="flex max-w-xl items-end gap-3">{p.weeks.map((w) => <li key={w.start} className="flex-1 text-center" title={t("Week of {d}: {n} active days", { d: day(w.start, lang), n: w.days })}><span className="num block text-sm">{w.days}</span><span className="block rounded-t bg-green" style={{ height: `${4 + w.days * 11}px`, opacity: w.days ? 1 : 0.25 }} /><span className="mt-1 block text-xs text-muted">{day(w.start, lang).replace(/ \d{4}$/, "")}</span></li>)}</ul></Section>
      <div className="grid gap-x-14 gap-y-10 md:grid-cols-2">
        <Section title={t("Gaps worth filling")}>{p.gaps.length ? <ul className="space-y-3">{p.gaps.map((g) => <li key={g.key + g.name}><Link className="link" href={`/learn?path=${g.key}`}>{g.name}</Link><span className="block text-muted">{g.why}</span></li>)}</ul> : <p className="text-muted">{t("Explore a few ideas first. Gaps are the ideas that connect them.")}</p>}</Section>
        <Section title={t("Works finished")}>{p.books_done.length ? <ul className="space-y-1.5">{p.books_done.map((b) => <li key={b.id}><Link className="link" href={`/library?item=${b.id}`}>{b.title}</Link>{b.finished_on && <span className="text-muted"> {day(b.finished_on, lang)}</span>}</li>)}</ul> : <p className="text-muted">{t("None yet.")}</p>}</Section>
        <Section title={t("Ideas you marked as understood")}>{p.understood.length ? <p><Concepts list={p.understood} /></p> : <p className="text-muted">{t("None yet. You can mark one on the knowledge map.")}</p>}</Section>
        <Section title={t("Practice")}><p>{t("{a} of {b} exercises tried.", { a: p.exercises, b: p.exercises_of })} {p.fallacies.tried > 0 && t("{a} right out of {b} answers on fallacies.", { a: p.fallacies.right, b: p.fallacies.tried })}</p></Section>
      </div>
    </div>
  );
}
