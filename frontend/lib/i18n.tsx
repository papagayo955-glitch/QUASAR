"use client";
import { createContext, useContext, useMemo } from "react";
import { fr } from "./fr";
import { labels } from "./labels";
import type { Lang } from "./format";

export type T = (en: string, vars?: Record<string, string | number>) => string;

/** "1 month", not "1 months". */
const ONE: Record<Lang, [RegExp, string]> = { en: [/(\{n\} (?:full )?(?:month|year|payment|transaction|article|source|row|event|note))s/, "$1"], fr: [/(\{n\} (?:an|opération|article|source|ligne|paiement|événement|note))s/, "$1"] };

export function translate(lang: Lang, en: string, vars?: Record<string, string | number>): string {
  const l = labels[en];
  if (lang === "fr" && !l && fr[en] === undefined && process.env.NODE_ENV === "development" && en) console.warn("missing-fr", en);
  let s = l ? l[lang === "fr" ? 1 : 0] : lang === "fr" ? (fr[en] ?? en) : en;
  if (vars && vars.n === 1) s = s.replace(ONE[lang][0], ONE[lang][1]);
  if (vars) for (const [k, v] of Object.entries(vars)) s = s.replaceAll(`{${k}}`, String(v));
  return s;
}

/** Calculation notes come from the server in English with numbers inside; the dictionary stores them with # in place of numbers. */
export function translateNote(lang: Lang, en: string): string {
  if (lang === "en" || !en) return en;
  if (fr[en]) return fr[en];
  const nums = en.match(/\d+(?:\.\d+)?%?/g) ?? [];
  let i = 0;
  const hit = fr[en.replace(/\d+(?:\.\d+)?%?/g, "#")];
  if (!hit && process.env.NODE_ENV === "development") console.warn("missing-fr", en);
  return hit ? hit.replace(/#/g, () => nums[i++] ?? "") : en;
}

const Ctx = createContext<Lang>("en");
export const LangProvider = Ctx.Provider;

export function useT() {
  const lang = useContext(Ctx);
  return useMemo(() => ({ lang, t: ((en, v) => translate(lang, en, v)) as T, note: (s: string) => translateNote(lang, s) }), [lang]);
}
