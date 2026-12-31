"use client";
import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { AiLine, ConceptPicker, Consent, type Named, TextArea } from "@/components/mind";
import { Button, Check, Confirm, Dialog, Empty, ErrorNote, Loading, PageHead, Section, SelectField, Tabs, Tag, TextField, useAction } from "@/components/ui";
import { download, send, useApi } from "@/lib/api";
import { day } from "@/lib/format";
import { useRefresh } from "@/lib/hooks";
import { useT } from "@/lib/i18n";
import { useQuery } from "@/lib/query";

type Tab = "talk" | "profile" | "memory";
type Turn = { role: "user"; text: string } | { role: "assistant"; text: string; kind: string; reading: string; assumptions: string[]; alternatives: string[]; ambiguity?: string; flags: { name: string; note: string }[]; tensions: { position_id: number; statement: string; date: string }[]; mode: string; note?: string };
type Dialogue = { id: number; question: { key: string; dimension: string; dimension_name: string; level: number; text: string }; turns: Turn[]; status: string; created_at: string };
type Overview = { current: Dialogue | null; past: Dialogue[]; dimensions: { key: string; name: string; done: number; of: number }[] };
export type Position = { id: number; dimension: string; dimension_name: string; topic: string; statement: string; status: string; confidence: string; supporting: string[]; counter: string[]; concepts: string[]; open_questions: string[]; knowledge_level: string; question_key: string; lens: string; reading: string; traditions: Named[]; created_at: string; updated_at: string; history: { at: string; before: Record<string, unknown>; reason: string }[] };
type Draft = Omit<Position, "id" | "dimension_name" | "traditions" | "created_at" | "updated_at" | "history"> & { id?: number };
const STATUSES: [string, string][] = [["confirmed", "Confirmed position"], ["tentative", "Tentative belief"], ["interest", "Intellectual interest"], ["hypothetical", "Hypothetical position"], ["unresolved", "Unresolved question"]];
const CONF: [string, string][] = [["unstated", "Not stated"], ["low", "Low"], ["medium", "Medium"], ["high", "High"]];
const KNOW: [string, string][] = [["exploring", "Just exploring"], ["familiar", "Familiar with it"], ["studied", "Have studied it"]];
const FIELDS: Record<string, string> = { statement: "Statement", status: "Kind", confidence: "Your confidence", topic: "Topic", supporting: "Arguments for", counter: "Arguments against", concepts: "Related traditions and ideas", open_questions: "Open questions", knowledge_level: "How well you know the subject", dimension: "Area" };

export default function Worldview() {
  const { t } = useT();
  const q = useQuery();
  const tab = (q.get("view") || "talk") as Tab;
  return (
    <>
      <PageHead title={t("Worldview")} intro={t("Work out what you think, one question at a time. No labels, and nothing is recorded as your position until you save it.")} />
      <Consent>
        <Tabs label={t("View")} value={tab} onChange={(v) => q.set({ view: v === "talk" ? null : v })} options={[["talk", t("Conversation")], ["profile", t("Your positions")], ["memory", t("What the app remembers")]]} />
        <div className="pt-7">{tab === "talk" && <Talk />}{tab === "profile" && <Profile />}{tab === "memory" && <Memory />}</div>
      </Consent>
    </>
  );
}

