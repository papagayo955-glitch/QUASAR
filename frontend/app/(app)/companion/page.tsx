"use client";
import { useEffect, useRef, useState } from "react";
import { AiLine, Concepts, Consent, type Named } from "@/components/mind";
import { Rich } from "@/components/rich";
import { Button, Confirm, ErrorNote, Loading, PageHead, Segmented, useAction } from "@/components/ui";
import { send, useApi } from "@/lib/api";
import { useT } from "@/lib/i18n";
import { useQuery } from "@/lib/query";

type Mode = "explore" | "challenge";
type Msg = { id: number; role: "user" | "assistant"; mode: Mode; text: string; meta: { mode?: string; note?: string; sources?: { title: string; url: string }[]; concepts?: Named[] } };
type Data = { messages: Msg[]; mode: "ai" | "local"; configured: boolean; remembers: boolean };
const ASK: Record<Mode, string[]> = {
  explore: ["Compare Kant and Hume", "Is free will an illusion?", "What is happening in science this week?", "What did Ibn Khaldun argue?"],
  challenge: ["Morality is only what a society agrees on, because every culture has its own rules.", "Technology always makes life better, since we live longer than before.", "The state should do as little as possible, because freedom comes first."],
};

export default function Companion() {
  const { t } = useT();
  return <div className="mx-auto max-w-3xl"><PageHead title={t("AI companion")} intro={t("A partner for exploring ideas, or an opponent who tests them.")} /><Consent><Talk /></Consent></div>;
}

function Talk() {
  const { t } = useT();
  const q = useQuery();
  const { data: d, error, mutate } = useApi<Data>("/companion");
  const [mode, setMode] = useState<Mode>("explore");
  const [text, setText] = useState(q.get("ask"));
  const [asking, setAsking] = useState("");
  const [clear, setClear] = useState(false);
  const act = useAction();
  const end = useRef<HTMLDivElement>(null);
  const count = d?.messages.length ?? 0;
  useEffect(() => { if (count) end.current?.scrollIntoView({ block: "end" }); }, [count, asking]);
  if (!d) return <Loading error={error} />;
  const ask = (x: string) => act.run(async () => {
    setAsking(x);
    setText("");
    try {
      const r = await send<{ messages: Msg[] }>("POST", "/companion", { text: x, mode });
      await mutate({ ...d, messages: [...d.messages, ...r.messages] }, { revalidate: false });
    } catch (e) { setText(x); throw e; } finally { setAsking(""); }
  });
  return (
    <>
      <div className="mb-6 space-y-2"><AiLine />{!d.remembers && <p className="text-sm text-muted">{t("Conversation memory is off. This exchange disappears when you leave the page.")}</p>}</div>
      <ol className="space-y-7" aria-live="polite">
        {d.messages.map((m, i) => m.role === "user" ? <li key={`${m.id}-${i}`} className="ml-auto w-fit max-w-[85%] whitespace-pre-wrap rounded-xl bg-raised px-4 py-2.5">{m.text}</li> : (
          <li key={`${m.id}-${i}`} className="max-w-[70ch]">{m.mode === "challenge" && <p className="mb-1 text-sm text-amber">{t("Critical challenge")}</p>}<Rich text={m.text} />
            {m.meta.note && <p className="mt-2 text-sm text-amber">{t("The AI model was unavailable, so this comes from the built-in map.")} {m.meta.note}</p>}
            {((m.meta.sources?.length ?? 0) > 0 || (m.meta.concepts?.length ?? 0) > 0) && <details className="mt-2 text-sm text-muted"><summary className="w-fit hover:text-ink">{t("Sources and related ideas")}</summary><ul className="mt-1 space-y-0.5">{m.meta.sources?.map((s) => <li key={s.url}><a className="link" href={s.url} target="_blank" rel="noopener noreferrer">{s.title}</a></li>)}</ul>{(m.meta.concepts?.length ?? 0) > 0 && <p className="mt-1">{t("On your map")}{t(":")} <Concepts list={m.meta.concepts!} /></p>}</details>}</li>))}
        {asking && <><li className="ml-auto w-fit max-w-[85%] rounded-xl bg-raised px-4 py-2.5">{asking}</li><li className="text-muted">{t("Thinking")}</li></>}
      </ol>
      <div ref={end} />
      {!count && !asking && <div className="mb-6"><p className="text-muted">{mode === "explore" ? t("Ask about a thinker, an idea or the news.") : t("Write a claim with your reasons. You will get the strongest objection to it.")}</p><ul className="mt-3 space-y-2">{ASK[mode].map((x) => <li key={x}><button type="button" className="link text-left" onClick={() => ask(t(x))}>{t(x)}</button></li>)}</ul></div>}
      <form className="sticky bottom-0 mt-8 space-y-3 bg-page pb-4 pt-3" onSubmit={(e) => { e.preventDefault(); if (text.trim()) ask(text.trim()); }}>
        <Segmented label={t("Mode")} value={mode} onChange={setMode} options={[["explore", t("Exploration")], ["challenge", t("Critical challenge")]]} />
        <div className="flex items-end gap-2"><textarea aria-label={t("Your message")} className="input" rows={3} value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); if (text.trim() && !act.busy) ask(text.trim()); } }} /><Button look="main" type="submit" busy={act.busy}>{t("Send")}</Button></div><ErrorNote text={act.error} />
        {count > 0 && <Button look="quiet" className="-ml-2" onClick={() => setClear(true)}>{t("Erase this conversation")}</Button>}
      </form>
      {clear && <Confirm title={t("Erase this conversation")} text={t("Every message here is deleted for good. Your notes and saved positions stay.")} action={t("Erase")} onClose={() => setClear(false)} onConfirm={async () => { await send("DELETE", "/companion"); await mutate(); }} />}
    </>
  );
}
