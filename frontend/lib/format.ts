/** European number formatting everywhere, whatever the interface language. */
const NUM = "fr-FR";
const cache = new Map<string, Intl.NumberFormat>();

function nf(key: string, opts: Intl.NumberFormatOptions) {
  let f = cache.get(key);
  if (!f) cache.set(key, (f = new Intl.NumberFormat(NUM, opts)));
  return f;
}

const clean = (s: string) => s.replace("-", "\u2212");

export function money(v: number | null | undefined, o: { cents?: boolean; sign?: boolean; currency?: string } = {}): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "–";
  const d = o.cents ? 2 : 0;
  const zero = Math.abs(v) < 0.5 / 10 ** d;
  const cur = o.currency ?? "EUR";
  return clean(nf(`m${d}${cur}${o.sign}`, { style: "currency", currency: cur, minimumFractionDigits: d, maximumFractionDigits: d, signDisplay: o.sign ? "exceptZero" : "auto" }).format(zero ? 0 : v));
}

export function percent(v: number | null | undefined, digits = 0, sign = false): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "–";
  return clean(nf(`p${digits}${sign}`, { style: "percent", minimumFractionDigits: digits, maximumFractionDigits: digits, signDisplay: sign ? "exceptZero" : "auto" }).format(v));
}

export function num(v: number | null | undefined, digits = 0): string {
  return v === null || v === undefined || Number.isNaN(v) ? "–" : clean(nf(`n${digits}`, { maximumFractionDigits: digits }).format(v));
}

export type Lang = "en" | "fr";
const LOCALE = { en: "en-GB", fr: "fr-FR" };

/** Accepts 2026-12-30, 2026-12 or an ISO timestamp. Plain dates are read as calendar dates, never shifted by time zone. */
export function day(iso: string | null | undefined, lang: Lang, style: "short" | "long" | "month" = "short"): string {
  if (!iso) return "–";
  const plain = iso.length <= 10;
  const d = plain ? new Date(`${iso.length === 7 ? `${iso}-01` : iso}T12:00:00`) : new Date(iso);
  const o: Intl.DateTimeFormatOptions = style === "month" || iso.length === 7 ? { month: "short", year: "numeric" } : style === "long" ? { day: "numeric", month: "long", year: "numeric" } : { day: "numeric", month: "short", year: "numeric" };
  return d.toLocaleDateString(LOCALE[lang], o);
}

export function moment(iso: string | null | undefined, lang: Lang): string {
  return iso ? new Date(iso).toLocaleString(LOCALE[lang], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "–";
}

/** Reads what a European types: "1 234,56", "1.234,56" or "1234.56". Returns null when it is not a number. */
export function parseNumber(s: string): number | null {
  let t = s.replace(/[\s\u00a0\u202f€%]/g, "").replace("\u2212", "-");
  if (!t) return null;
  if (t.includes(",") && t.includes(".")) t = t.lastIndexOf(",") > t.lastIndexOf(".") ? t.replaceAll(".", "").replace(",", ".") : t.replaceAll(",", "");
  else t = t.replace(",", ".");
  return /^[+-]?\d*\.?\d+$|^[+-]?\d+\.$/.test(t) ? Number(t) : null;
}

export const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
export const today = () => iso(new Date());