function Talk() {
  const { t, lang } = useT();
  const q = useQuery();
  const refresh = useRefresh();
  const act = useAction();
  const { data: d, error } = useApi<Overview>("/worldview");
  const [text, setText] = useState("");
  const [draft, setDraft] = useState<Draft | null>(null);
  const [drop, setDrop] = useState<Dialogue | null>(null);
  const [ended, setEnded] = useState(false);
  const wanted = q.get("question");
  const opened = useRef("");
  const next = (body: { dimension?: string; question?: string }) => act.run(async () => { const r = await send<{ dialogue: Dialogue | null }>("POST", "/worldview/next", body); setEnded(!r.dialogue); setText(""); await refresh(); });
  useEffect(() => {
    if (!d || !wanted || opened.current === wanted) return;
    opened.current = wanted;
    if (d.current?.question.key !== wanted) void next({ question: wanted });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [d, wanted]);
  if (!d) return <Loading error={error} />;
  const c = d.current;
  const last = c?.turns.at(-1);
  const lastA = last?.role === "assistant" ? last : null;
  return (
    <div className="grid gap-x-14 gap-y-10 xl:grid-cols-[minmax(0,1fr)_19rem]">
      <div className="min-w-0 max-w-[46rem]">
        <div className="mb-6"><AiLine /></div>
        {!c ? <Empty title={ended ? t("You have been through every question here") : t("Start with one question")} text={ended ? t("Open an earlier one again from the list, or work on an argument in Learning.") : t("Answer in your own words. There is no right answer and no score.")}>{!ended && <Button look="main" busy={act.busy} onClick={() => next({})}>{t("Ask me something")}</Button>}</Empty> : (
          <>
            <p className="text-sm text-muted">{c.question.dimension_name}</p>
            <p className="mt-1 font-serif text-[1.6rem] leading-[1.35] sm:text-[1.8rem]">{c.question.text}</p>
            <ol className="mt-7 space-y-6" aria-live="polite">{c.turns.map((x, i) => x.role === "user" ? <li key={i} className="ml-auto w-fit max-w-[88%] whitespace-pre-wrap rounded-xl bg-raised px-4 py-2.5">{x.text}</li> : <li key={i}><p className="font-serif text-[1.2rem] leading-snug">{x.text}</p>
              {x.tensions.length > 0 && x.kind === "tension" && <p className="mt-2 text-sm text-muted">{t("You saved on {d}", { d: day(x.tensions[0].date, lang) })}: {x.tensions[0].statement}</p>}
              <details className="mt-2 text-[0.93rem]"><summary className="w-fit text-sm text-muted hover:text-ink">{t("How your answer was read")}</summary><dl className="mt-2 space-y-1.5">
                <Row l={t("It seems to say")}>{x.reading || t("No clear lean was found.")}</Row>{x.assumptions.length > 0 && <Row l={t("It may assume")}>{x.assumptions.join(" ")}</Row>}{x.ambiguity && <Row l={t("Still unclear")}>{x.ambiguity}</Row>}{x.flags.length > 0 && <Row l={t("Worth checking")}>{x.flags.map((f) => <span key={f.name} className="block">{f.name}: {f.note}</span>)}</Row>}{x.alternatives.length > 0 && <Row l={t("Others hold")}>{x.alternatives.map((a) => <span key={a} className="block">{a}</span>)}</Row>}</dl><p className="mt-1.5 text-sm text-muted">{x.mode === "ai" ? t("Read by an AI model. It can be wrong.") : t("Read by matching words, so it can be wrong. Say so in your next answer.")}</p></details></li>)}</ol>
            <form className="mt-7" onSubmit={(e) => { e.preventDefault(); if (text.trim()) act.run(async () => { await send("POST", `/worldview/${c.id}/answer`, { text: text.trim() }); setText(""); await refresh(); }); }}>
              <TextArea label={t("Your answer")} value={text} onChange={setText} rows={4} required />
              <div className="mt-3 flex flex-wrap gap-2"><Button look={lastA?.kind === "close" ? "plain" : "main"} type="submit" busy={act.busy}>{t("Answer")}</Button>{c.turns.length > 0 && <Button look={lastA?.kind === "close" ? "main" : "plain"} busy={act.busy} onClick={() => act.run(async () => { setDraft(await send<Draft>("POST", `/worldview/${c.id}/close`)); await refresh(); })}>{t("Sum up my view")}</Button>}<Button look="quiet" busy={act.busy} onClick={() => next({})}>{c.turns.length ? t("Leave it open, next question") : t("Another question")}</Button></div><ErrorNote text={act.error} />
            </form>
          </>)}
      </div>
      <aside className="space-y-9 xl:border-l xl:border-line xl:pl-8">
        <section><h2>{t("Areas")}</h2><p className="text-sm text-muted">{t("Questions you have worked through. Choose an area to go there next.")}</p><ul className="mt-3 space-y-1.5">{d.dimensions.map((x) => <li key={x.key} className="flex justify-between gap-3"><button type="button" className="text-left hover:underline disabled:no-underline" disabled={act.busy} onClick={() => next({ dimension: x.key })}>{x.name}</button><span className="num text-muted">{t("{a} of {b}", { a: x.done, b: x.of })}</span></li>)}</ul></section>
        {d.past.some((x) => x.turns.length) && <section><h2>{t("Earlier conversations")}</h2><ul className="mt-2 divide-y divide-line">{d.past.filter((x) => x.turns.length).slice(0, 20).map((x) => <li key={x.id} className="py-2.5"><details><summary>{x.question.text}</summary><ol className="mt-2 space-y-1.5 text-sm">{x.turns.map((y, i) => <li key={i} className={y.role === "user" ? undefined : "text-muted"}>{y.text}</li>)}</ol></details><div className="-ml-2 mt-1"><Button look="quiet" onClick={() => next({ question: x.question.key })}>{t("Ask me again")}</Button><Button look="quiet" onClick={() => setDrop(x)}>{t("Delete")}</Button></div></li>)}</ul></section>}
      </aside>
      {draft && <Editor start={draft} onClose={() => setDraft(null)} intro={t("This draft uses your own words. Edit it until it says what you mean, or close it and nothing is saved.")} />}
      {drop && <Confirm title={t("Delete this conversation")} text={drop.question.text} action={t("Delete")} onClose={() => setDrop(null)} onConfirm={async () => { await send("DELETE", `/worldview/${drop.id}`); await refresh(); }} />}
    </div>
  );
}

function Row({ l, children }: { l: string; children: React.ReactNode }) {
  return <div className="grid gap-x-4 sm:grid-cols-[8.5rem_1fr]"><dt className="text-muted">{l}</dt><dd>{children}</dd></div>;
}

function Editor({ start, onClose, intro }: { start: Draft; onClose: () => void; intro?: string }) {
  const { t } = useT();
  const refresh = useRefresh();
  const act = useAction();
  const { data: lib } = useApi<{ concepts: Named[] }>("/library");
  const { data: o } = useApi<Overview>("/worldview");
  const [p, setP] = useState(start);
  const [reason, setReason] = useState("");
  const lines = (v: string) => v.split("\n").filter((x) => x.trim());
  const [txt, setTxt] = useState({ supporting: start.supporting.join("\n"), counter: start.counter.join("\n"), open_questions: start.open_questions.join("\n") });
  const save = () => act.run(async () => {
    const body = { ...p, supporting: lines(txt.supporting), counter: lines(txt.counter), open_questions: lines(txt.open_questions), reason };
    await send(p.id ? "PUT" : "POST", p.id ? `/positions/${p.id}` : "/positions", body);
    await refresh();
    onClose();
  });
  const opt = (l: [string, string][]) => l.map(([k, v]) => [k, t(v)] as [string, string]);
  return (
    <Dialog wide title={p.id ? t("Edit position") : t("Save as a position")} onClose={onClose}>
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save(); }}>
        {intro && <p className="text-muted">{intro}</p>}
        <TextField label={t("Topic")} value={p.topic} onChange={(v) => setP({ ...p, topic: v })} required maxLength={300} />
        <TextArea label={t("Your position, in your words")} value={p.statement} onChange={(v) => setP({ ...p, statement: v })} rows={3} required />
        {p.reading && !p.id && <p className="text-sm text-muted">{t("The app read this as")}{t(":")} {p.reading} <button type="button" className="link" onClick={() => setP({ ...p, reading: "", lens: "" })}>{t("That is wrong, drop it")}</button></p>}
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4"><SelectField label={t("Kind")} value={p.status} onChange={(v) => setP({ ...p, status: v })} options={opt(STATUSES)} /><SelectField label={t("Your confidence")} value={p.confidence} onChange={(v) => setP({ ...p, confidence: v })} options={opt(CONF)} /><SelectField label={t("How well you know the subject")} value={p.knowledge_level} onChange={(v) => setP({ ...p, knowledge_level: v })} options={opt(KNOW)} /><SelectField label={t("Area")} value={p.dimension} onChange={(v) => setP({ ...p, dimension: v })} options={(o?.dimensions ?? []).map((x) => [x.key, x.name])} /></div>
        <div className="grid gap-4 lg:grid-cols-2"><TextArea label={t("Arguments for")} hint={t("One per line")} value={txt.supporting} onChange={(v) => setTxt({ ...txt, supporting: v })} rows={3} /><TextArea label={t("Arguments against")} hint={t("One per line")} value={txt.counter} onChange={(v) => setTxt({ ...txt, counter: v })} rows={3} /></div>
        <TextArea label={t("Open questions")} hint={t("One per line")} value={txt.open_questions} onChange={(v) => setTxt({ ...txt, open_questions: v })} rows={2} />
        {lib && <ConceptPicker label={t("Related traditions and ideas")} value={p.concepts} onChange={(v) => setP({ ...p, concepts: v })} all={lib.concepts} />}
        {p.id && <TextField label={t("What changed your mind? (optional)")} value={reason} onChange={setReason} maxLength={500} />}
        <ErrorNote text={act.error} /><div className="flex justify-end gap-2"><Button onClick={onClose}>{t("Cancel")}</Button><Button look="main" type="submit" busy={act.busy}>{t("Save")}</Button></div>
      </form>
    </Dialog>
  );
}

