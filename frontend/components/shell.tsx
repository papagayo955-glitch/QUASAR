"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { SWRConfig } from "swr";
import { send, useApi } from "@/lib/api";
import { LangProvider, useT } from "@/lib/i18n";
import type { Me } from "@/lib/types";
import { Button, cx, Loading } from "./ui";

const NAV: [string, string][] = [
  ["/", "Overview"], ["/transactions", "Transactions"], ["/planning", "Financial planning"], ["/salary", "Salary and purchasing power"],
  ["/lifestyle", "Lifestyle simulator"], ["/economy", "Economic intelligence"], ["/goals", "Financial goals"], ["/subscriptions", "Subscriptions"],
  ["/reports", "Reports"], ["/analyst", "AI financial analyst"],
];
const MIND: [string, string][] = [
  ["/intelligence", "Intelligence"], ["/observatory", "Global observatory"], ["/worldview", "Worldview"], ["/library", "Library"],
  ["/learn", "Learning"], ["/knowledge", "Knowledge map"], ["/companion", "AI companion"],
];

function Nav({ me, onGo }: { me: Me; onGo?: () => void }) {
  const path = usePathname();
  const { t } = useT();
  const item = ([href, label]: [string, string]) => {
    const on = href === "/" ? path === "/" : path.startsWith(href);
    return (
      <li key={href}><Link href={href} onClick={onGo} aria-current={on ? "page" : undefined}
        className={cx("flex min-h-8 items-center rounded-md px-3 text-[0.93rem]", on ? "bg-raised font-medium text-ink shadow-[inset_2px_0_0_var(--color-green)]" : "text-muted hover:bg-panel hover:text-ink")}>{t(label)}</Link></li>
    );
  };
  return (
    <nav aria-label={t("Main")} className="flex h-full flex-col gap-4 p-4">
      <Link href="/" onClick={onGo} className="px-3 pt-2 font-serif text-[1.35rem] font-medium">Quasar</Link>
      <div><h2 id="nav-money" className="mb-1 px-3 text-sm !font-medium text-muted">{t("Your money")}</h2><ul aria-labelledby="nav-money">{NAV.map(item)}</ul></div>
      <div><h2 id="nav-mind" className="mb-1 px-3 text-sm !font-medium text-muted">{t("The world and your ideas")}</h2><ul aria-labelledby="nav-mind">{MIND.map(item)}</ul></div>
      <div className="mt-auto border-t border-line pt-3">
        <ul>{item(["/settings", "Settings"])}</ul>
        <p className="mt-2 truncate px-3 text-sm text-muted" title={me.email}>{me.name || me.email}</p>
        <button type="button" className="px-3 py-1 text-sm text-muted hover:text-ink" onClick={async () => { await send("POST", "/auth/logout"); location.assign("/login"); }}>{t("Sign out")}</button>
      </div>
    </nav>
  );
}

function Frame({ me, children }: { me: Me; children: ReactNode }) {
  const { t, lang } = useT();
  const [open, setOpen] = useState(false);
  const drawer = useRef<HTMLDialogElement>(null);
  useEffect(() => { document.documentElement.lang = lang; }, [lang]);
  useEffect(() => { if (open) drawer.current?.showModal(); else drawer.current?.close(); }, [open]);
  return (
    <div className="lg:grid lg:grid-cols-[252px_minmax(0,1fr)]">
      <a href="#main" className="sr-only z-50 rounded bg-green px-3 py-2 text-[#04130c] focus:not-sr-only focus:fixed focus:left-3 focus:top-3">{t("Skip to content")}</a>
      <aside className="sticky top-0 hidden h-dvh overflow-y-auto border-r border-line bg-side lg:block"><Nav me={me} /></aside>
      <header className="sticky top-0 z-30 flex items-center justify-between border-b border-line bg-side px-4 py-2 lg:hidden">
        <Link href="/" className="font-serif text-xl">Quasar</Link><Button onClick={() => setOpen(true)} aria-expanded={open}>{t("Menu")}</Button>
      </header>
      <dialog ref={drawer} aria-label={t("Menu")} onClose={() => setOpen(false)} onClick={(e) => e.target === drawer.current && setOpen(false)} className="m-0 h-dvh max-h-none w-72 border-r border-line bg-side p-0"><Nav me={me} onGo={() => setOpen(false)} /></dialog>
      <main id="main" className="mx-auto w-full max-w-[1320px] px-4 pb-20 pt-7 sm:px-8 lg:pt-10">{children}</main>
    </div>
  );
}

export function Shell({ children }: { children: ReactNode }) {
  const { data, error } = useApi<Me>("/me");
  if (!data) return <main className="mx-auto max-w-md p-10"><Loading error={error} /></main>;
  return <SWRConfig value={{ revalidateOnFocus: false }}><LangProvider value={data.settings.language ?? "en"}><Frame me={data}>{children}</Frame></LangProvider></SWRConfig>;
}
