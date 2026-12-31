"use client";
import { useEffect, useState } from "react";
import { Button, ErrorNote, Segmented, TextField, useAction } from "@/components/ui";
import { send, useApi } from "@/lib/api";
import type { Lang } from "@/lib/format";
import { LangProvider, useT } from "@/lib/i18n";

function Form({ setLang }: { setLang: (l: Lang) => void }) {
  const { t, lang } = useT();
  const { data } = useApi<{ registration: boolean }>("/auth/config");
  const [mode, setMode] = useState<"in" | "new">("in");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const { busy, error, run } = useAction();
  const fresh = mode === "new";
  return (
    <main className="grid min-h-dvh lg:grid-cols-[1.15fr_1fr]">
      <section className="hidden flex-col justify-between border-r border-line bg-side p-14 lg:flex">
        <p className="font-serif text-2xl">Quasar</p>
        <div className="max-w-[34rem] font-serif text-[2.1rem] leading-[1.3] text-muted">
          <p>{t("Where your money goes.")}</p><p>{t("Where it will take you.")}</p><p>{t("What the life you want costs.")}</p><p>{t("What the world is about to change.")}</p><p className="text-ink">{t("What to do about it today.")}</p>
        </div>
        <p className="max-w-md text-sm text-muted">{t("Runs on your own server. Your transactions are never sent to an AI service unless you turn that on.")}</p>
      </section>
      <section className="flex flex-col justify-center px-6 py-10 sm:px-14">
        <form className="w-full max-w-sm space-y-4" onSubmit={(e) => { e.preventDefault(); run(async () => { await send("POST", fresh ? "/auth/register" : "/auth/login", fresh ? { email, password, name, language: lang } : { email, password }); location.assign("/"); }); }}>
          <h1>{fresh ? t("Create your account") : t("Sign in")}</h1>
          {fresh && <TextField label={t("Name")} value={name} onChange={setName} autoComplete="name" maxLength={120} />}
          <TextField label={t("Email")} type="email" value={email} onChange={setEmail} required autoComplete="email" />
          <TextField label={t("Password")} type="password" value={password} onChange={setPassword} required autoComplete={fresh ? "new-password" : "current-password"} minLength={fresh ? 12 : 1} hint={fresh ? t("At least 12 characters.") : undefined} />
          <ErrorNote text={error} />
          <Button look="main" type="submit" busy={busy} className="w-full">{fresh ? t("Create account") : t("Sign in")}</Button>
          {data?.registration && <p className="text-muted">{fresh ? t("Already registered?") : t("First time here?")} <button type="button" className="link" onClick={() => setMode(fresh ? "in" : "new")}>{fresh ? t("Sign in") : t("Create an account")}</button></p>}
        </form>
        <div className="mt-12"><Segmented label={t("Language")} value={lang} onChange={setLang} options={[["en", "English"], ["fr", "Français"]]} /></div>
      </section>
    </main>
  );
}

export default function Login() {
  const [lang, setLang] = useState<Lang>("en");
  useEffect(() => { if (navigator.language.startsWith("fr")) setLang("fr"); }, []);
  useEffect(() => { document.documentElement.lang = lang; }, [lang]);
  return <LangProvider value={lang}><Form setLang={setLang} /></LangProvider>;
}
