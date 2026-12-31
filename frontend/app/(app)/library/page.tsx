"use client";
import { useState } from "react";
import { ConceptPicker, Concepts, Consent, type Named, type NoteItem, TextArea } from "@/components/mind";
import { Button, Check, Confirm, Dialog, Empty, ErrorNote, Loading, PageHead, Progress, Section, SelectField, Tabs, Tag, TextField, useAction } from "@/components/ui";
import { send, useApi } from "@/lib/api";
import { day } from "@/lib/format";
import { useRefresh } from "@/lib/hooks";
import { useT } from "@/lib/i18n";
import { useQuery } from "@/lib/query";

type Item = { id: number; kind: string; title: string; authors: string; year: number | null; url: string; identifier: string; verified_by: string; status: string; lists: string[]; page: number; pages: number | null; concepts: Named[]; author_argument: string; interpretation: string; context: string; reflection: string; added_at: string; finished_on: string | null; progress: number | null; notes: NoteItem[]; related: { key: string; title: string; authors: string; url: string }[] };
type Lib = { items: Item[]; notes: NoteItem[]; lists: string[]; concepts: Named[] };
type Found = { kind: string; title: string; authors: string; year: number | null; url: string; identifier: string; pages: number | null; verified_by: string };
const STATUS: [string, string][] = [["reading", "Reading now"], ["want", "Want to read"], ["done", "Finished"], ["abandoned", "Set aside"]];
const KINDS = ["book", "paper", "essay", "course", "podcast", "documentary", "lecture", "article", "report"];

export default function Library() {
  const { t } = useT();
  return <><PageHead title={t("Library")} intro={t("What you read, what the author argues, and what you make of it.")} /><Consent><Shelf /></Consent></>;
}

function Shelf() {
  const { t } = useT();
  const q = useQuery();
  const { data: d, error } = useApi<Lib>("/library");
  const [add, setAdd] = useState(false);
  const [list, setList] = useState("");
  const view = (q.get("view") || "works") as "works" | "notes";
  if (!d) return <Loading error={error} />;
  const item = d.items.find((i) => String(i.id) === q.get("item"));
  if (item) return <Work key={item.id} i={item} d={d} onBack={() => q.set({})} />;
  const shown = d.items.filter((i) => !list || i.lists.includes(list));
  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-3"><Tabs label={t("View")} value={view} onChange={(v) => q.set({ view: v === "works" ? null : v })} options={[["works", t("Works")], ["notes", t("Loose notes and questions")]]} /><Button look="main" onClick={() => setAdd(true)}>{t("Add a work")}</Button></div>
      {view === "notes" ? <div className="max-w-3xl pt-7"><Notes notes={d.notes} item={null} all={d.concepts} /></div> : !d.items.length ? <div className="pt-7"><Empty title={t("Your library is empty")} text={t("Search the open catalogues, or start from a suggestion in Learning.")}><Button onClick={() => setAdd(true)}>{t("Add a work")}</Button></Empty></div> : (
        <div className="space-y-10 pt-7">{d.lists.length > 0 && <SelectField className="max-w-56" label={t("Reading list")} value={list} onChange={setList} options={[["", t("All")], ...d.lists.map((x) => [x, x] as [string, string])]} />}
          {STATUS.map(([k, l]) => [l, shown.filter((i) => i.status === k)] as const).filter(([, x]) => x.length).map(([l, x]) => <Section key={l} title={t(l)}><ul className="divide-y divide-line border-y border-line">{x.map((i) => (
            <li key={i.id} className="grid items-center gap-x-6 gap-y-2 py-3 sm:grid-cols-[minmax(0,1fr)_11rem]"><div><button type="button" className="text-left font-serif text-[1.12rem] leading-snug hover:underline" onClick={() => q.set({ item: i.id })}>{i.title}</button><p className="text-sm text-muted">{i.authors}{i.year ? `, ${i.year}` : ""}. {t(`kind_${i.kind}`)}{i.notes.length > 0 && `. ${t("{n} notes", { n: i.notes.length })}`}</p></div>{i.progress !== null && i.status !== "done" && <div><Progress value={i.progress} label={t("Progress in {x}", { x: i.title })} /><p className="mt-1 text-sm text-muted">{t("Page {a} of {b}", { a: i.page, b: i.pages ?? 0 })}</p></div>}</li>))}</ul></Section>)}</div>)}
      {add && <Add onClose={() => setAdd(false)} onDone={(id) => { setAdd(false); q.set({ item: id }); }} />}
    </>
  );
}