const BLANK: Draft = { dimension: "ethics", topic: "", statement: "", status: "tentative", confidence: "unstated", supporting: [], counter: [], concepts: [], open_questions: [], knowledge_level: "exploring", question_key: "", lens: "", reading: "" };

function Profile() {
  const { t, lang } = useT();
  const refresh = useRefresh();
  const act = useAction();
  const { data: d, error } = useApi<Position[]>("/positions");
  const [edit, setEdit] = useState<Draft | null>(null);
  const [drop, setDrop] = useState<Position | null>(null);
  const [kind, setKind] = useState("");
  if (!d) return <Loading error={error} />;
  const list = d.filter((p) => !kind || p.status === kind);
  const show = (k: string, v: unknown) => k === "status" ? t(STATUSES.find(([x]) => x === v)?.[1] ?? String(v)) : k === "confidence" ? t(CONF.find(([x]) => x === v)?.[1] ?? String(v)) : k === "knowledge_level" ? t(KNOW.find(([x]) => x === v)?.[1] ?? String(v)) : Array.isArray(v) ? v.join("; ") || t("none") : String(v);
  return (
    <>
      <div className="mb-5 flex flex-wrap items-end justify-between gap-3"><p className="max-w-[68ch] text-muted">{t("Only what you saved. Studying an idea does not make it your position, and an old position may no longer be yours.")}</p><div className="flex flex-wrap items-end gap-2"><SelectField label={t("Kind")} value={kind} onChange={setKind} options={[["", t("All")], ...STATUSES.map(([k, l]) => [k, t(l)] as [string, string])]} /><Button onClick={() => setEdit(BLANK)}>{t("Write one")}</Button><Button busy={act.busy} onClick={() => act.run(() => download("/intellect/export", null, "intellectual-profile.zip"))}>{t("Export")}</Button></div></div><ErrorNote text={act.error} />
      {!list.length ? <Empty title={t("No position saved")} text={t("Work through a question in the conversation and sum up your view, or write one directly.")} /> : <ul className="divide-y divide-line border-y border-line">{list.map((p) => (
        <li key={p.id} className="py-6"><div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted"><Tag tone={p.status === "confirmed" ? "good" : p.status === "unresolved" ? "watch" : "note"}>{t(STATUSES.find(([k]) => k === p.status)![1])}</Tag><span>{p.dimension_name}</span><span>{t("Your confidence")}{t(":")} {show("confidence", p.confidence).toLowerCase()}</span><span>{show("knowledge_level", p.knowledge_level)}</span><span>{t("Written {d}", { d: day(p.created_at, lang) })}{p.history.length > 0 && `, ${t("last changed {d}", { d: day(p.updated_at, lang) })}`}</span></div>
          <p className="mt-2 max-w-[60ch] font-serif text-[1.3rem] leading-snug">{p.statement}</p><p className="mt-1 text-muted">{p.topic}</p>
          <div className="mt-3 grid max-w-[60rem] gap-x-10 gap-y-3 md:grid-cols-2">{([["Arguments for", p.supporting], ["Arguments against", p.counter], ["Open questions", p.open_questions]] as [string, string[]][]).filter(([, x]) => x.length).map(([l, x]) => <div key={l}><h3 className="text-muted">{t(l)}</h3><ul className="mt-0.5 space-y-1">{x.map((y) => <li key={y}>{y}</li>)}</ul></div>)}{p.traditions.length > 0 && <div><h3 className="text-muted">{t("Related traditions and ideas")}</h3><p className="mt-0.5">{p.traditions.map((x, i) => <span key={x.key}>{i > 0 && ", "}<Link className="link" href={`/knowledge?concept=${x.key}`}>{x.name}</Link></span>)}</p></div>}</div>
          {p.history.length > 0 && <details className="mt-3"><summary className="w-fit text-sm text-muted hover:text-ink">{t("How it changed")}</summary><ol className="mt-2 space-y-2 text-sm">{p.history.map((h, i) => <li key={i}><span className="text-muted">{day(h.at, lang)}</span> {Object.entries(h.before).map(([k, v]) => <span key={k} className="block">{t("{f} was", { f: t(FIELDS[k] ?? k) })}: {show(k, v)}</span>)}{h.reason && <span className="block text-muted">{t("Reason")}{t(":")} {h.reason}</span>}</li>)}</ol></details>}
          <div className="-ml-2 mt-2"><Button look="quiet" onClick={() => setEdit(p)}>{t("Edit")}</Button><Button look="quiet" onClick={() => setDrop(p)}>{t("Delete")}</Button></div></li>))}</ul>}
      {edit && <Editor start={edit} onClose={() => setEdit(null)} />}
      {drop && <Confirm title={t("Delete this position")} text={drop.statement} action={t("Delete")} onClose={() => setDrop(null)} onConfirm={async () => { await send("DELETE", `/positions/${drop.id}`); await refresh(); }} />}
    </>
  );
}

