"use client";
import { createContext, useContext, useMemo } from "react";
import { fr } from "./fr";
import type { Lang } from "./format";

export type T = (en: string, vars?: Record<string, string | number>) => string;

export function translate(lang: Lang, en: string, vars?: Record<string, string | number>): string {
  let s = lang === "fr" ? (fr[en] ?? en) : en;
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
  return hit ? hit.replace(/#/g, () => nums[i++] ?? "") : en;
}

const Ctx = createContext<Lang>("en");
export const LangProvider = Ctx.Provider;

export function useT() {
  const lang = useContext(Ctx);
  return useMemo(() => ({ lang, t: ((en, v) => translate(lang, en, v)) as T, note: (s: string) => translateNote(lang, s) }), [lang]);
}
