"use client";
import { useMemo } from "react";
import { useSWRConfig } from "swr";
import { useApi } from "./api";
import { useT } from "./i18n";
import type { Category } from "./types";

export function useCategories() {
  const { data } = useApi<Category[]>("/categories");
  const { lang, t } = useT();
  return useMemo(() => {
    const list = data ?? [];
    const label = (c: Category) => (lang === "fr" ? c.name_fr : c.name_en);
    const byId = new Map(list.map((c) => [c.id, c]));
    const byKey = new Map(list.map((c) => [c.key, c]));
    return {
      list, byId, byKey, label,
      name: (id: number | null) => (id && byId.get(id) ? label(byId.get(id)!) : t("Uncategorised")),
      nameOf: (key: string) => (byKey.get(key) ? label(byKey.get(key)!) : t("Uncategorised")),
      options: (kinds: string[] = ["income", "expense", "transfer"]): [string, string][] => list.filter((c) => kinds.includes(c.kind)).map((c) => [String(c.id), label(c)]),
    };
  }, [data, lang, t]);
}

/** After any change to money data, every cached figure may be stale. */
export function useRefresh() {
  const { mutate } = useSWRConfig();
  return () => mutate((k) => k !== "/me" && k !== "/categories");
}
