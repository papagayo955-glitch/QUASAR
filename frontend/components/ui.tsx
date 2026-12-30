"use client";
import { type ButtonHTMLAttributes, type ReactNode, useEffect, useId, useRef, useState } from "react";
import { money, num, parseNumber, percent, day } from "@/lib/format";
import { useT } from "@/lib/i18n";
import type { Fig } from "@/lib/types";

export function cx(...c: (string | false | null | undefined)[]) {
  return c.filter(Boolean).join(" ");
}

type BtnProps = ButtonHTMLAttributes<HTMLButtonElement> & { look?: "main" | "plain" | "quiet" | "danger"; busy?: boolean };
export function Button({ look = "plain", busy, className, children, ...p }: BtnProps) {
  return (
    <button type="button" {...p} disabled={p.disabled || busy} aria-busy={busy || undefined}
      className={cx("inline-flex min-h-9 items-center justify-center gap-2 rounded-md px-3.5 text-[0.93rem] font-medium transition-colors",
        look === "main" && "bg-green text-[#04130c] hover:bg-[#3bb67e]",
        look === "plain" && "border border-line-strong hover:bg-raised",
        look === "quiet" && "px-2 text-muted hover:bg-raised hover:text-ink",
        look === "danger" && "border border-[#6b3630] text-red hover:bg-[#2a1614]", className)}>
      {children}
    </button>
  );
}

export function Field({ label, hint, error, children, className }: { label: string; hint?: ReactNode; error?: string; children: (id: string, describedBy?: string) => ReactNode; className?: string }) {
  const id = useId();
  const note = hint || error ? `${id}-n` : undefined;
  return (
    <div className={cx("min-w-0", className)}>
      <label htmlFor={id} className="mb-1 block text-sm text-muted">{label}</label>
      {children(id, note)}
      {note && <p id={note} className={cx("mt-1 text-sm", error ? "text-red" : "text-muted")}>{error || hint}</p>}
    </div>
  );
}

export function TextField({ label, value, onChange, hint, error, type = "text", className, ...p }: { label: string; value: string; onChange: (v: string) => void; hint?: ReactNode; error?: string; type?: string; className?: string; required?: boolean; placeholder?: string; autoComplete?: string; maxLength?: number; minLength?: number; max?: string; min?: string; list?: string }) {
  return (
    <Field label={label} hint={hint} error={error} className={className}>
      {(id, d) => <input id={id} aria-describedby={d} aria-invalid={!!error || undefined} className="input" type={type} value={value} onChange={(e) => onChange(e.target.value)} {...p} />}
    </Field>
  );
}

/** Keeps the text as typed ("1 234,5") and reports the number only when it parses. */
export function NumberField({ label, value, onChange, hint, suffix = "€", className, allowEmpty }: { label: string; value: number | null; onChange: (v: number | null) => void; hint?: ReactNode; suffix?: string; className?: string; allowEmpty?: boolean }) {
  const show = (v: number | null) => (v === null ? "" : String(Math.round(v * 10000) / 10000).replace(".", ","));
  const [text, setText] = useState(show(value));
  const { t } = useT();
  const parsed = parseNumber(text);
  useEffect(() => {
    if (parseNumber(text) !== value) setText(show(value));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value]);
  const bad = text.trim() !== "" && parsed === null;
  return (
    <Field label={label} hint={hint} error={bad ? t("Enter a number, for example 1 234,50") : undefined} className={className}>
      {(id, d) => (
        <div className="relative">
          <input id={id} aria-describedby={d} aria-invalid={bad || undefined} inputMode="decimal" className="input num pr-14 text-right" value={text}
            onChange={(e) => {
              setText(e.target.value);
              const v = parseNumber(e.target.value);
              if (v !== null) onChange(v);
              else if (e.target.value.trim() === "") onChange(allowEmpty ? null : 0);
            }} />
          <span className="pointer-events-none absolute inset-y-0 right-3 flex items-center text-sm text-muted">{suffix}</span>
        </div>
      )}
    </Field>
  );
}