type Mem = { items: { id: number; category: string; basis: string; text: string; created_at: string }[]; interests: (Named & { reasons: string[] })[]; hidden: Named[]; switches: Record<string, boolean>; counts: Record<string, number> };
const CATS: Record<string, [string, string]> = {
  positions: ["Saved positions", "Used to notice a conflict with a new answer, and by the companion."], questions: ["Worldview conversations", "Used to choose what to suggest."], interests: ["Notes and ideas opened", "Used to work out interests."], reading: ["Your library", "Used to suggest what to read next."],
  formats: ["Preferred formats", "Used to rank suggestions."], ambitions: ["Ambitions", "Used for suggestions when they name an idea or thinker on the map."], learning: ["What you want to learn", "Used for suggestions when they name an idea or thinker on the map."], conversations: ["Companion conversations", "When off, exchanges are answered and not stored."],
};
const KINDS: [string, string][] = [["learning", "What you want to learn"], ["ambitions", "Ambitions"], ["formats", "Preferred formats"], ["interests", "Interests"], ["other", "Other"]];

function Memory() {
  const { t, lang } = useT();
  const refresh = useRefresh();
  const act = useAction();
  const { data: m, error } = useApi<Mem>("/memory");
  const [n, setN] = useState({ id: 0, category: "learning", text: "" });
  const [wipe, setWipe] = useState(false);
  const [word, setWord] = useState("");
  if (!m) return <Loading error={error} />;
  const go = (f: () => Promise<unknown>) => act.run(async () => { await f(); await refresh(); });
  return (
    <div className="max-w-4xl space-y-11"><ErrorNote text={act.error} />
      <Section title={t("What you told the app")} note={t("Stated by you. The app never adds to this list.")}>
        {m.items.length > 0 && <ul className="mb-4 divide-y divide-line border-y border-line">{m.items.map((i) => <li key={i.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5"><div><p>{i.text}</p><p className="text-sm text-muted">{t(KINDS.find(([k]) => k === i.category)?.[1] ?? "Other")}, {day(i.created_at, lang)}{i.basis === "corrected" && `, ${t("corrected by you")}`}</p></div><div><Button look="quiet" onClick={() => setN(i)}>{t("Edit")}</Button><Button look="quiet" onClick={() => go(() => send("DELETE", `/memory/${i.id}`))}>{t("Remove")}</Button></div></li>)}</ul>}
        <form className="flex flex-wrap items-end gap-3" onSubmit={(e) => { e.preventDefault(); go(async () => { await send(n.id ? "PUT" : "POST", n.id ? `/memory/${n.id}` : "/memory", { category: n.category, text: n.text }); setN({ id: 0, category: n.category, text: "" }); }); }}><SelectField label={t("About")} value={n.category} onChange={(v) => setN({ ...n, category: v })} options={KINDS.map(([k, l]) => [k, t(l)])} /><TextField className="min-w-56 flex-1" label={t("What should it know?")} value={n.text} onChange={(v) => setN({ ...n, text: v })} required maxLength={600} /><Button type="submit" busy={act.busy}>{n.id ? t("Save") : t("Add")}</Button></form>
      </Section>
      <Section title={t("What the app infers")} note={t("Interests worked out from your activity each time, never stored and never treated as beliefs.")}>
        {m.interests.length ? <ul className="divide-y divide-line border-y border-line">{m.interests.map((x) => <li key={x.key} className="flex items-center justify-between gap-4 py-2.5 max-sm:flex-col max-sm:items-start max-sm:gap-1"><div><Link className="link" href={`/knowledge?concept=${x.key}`}>{x.name}</Link><p className="text-sm text-muted">{t("Because")} {x.reasons.join("; ")}</p></div><Button look="quiet" className="shrink-0" onClick={() => go(() => send("PUT", "/memory-inferred", { concept: x.key, hidden: true }))}>{t("Not an interest of mine")}</Button></li>)}</ul> : <p className="text-muted">{t("Nothing yet.")}</p>}
        {m.hidden.length > 0 && <p className="mt-3 text-sm text-muted">{t("Removed by you")}{t(":")} {m.hidden.map((x) => <button key={x.key} type="button" className="link mr-3" onClick={() => go(() => send("PUT", "/memory-inferred", { concept: x.key, hidden: false }))}>{x.name} ({t("restore")})</button>)}</p>}
      </Section>
      <Section title={t("What may be used")} note={t("Turning a category off keeps your records but stops them from shaping suggestions and replies.")}><div className="grid gap-4 sm:grid-cols-2">{Object.entries(CATS).map(([k, [l, h]]) => <Check key={k} label={`${t(l)}${m.counts[k] !== undefined ? ` (${m.counts[k]})` : ""}`} hint={t(h)} checked={m.switches[k]} onChange={(v) => go(() => send("PUT", "/memory-switch", { category: k, on: v }))} />)}</div></Section>
      <Section title={t("Your intellectual history")} note={t("Positions, conversations, notes, library, exercises and memory. Your finances are not affected.")}><div className="flex flex-wrap gap-2"><Button onClick={() => go(() => download("/intellect/export", null, "intellectual-profile.zip"))}>{t("Export")}</Button><Button look="danger" onClick={() => setWipe(true)}>{t("Erase all of it")}</Button></div></Section>
      {wipe && <Dialog title={t("Erase all of it")} onClose={() => setWipe(false)}><p className="mb-4 text-muted">{t("This permanently deletes everything in this part of the app and withdraws your consent. Export first if you want a copy.")}</p><form className="space-y-4" onSubmit={(e) => { e.preventDefault(); go(() => send("POST", "/intellect/delete", { confirm: "DELETE" })); }}><TextField label={t("Type {w} to confirm", { w: t("ERASE") })} value={word} onChange={setWord} required /><div className="flex justify-end"><Button look="danger" type="submit" busy={act.busy} disabled={word.trim().toUpperCase() !== t("ERASE")}>{t("Erase")}</Button></div></form></Dialog>}
    </div>
  );
}