function Add({ onClose, onDone }: { onClose: () => void; onDone: (id: number) => void }) {
  const { t } = useT();
  const refresh = useRefresh();
  const act = useAction();
  const [q, setQ] = useState("");
  const [r, setR] = useState<{ items: Found[]; failed: string[] } | null>(null);
  const [hand, setHand] = useState(false);
  const [m, setM] = useState({ kind: "book", title: "", authors: "", year: "", url: "" });
  const add = (body: unknown) => act.run(async () => { const i = await send<Item>("POST", "/library", body); await refresh(); onDone(i.id); });
  return (
    <Dialog wide title={t("Add a work")} onClose={onClose}>
      <form className="flex flex-wrap items-end gap-3" onSubmit={(e) => { e.preventDefault(); act.run(async () => setR(await send("GET", `/library/lookup?q=${encodeURIComponent(q)}`))); }}><TextField className="min-w-60 flex-1" label={t("Title, author or subject")} value={q} onChange={setQ} required minLength={3} hint={t("Your search words are sent to Open Library and Crossref, and nothing else.")} /><Button className="mb-6" look="main" type="submit" busy={act.busy}>{t("Search")}</Button></form>
      <ErrorNote text={act.error} />{r && r.failed.length > 0 && <p className="mt-2 text-sm text-amber">{t("{x} could not be reached. Results may be incomplete.", { x: r.failed.join(", ") })}</p>}
      {r && (r.items.length ? <ul className="mt-3 divide-y divide-line">{r.items.map((x) => <li key={x.verified_by + x.identifier} className="flex flex-wrap items-center justify-between gap-3 py-2.5"><div className="min-w-0 flex-1 basis-56"><a className="hover:underline" href={x.url} target="_blank" rel="noopener noreferrer">{x.title}</a><p className="text-sm text-muted">{x.authors}{x.year ? `, ${x.year}` : ""}. {x.verified_by}</p></div><Button busy={act.busy} onClick={() => add(x)}>{t("Add")}</Button></li>)}</ul> : <p className="mt-3 text-muted">{t("Nothing found.")}</p>)}
      {!hand ? <Button look="quiet" className="-ml-2 mt-3" onClick={() => setHand(true)}>{t("Enter it by hand")}</Button> : <form className="mt-5 grid gap-3 border-t border-line pt-4 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); add({ ...m, year: m.year ? Number(m.year) : null }); }}><TextField label={t("Title")} value={m.title} onChange={(v) => setM({ ...m, title: v })} required maxLength={400} /><TextField label={t("Author")} value={m.authors} onChange={(v) => setM({ ...m, authors: v })} maxLength={300} /><SelectField label={t("Type")} value={m.kind} onChange={(v) => setM({ ...m, kind: v })} options={KINDS.map((k) => [k, t(`kind_${k}`)])} /><TextField label={t("Year")} type="number" value={m.year} onChange={(v) => setM({ ...m, year: v })} /><TextField className="sm:col-span-2" label={t("Link")} type="url" value={m.url} onChange={(v) => setM({ ...m, url: v })} placeholder="https://" /><div><Button type="submit" busy={act.busy}>{t("Add")}</Button></div></form>}
    </Dialog>
  );
}

function Work({ i, d, onBack }: { i: Item; d: Lib; onBack: () => void }) {
  const { t, lang } = useT();
  const refresh = useRefresh();
  const act = useAction();
  const [f, setF] = useState({ ...i, concepts: i.concepts.map((c) => c.key), page: String(i.page), pages: String(i.pages ?? ""), lists: i.lists.join(", ") });
  const [saved, setSaved] = useState(false);
  const [drop, setDrop] = useState(false);
  const set = (v: Partial<typeof f>) => { setF({ ...f, ...v }); setSaved(false); };
  const save = (v: Partial<typeof f> = {}) => act.run(async () => { const x = { ...f, ...v }; await send("PUT", `/library/${i.id}`, { ...x, page: Number(x.page) || 0, pages: Number(x.pages) || null, lists: x.lists.split(",").map((s) => s.trim()).filter(Boolean) }); setSaved(true); await refresh(); });
  return (
    <>
      <Button look="quiet" className="-ml-2 mb-3" onClick={onBack}>{t("Back to the library")}</Button>
      <h2 className="font-serif !text-[1.9rem] !font-medium leading-tight">{i.title}</h2>
      <p className="mt-1 text-muted">{i.authors}{i.year ? `, ${i.year}` : ""}. {t(`kind_${i.kind}`)}. {i.url && <a className="link" href={i.url} target="_blank" rel="noopener noreferrer">{t("Open the reference")}</a>}</p>
      <p className="mt-1 text-sm text-muted">{i.verified_by ? t("Found in {x}.", { x: i.verified_by === "Catalogue" ? t("the app's checked catalogue") : i.verified_by }) : t("Entered by hand, not checked against a catalogue.")}{i.finished_on && ` ${t("Finished {d}.", { d: day(i.finished_on, lang) })}`}</p>
      <div className="mt-8 grid gap-x-14 gap-y-12 xl:grid-cols-2">
        <form className="space-y-5" onSubmit={(e) => { e.preventDefault(); save(); }}>
          <div className="grid gap-3 sm:grid-cols-[1fr_6rem_6rem]"><SelectField label={t("Status")} value={f.status} onChange={(v) => { set({ status: v }); save({ status: v }); }} options={STATUS.map(([k, l]) => [k, t(l)])} /><TextField label={t("At page")} type="number" min="0" value={f.page} onChange={(v) => set({ page: v })} /><TextField label={t("Of")} type="number" min="1" value={f.pages} onChange={(v) => set({ pages: v })} /></div>
          <TextField label={t("Reading lists")} hint={t("Separate with commas")} value={f.lists} onChange={(v) => set({ lists: v })} />
          <ConceptPicker label={t("Key ideas and people")} value={f.concepts} onChange={(v) => set({ concepts: v })} all={d.concepts} />
          <TextArea label={t("What the author argues")} hint={t("The author's own case, as fairly as you can put it.")} rows={5} value={f.author_argument} onChange={(v) => set({ author_argument: v })} />
          <TextArea label={t("Interpretation")} hint={t("Your reading of it, or a commentator's. Kept apart from the author's argument.")} rows={4} value={f.interpretation} onChange={(v) => set({ interpretation: v })} />
          <TextArea label={t("Historical context")} rows={3} value={f.context} onChange={(v) => set({ context: v })} />
          <TextArea label={t("Your reflections")} rows={4} value={f.reflection} onChange={(v) => set({ reflection: v })} />
          <div className="flex items-center gap-3"><Button look="main" type="submit" busy={act.busy}>{t("Save")}</Button>{saved && <span role="status" className="text-sm text-green-ink">{t("Saved")}</span>}<Button look="quiet" className="ml-auto" onClick={() => setDrop(true)}>{t("Remove from library")}</Button></div><ErrorNote text={act.error} />
        </form>
        <div className="space-y-10"><Notes notes={i.notes} item={i.id} all={d.concepts} />
          {i.concepts.length > 0 && <Section title={t("Authors and ideas on the map")}><p><Concepts list={i.concepts} /></p></Section>}
          {i.related.length > 0 && <Section title={t("Related works")}><ul className="space-y-1.5">{i.related.map((r) => <li key={r.key}><a className="link" href={r.url} target="_blank" rel="noopener noreferrer">{r.title}</a> <span className="text-muted">{r.authors}</span></li>)}</ul></Section>}</div>
      </div>
      {drop && <Confirm title={t("Remove from library")} text={t("The work and its {n} notes are deleted.", { n: i.notes.length })} action={t("Remove")} onClose={() => setDrop(false)} onConfirm={async () => { await send("DELETE", `/library/${i.id}`); onBack(); await refresh(); }} />}
    </>
  );
}

const NK: [string, string][] = [["note", "Note"], ["quote", "Quotation"], ["question", "Question"], ["reflection", "Reflection"]];
type NoteForm = { id: number; kind: string; text: string; chapter: string; page: string; concepts: string[]; resolved: boolean };

function Notes({ notes, item, all }: { notes: NoteItem[]; item: number | null; all: Named[] }) {
  const { t, lang } = useT();
  const refresh = useRefresh();
  const act = useAction();
  const blank: NoteForm = { id: 0, kind: "note", text: "", chapter: "", page: "", concepts: [], resolved: false };
  const [n, setN] = useState(blank);
  const go = (f: () => Promise<unknown>) => act.run(async () => { await f(); await refresh(); });
  const body = (x: NoteItem, v: Partial<NoteForm>) => ({ ...x, concepts: x.concepts.map((c) => c.key), ...v });
  return (
    <Section title={item ? t("Notes and quotations") : t("Notes without a work")}>
      <form className="space-y-3 rounded-xl bg-panel p-4" onSubmit={(e) => { e.preventDefault(); go(async () => { await send(n.id ? "PUT" : "POST", n.id ? `/notes/${n.id}` : "/notes", { ...n, item_id: item }); setN({ ...blank, kind: n.kind, chapter: n.chapter }); }); }}>
        <div className={item ? "grid gap-3 sm:grid-cols-3" : "max-w-48"}><SelectField label={t("Kind")} value={n.kind} onChange={(v) => setN({ ...n, kind: v })} options={NK.filter(([k]) => item || k !== "quote").map(([k, l]) => [k, t(l)])} />{item && <><TextField label={t("Chapter")} value={n.chapter} onChange={(v) => setN({ ...n, chapter: v })} maxLength={200} /><TextField label={t("Page")} value={n.page} onChange={(v) => setN({ ...n, page: v })} required={n.kind === "quote"} maxLength={30} /></>}</div>
        <TextArea label={n.kind === "quote" ? t("Exact words from the text") : t("Text")} value={n.text} onChange={(v) => setN({ ...n, text: v })} rows={3} required />
        <ConceptPicker label={t("Link to ideas")} value={n.concepts} onChange={(v) => setN({ ...n, concepts: v })} all={all} />
        <div className="flex gap-2"><Button type="submit" busy={act.busy}>{n.id ? t("Save") : t("Add note")}</Button>{n.id > 0 && <Button look="quiet" onClick={() => setN(blank)}>{t("Cancel")}</Button>}</div><ErrorNote text={act.error} />
      </form>
      <ul className="mt-3 divide-y divide-line">{notes.map((x) => <li key={x.id} className="py-3.5"><p className="text-sm text-muted"><Tag tone={x.kind === "question" && !x.resolved ? "watch" : "note"}>{t(NK.find(([k]) => k === x.kind)?.[1] ?? "Note")}</Tag> {[x.chapter, x.page && t("page {p}", { p: x.page }), day(x.created_at, lang)].filter(Boolean).join(", ")}</p>
        {x.kind === "quote" ? <blockquote className="mt-1.5 border-l-2 border-line-strong pl-3 font-serif text-[1.08rem]">{x.text}</blockquote> : <p className="mt-1.5 whitespace-pre-wrap">{x.text}</p>}{x.concepts.length > 0 && <p className="mt-1 text-sm"><Concepts list={x.concepts} /></p>}
        {x.kind === "question" && <div className="mt-1.5"><Check label={t("I have an answer now")} checked={x.resolved} onChange={(v) => go(() => send("PUT", `/notes/${x.id}`, body(x, { resolved: v })))} /></div>}
        <div className="-ml-2 mt-1"><Button look="quiet" onClick={() => setN({ ...x, concepts: x.concepts.map((c) => c.key) })}>{t("Edit")}</Button><Button look="quiet" onClick={() => go(() => send("DELETE", `/notes/${x.id}`))}>{t("Delete")}</Button></div></li>)}</ul>
      {!notes.length && <p className="mt-3 text-muted">{t("No note yet.")}</p>}
    </Section>
  );
}