/** Edits a fraction (0.05) as a percentage (5). */
export function PercentField({ value, onChange, ...p }: { label: string; value: number | null; onChange: (v: number | null) => void; hint?: ReactNode; allowEmpty?: boolean; className?: string }) {
  return <NumberField {...p} suffix="%" value={value === null ? null : Math.round(value * 1e6) / 1e4} onChange={(v) => onChange(v === null ? null : v / 100)} />;
}

export function SelectField({ label, value, onChange, options, hint, className, hideLabel }: { label: string; value: string; onChange: (v: string) => void; options: [string, string][]; hint?: ReactNode; className?: string; hideLabel?: boolean }) {
  if (hideLabel) return <select aria-label={label} className={cx("input", className)} value={value} onChange={(e) => onChange(e.target.value)}>{options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>;
  return (
    <Field label={label} hint={hint} className={className}>
      {(id, d) => <select id={id} aria-describedby={d} className="input" value={value} onChange={(e) => onChange(e.target.value)}>{options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>}
    </Field>
  );
}

export function Check({ label, checked, onChange, hint, disabled }: { label: string; checked: boolean; onChange: (v: boolean) => void; hint?: string; disabled?: boolean }) {
  const id = useId();
  return (
    <div className="flex gap-2.5">
      <input id={id} type="checkbox" className="mt-1 shrink-0" checked={checked} disabled={disabled} aria-describedby={hint ? `${id}-h` : undefined} onChange={(e) => onChange(e.target.checked)} />
      <div><label htmlFor={id}>{label}</label>{hint && <p id={`${id}-h`} className="text-sm text-muted">{hint}</p>}</div>
    </div>
  );
}

export function Slider({ label, value, onChange, min, max, step = 1, format }: { label: string; value: number; onChange: (v: number) => void; min: number; max: number; step?: number; format: (v: number) => string }) {
  const id = useId();
  const top = Math.max(max, value);
  return (
    <div>
      <div className="flex items-baseline justify-between gap-3"><label htmlFor={id} className="text-sm text-muted">{label}</label><output htmlFor={id} className="num font-semibold">{format(value)}</output></div>
      <input id={id} type="range" min={min} max={top} step={step} value={value} aria-valuetext={format(value)} onChange={(e) => onChange(Number(e.target.value))}
        style={{ "--fill": `${((value - min) / (top - min || 1)) * 100}%` } as React.CSSProperties} />
    </div>
  );
}

export function Segmented<V extends string>({ label, value, onChange, options }: { label: string; value: V; onChange: (v: V) => void; options: [V, string][] }) {
  return (
    <div role="group" aria-label={label} className="flex w-fit max-w-full flex-wrap gap-0.5 rounded-lg bg-panel p-0.5">
      {options.map(([v, l]) => (
        <button key={v} type="button" aria-pressed={v === value} onClick={() => onChange(v)}
          className={cx("min-h-8 rounded-md px-3 text-sm transition-colors", v === value ? "bg-[#33393a] font-medium text-ink" : "text-muted hover:text-ink")}>{l}</button>
      ))}
    </div>
  );
}

export function Tabs<V extends string>({ label, value, onChange, options }: { label: string; value: V; onChange: (v: V) => void; options: [V, string][] }) {
  return (
    <div role="group" aria-label={label} className="flex flex-wrap gap-x-6 border-b border-line">
      {options.map(([v, l]) => (
        <button key={v} type="button" data-tab={v} aria-pressed={v === value} onClick={() => onChange(v)}
          className={cx("-mb-px min-h-10 border-b-2", v === value ? "border-green font-medium" : "border-transparent text-muted hover:text-ink")}>{l}</button>
      ))}
    </div>
  );
}

export function Dialog({ title, onClose, children, wide }: { title: string; onClose: () => void; children: ReactNode; wide?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null);
  const id = useId();
  const { t } = useT();
  useEffect(() => {
    const d = ref.current;
    if (d && !d.open) d.showModal();
  }, []);
  return (
    <dialog ref={ref} aria-labelledby={id} onClose={onClose} onCancel={onClose}
      className={cx("max-h-[92dvh] w-[calc(100vw-1.5rem)] rounded-xl border border-line-strong bg-panel p-0", wide ? "max-w-5xl" : "max-w-lg")}>
      <div className="flex items-center justify-between gap-4 px-5 pt-4"><h2 id={id}>{title}</h2><Button look="quiet" onClick={onClose}>{t("Close")}</Button></div>
      <div className="px-5 pb-5 pt-3">{children}</div>
    </dialog>
  );
}

export function Confirm({ title, text, action, onConfirm, onClose }: { title: string; text: string; action: string; onConfirm: () => Promise<unknown>; onClose: () => void }) {
  const { t } = useT();
  const { busy, error, run } = useAction();
  return (
    <Dialog title={title} onClose={onClose}>
      <p className="text-muted">{text}</p>
      <ErrorNote text={error} />
      <div className="mt-5 flex justify-end gap-2"><Button onClick={onClose}>{t("Cancel")}</Button><Button look="danger" busy={busy} onClick={() => run(async () => { await onConfirm(); onClose(); })}>{action}</Button></div>
    </Dialog>
  );
}

export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function run<R>(fn: () => Promise<R>): Promise<R | undefined> {
    setBusy(true);
    setError("");
    try {
      return await fn();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }
  return { busy, error, run };
}

export function ErrorNote({ text }: { text?: string }) {
  const { note } = useT();
  return text ? <p role="alert" className="mt-3 rounded-md bg-[#2a1614] px-3 py-2 text-red">{note(text)}</p> : null;
}

export function Section({ title, aside, children, className, note }: { title: string; aside?: ReactNode; note?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={cx("min-w-0", className)}>
      <div className="mb-3 flex flex-wrap items-end justify-between gap-x-4 gap-y-2">
        <div><h2>{title}</h2>{note && <p className="max-w-[70ch] text-sm text-muted">{note}</p>}</div>{aside}
      </div>
      {children}
    </section>
  );
}

export function PageHead({ title, intro, children }: { title: string; intro?: string; children?: ReactNode }) {
  return (
    <header className="mb-7 flex flex-wrap items-end justify-between gap-4">
      <div><h1>{title}</h1>{intro && <p className="mt-1.5 max-w-[68ch] text-muted">{intro}</p>}</div>{children}
    </header>
  );
}

export function Empty({ title, text, children }: { title: string; text: string; children?: ReactNode }) {
  return <div className="rounded-lg border border-dashed border-line-strong px-5 py-6"><p className="font-medium">{title}</p><p className="mt-1 max-w-[62ch] text-muted">{text}</p>{children && <div className="mt-4 flex flex-wrap gap-2">{children}</div>}</div>;
}

export function Loading({ error }: { error?: { message: string } }) {
  const { t } = useT();
  if (error) return <ErrorNote text={error.message} />;
  return <div role="status" className="space-y-3 py-4"><span className="sr-only">{t("Loading")}</span>{[80, 60, 70].map((w) => <div key={w} className="h-4 animate-pulse rounded bg-panel" style={{ width: `${w}%` }} />)}</div>;
}

const KINDS = { recorded: "Recorded", estimate: "Estimate", assumption: "Assumption", projection: "Projection" } as const;
const KIND_TEXT = {
  recorded: "Added up from your transactions or taken from an official source.",
  estimate: "Calculated from recorded data and stated assumptions.",
  assumption: "Entered or chosen by you, or a default you can change.",
  projection: "About the future. Not guaranteed.",
} as const;

export function figText(f: Fig<number | string>, lang: "en" | "fr", t: (s: string) => string, o: { cents?: boolean; sign?: boolean; currency?: string } = {}): string {
  if (f.value === null) return "–";
  if (typeof f.value === "string") return day(f.value, lang, "month");
  if (f.unit === "pct") return percent(f.value, Math.abs(f.value) < 0.1 ? 1 : 0, o.sign);
  if (f.unit === "months") return `${num(f.value, 1)} ${t("months")}`;
  return money(f.value, o);
}

/** A number that carries its provenance. Click it to see how it was obtained. */
export function Figure({ f, className, ...o }: { f: Fig<number | string>; className?: string; cents?: boolean; sign?: boolean; currency?: string }) {
  const { t, lang, note } = useT();
  const [at, setAt] = useState<{ x: number; y: number; up: boolean } | null>(null);
  const btn = useRef<HTMLButtonElement>(null);
  const id = useId();
  useEffect(() => {
    if (!at) return;
    const close = (e: Event) => { if (!(e instanceof KeyboardEvent) || e.key === "Escape") setAt(null); };
    const outside = (e: MouseEvent) => { if (!btn.current?.contains(e.target as Node)) setAt(null); };
    addEventListener("scroll", close, true);
    addEventListener("keydown", close);
    addEventListener("mousedown", outside);
    return () => { removeEventListener("scroll", close, true); removeEventListener("keydown", close); removeEventListener("mousedown", outside); };
  }, [at]);
  const text = figText(f, lang, t, o);
  if (f.value === null) return <span className={cx("text-muted", className)} title={t("Not enough data")}>–</span>;
  return (
    <>
      <button ref={btn} type="button" aria-expanded={!!at} aria-describedby={at ? id : undefined} title={t(KINDS[f.kind])}
        className={cx("fig", `fig-${f.kind}`, className)}
        onClick={() => { const r = btn.current!.getBoundingClientRect(); const up = r.bottom > innerHeight - 170; setAt(at ? null : { x: Math.min(Math.max(r.left, 12), innerWidth - 312), y: up ? innerHeight - r.top + 8 : r.bottom + 8, up }); }}>
        {text}
      </button>
      {at && (
        <span id={id} role="note" className="fixed z-50 block w-[300px] whitespace-normal rounded-lg border border-line-strong bg-raised p-3 text-left font-sans text-sm font-normal leading-snug tracking-normal text-ink shadow-xl"
          style={{ left: at.x, [at.up ? "bottom" : "top"]: at.y }}>
          <span className="font-semibold">{t(KINDS[f.kind])}</span><span className="mt-0.5 block text-muted">{t(KIND_TEXT[f.kind])}</span>
          {f.how && <span className="mt-2 block border-t border-line pt-2">{note(f.how)}</span>}
        </span>
      )}
    </>
  );
}

export function ProvenanceKey() {
  const { t } = useT();
  return (
    <p className="flex flex-wrap gap-x-5 gap-y-1 text-sm text-muted">
      {(Object.keys(KINDS) as (keyof typeof KINDS)[]).map((k) => <span key={k} className={cx("fig", `fig-${k}`)} title={t(KIND_TEXT[k])}>{t(KINDS[k])}</span>)}
      <span>{t("Select any underlined number to see where it comes from.")}</span>
    </p>
  );
}

export function Progress({ value, label }: { value: number; label: string }) {
  return <div role="progressbar" aria-label={label} aria-valuenow={Math.round(value * 100)} aria-valuemin={0} aria-valuemax={100} className="h-1.5 overflow-hidden rounded-full bg-line"><div className="h-full rounded-full bg-green" style={{ width: `${Math.min(value, 1) * 100}%` }} /></div>;
}

const TONES = { good: "bg-green-wash text-green-ink", watch: "bg-[#2b2210] text-amber", risk: "bg-[#2a1614] text-red", note: "bg-raised text-muted" } as const;
export function Tag({ tone = "note", children }: { tone?: keyof typeof TONES; children: ReactNode }) {
  return <span className={cx("inline-block whitespace-nowrap rounded px-1.5 py-0.5 text-[0.8rem] font-medium", TONES[tone])}>{children}</span>;
}

export function Source({ name, url, date }: { name: string; url?: string; date?: string }) {
  const { lang, t } = useT();
  return <span className="text-sm text-muted">{t("Source")}{t(":")} {url ? <a className="link" href={url} target="_blank" rel="noopener noreferrer">{name}</a> : name}{date && `, ${/^\d{4}-\d\d/.test(date) ? day(date.slice(0, 10), lang) : date}`}</span>;
}
