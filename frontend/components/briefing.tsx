"use client";
import Link from "next/link";
import { moment } from "@/lib/format";
import { useT } from "@/lib/i18n";
import { STATUS } from "./events";
import type { ResourceItem } from "./mind";
import { cx, Tag } from "./ui";

type Item = { id: number; title: string; summary: string; domain_name: string; status: string; source: string; url: string; date: string; why: string[] };
export type BriefingItem = { id: number; created_at: string; window_days: number; considered: number; sections: { key: string; items: Item[] }[]; idea: { key: string; name: string; text: string }; resource: ResourceItem | null; challenge: { key: string; title: string } };
const NAMES: Record<string, string> = { major: "Most significant", own: "Your own fields", economy: "Economy", world: "World affairs", science: "Science and discovery", technology: "Technology", interests: "Close to your interests" };

export function BriefingBody({ b, short }: { b: BriefingItem; short?: boolean }) {
  const { t, lang } = useT();
  const line = (i: Item, first: boolean) => (
    <li key={i.id} className="py-3">
      <Link href={`/observatory?event=${i.id}`} className={cx("font-serif leading-snug hover:underline", first ? "text-[1.45rem]" : "text-[1.1rem]")}>{i.title}</Link>
      {(first || !short) && i.summary && <p className="mt-1 line-clamp-3 max-w-[70ch] text-muted">{i.summary}</p>}
      <p className="mt-1 flex flex-wrap items-center gap-x-3 text-sm text-muted"><span>{i.domain_name}</span><a className="link" href={i.url} target="_blank" rel="noopener noreferrer">{i.source}</a>{["allegation", "speculation"].includes(i.status) && <Tag tone={STATUS[i.status][1]}>{t(STATUS[i.status][0])}</Tag>}{!short && i.why.length > 0 && <span>{t("Chosen because")}{t(":")} {i.why.join(", ")}</span>}</p>
    </li>
  );
  const shown = short ? b.sections.slice(0, 1) : b.sections;
  return (
    <div className={short ? "" : "space-y-9"}>
      <p className="mb-2 max-w-[75ch] text-sm text-muted">{b.window_days === 1 ? t("Prepared {d} from {n} events of the last 24 hours.", { d: moment(b.created_at, lang), n: b.considered }) : t("Prepared {d} from {n} events of the last {k} days.", { d: moment(b.created_at, lang), n: b.considered, k: b.window_days })}</p>
      {!b.sections.length && <p>{t("No event matched your categories in this period.")}</p>}
      {shown.map((s, k) => <section key={s.key}>{!short && <h2>{t(NAMES[s.key] ?? s.key)}</h2>}<ul className="divide-y divide-line">{s.items.map((i, j) => line(i, k === 0 && j === 0))}</ul></section>)}
      <section className={cx("rounded-xl bg-panel p-5", short && "mt-3")}><h3>{t("An idea for today")}</h3><p className="mt-1 max-w-[70ch]"><Link className="link" href={`/knowledge?concept=${b.idea.key}`}>{b.idea.name}</Link>. {b.idea.text}</p>
        {!short && <>{b.resource && <p className="mt-2">{t("To read")}{t(":")} <a className="link" href={b.resource.url} target="_blank" rel="noopener noreferrer">{b.resource.title}</a>, {b.resource.authors}. <span className="text-muted">{b.resource.why}</span></p>}<p className="mt-2">{t("To work on")}{t(":")} <Link className="link" href={`/learn?exercise=${b.challenge.key}`}>{b.challenge.title}</Link></p></>}</section>
    </div>
  );
}
