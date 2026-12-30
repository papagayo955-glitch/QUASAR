"use client";
import { useState } from "react";
import { useT } from "@/lib/i18n";
import type { Insight } from "@/lib/types";
import { Button, Tag } from "./ui";

const LABEL = { risk: "Risk", watch: "To check", good: "Good news", note: "For information" } as const;

export function InsightList({ items, limit = 99, onShow }: { items: Insight[]; limit?: number; onShow: (i: Insight) => void }) {
  const { t } = useT();
  const [all, setAll] = useState(false);
  if (!items.length) return <p className="text-muted">{t("Nothing unusual. More history makes this more useful.")}</p>;
  return (
    <>
      <ul className="divide-y divide-line border-y border-line">
        {(all ? items : items.slice(0, limit)).map((i) => (
          <li key={i.id} className="py-3.5">
            <div className="flex flex-wrap items-start justify-between gap-x-3 gap-y-1"><p className="min-w-0 flex-1 font-medium">{i.title}</p><Tag tone={i.tone}>{t(LABEL[i.tone])}</Tag></div>
            <p className="mt-1 max-w-[68ch] text-muted">{i.body}</p>
            <details className="mt-1.5 text-sm"><summary className="w-fit text-muted hover:text-ink">{t("How this was calculated")}</summary>
              <p className="num mt-1 whitespace-normal rounded bg-panel px-2.5 py-1.5">{i.calc}</p>
              {i.transaction_ids.length > 0 && <Button look="quiet" className="-ml-2 mt-1 text-sm" onClick={() => onShow(i)}>{t("Show the {n} transactions", { n: i.transaction_ids.length })}</Button>}
            </details>
          </li>
        ))}
      </ul>
      {items.length > limit && <button type="button" className="link mt-2 text-sm" onClick={() => setAll(!all)}>{all ? t("Show fewer") : t("Show all {n}", { n: items.length })}</button>}
    </>
  );
}
