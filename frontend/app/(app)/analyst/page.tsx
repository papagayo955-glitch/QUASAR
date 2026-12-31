"use client";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Rich } from "@/components/rich";
import { Button, ErrorNote, Loading, PageHead, Source, useAction } from "@/components/ui";
import { send, useApi } from "@/lib/api";
import { useRefresh } from "@/lib/hooks";
import { useT } from "@/lib/i18n";

type Msg = { id: number; role: "user" | "assistant"; text: string; meta: { mode?: string; tools?: { tool: string; input: Record<string, unknown>; ok: boolean }[]; sources?: { name: string; url: string; date: string }[]; note?: string } };
type Pending = { id: number; action: string; summary: string; payload: Record<string, unknown> };
type Data = { messages: Msg[]; pending: Pending[]; mode: "ai" | "local"; configured: boolean };
const ASK = ["Can I afford to move to a €1,000 apartment?", "How much should I earn to save €10,000 in one year?", "Am I financially better off than three months ago?", "Which expenses should I review?", "How would a 10% rent increase affect my financial situation?", "Explain the economic news that matters most to my finances.", "How much money can I safely allocate to travel?"];

export default function Analyst() {
  const { t } = useT();
  const { data: d, error, mutate } = useApi<Data>("/analyst");
  const refresh = useRefresh();
  const [text, setText] = useState("");
  const [asking, setAsking] = useState("");
  const act = useAction();
  const end = useRef<HTMLDivElement>(null);
  const count = d?.messages.length ?? 0;
  useEffect(() => { if (count) end.current?.scrollIntoView({ block: "end" }); }, [count, asking]);
  if (!d) return <Loading error={error} />;
  const ask = (q: string) => act.run(async () => {
    setAsking(q);
    setText("");
    try {
      const r = await send<{ messages: Msg[]; pending: Pending[] }>("POST", "/analyst", { text: q });
      await mutate({ ...d, messages: [...d.messages, ...r.messages], pending: r.pending }, { revalidate: false });
    } catch (e) { setText(q); throw e; } finally { setAsking(""); }
  });
  const decide = (p: Pending, k: "confirm" | "reject") => act.run(async () => { await send("POST", `/analyst/actions/${p.id}/${k}`); await refresh(); });
  return (
    <div className="mx-auto max-w-3xl">
      <PageHead title={t("AI financial analyst")} intro={d.mode === "ai" ? t("Answers with your recorded figures and the app's own calculations. It supports decisions; it is not a certified adviser.") : undefined}>{count > 0 && <Button look="quiet" onClick={() => act.run(async () => { await send("DELETE", "/analyst"); await mutate(); })}>{t("Clear conversation")}</Button>}</PageHead>
      {d.mode === "local" && <p className="mb-6 rounded-lg bg-panel px-4 py-3 text-muted">{t("Answers currently come from built-in calculations, without an AI model, so it recognises a fixed set of questions.")} {d.configured ? <>{t("You can turn on the AI model in")} <Link className="link" href="/settings">{t("Settings")}</Link>.</> : t("To use an AI model, add an API key to the server configuration, then turn it on in Settings.")}</p>}
      {!count && !asking && <div className="mb-8"><h2 className="mb-2">{t("Try asking")}</h2><ul className="divide-y divide-line border-y border-line">{ASK.map((q) => <li key={q}><button type="button" className="w-full py-2.5 text-left hover:text-green-ink" onClick={() => ask(t(q))}>{t(q)}</button></li>)}</ul></div>}
      <ol className="space-y-7" aria-live="polite">{d.messages.map((m) => <li key={m.id}>{m.role === "user" ? <p className="ml-auto w-fit max-w-[85%] rounded-lg bg-raised px-4 py-2.5">{m.text}</p> : (
        <div><Rich text={m.text} />
          <div className="mt-3 space-y-1 text-sm text-muted">{m.meta.note && <p className="text-amber">{m.meta.note}</p>}
            <details><summary className="w-fit hover:text-ink">{m.meta.mode === "ai" ? t("Written by an AI model from these calculations") : t("Calculated without AI")}</summary><ul className="mt-1 space-y-1">{m.meta.tools?.map((x, i) => <li key={i} className="break-words">{t(`tool_${x.tool}`)} <span className="num whitespace-normal">{Object.keys(x.input ?? {}).length > 0 && JSON.stringify(x.input).slice(0, 260)}</span></li>)}</ul></details>
            {!!m.meta.sources?.length && <ul>{m.meta.sources.map((s, i) => <li key={i}><Source name={s.name} url={s.url} date={s.date} /></li>)}</ul>}</div></div>)}</li>)}
        {asking && <li><p className="ml-auto w-fit max-w-[85%] rounded-lg bg-raised px-4 py-2.5">{asking}</p><p role="status" className="mt-6 text-muted">{t("Calculating")}</p></li>}</ol>
      {d.pending.map((p) => <div key={p.id} className="mt-6 rounded-lg border border-[#5b4a1f] bg-[#1c180e] p-4"><p className="font-medium">{t("Suggested change, not applied")}</p><p className="mt-1">{p.summary}</p><dl className="mt-2 text-sm text-muted">{Object.entries(p.payload).filter(([, v]) => v).map(([k, v]) => <div key={k}>{t(`field_${k}`)}: {String(v)}</div>)}</dl><div className="mt-3 flex gap-2"><Button look="main" onClick={() => decide(p, "confirm")}>{t("Apply it")}</Button><Button onClick={() => decide(p, "reject")}>{t("Reject")}</Button></div></div>)}
      <ErrorNote text={act.error} />
      <form className="sticky bottom-0 mt-8 flex items-end gap-2 border-t border-line bg-page py-4" onSubmit={(e) => { e.preventDefault(); if (text.trim()) ask(text.trim()); }}>
        <textarea aria-label={t("Your question")} className="input max-h-40 flex-1" rows={1} maxLength={2000} placeholder={t("Ask about your money")} value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); e.currentTarget.form?.requestSubmit(); } }} /><Button look="main" type="submit" busy={act.busy} disabled={!text.trim()}>{t("Ask")}</Button>
      </form><div ref={end} />
    </div>
  );
}
