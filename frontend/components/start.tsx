"use client";
import { useState } from "react";
import { useApi } from "@/lib/api";
import { useT } from "@/lib/i18n";
import type { Account } from "@/lib/types";
import { ImportDialog } from "./import";
import { AccountDialog, TxDialog } from "./transactions";
import { Button } from "./ui";

export function Start({ hasAccount }: { hasAccount: boolean }) {
  const { t } = useT();
  const [open, setOpen] = useState<"account" | "import" | "tx" | null>(null);
  const { data: accounts } = useApi<Account[]>("/accounts");
  return (
    <div className="max-w-2xl">
      <h1>{t("Start with your own numbers")}</h1>
      <p className="mt-2 text-muted">{t("Every figure here comes from your transactions, so there is nothing to show yet.")}</p>
      <ol className="mt-8 space-y-6">
        <li className="border-l-2 border-line-strong pl-5"><h2>{t("Add an account")}</h2><p className="mb-3 mt-1 text-muted">{t("Give its name and its balance on a given date. No bank password is ever requested.")}</p><Button look={hasAccount ? "plain" : "main"} onClick={() => setOpen("account")}>{t("Add account")}</Button></li>
        <li className="border-l-2 border-line-strong pl-5"><h2>{t("Bring in your history")}</h2><p className="mb-3 mt-1 text-muted">{t("Download a CSV file from your bank's website. Three months or more unlock recurring payments and forecasts.")}</p>
          <div className="flex flex-wrap gap-2"><Button look={hasAccount ? "main" : "plain"} disabled={!hasAccount} onClick={() => setOpen("import")}>{t("Import a CSV file")}</Button><Button disabled={!hasAccount} onClick={() => setOpen("tx")}>{t("Add transactions by hand")}</Button></div></li>
      </ol>
      {open === "account" && <AccountDialog account={null} onClose={() => setOpen(null)} />}
      {open === "import" && accounts && <ImportDialog accounts={accounts} onClose={() => setOpen(null)} />}
      {open === "tx" && accounts && <TxDialog tx={null} accounts={accounts} onClose={() => setOpen(null)} />}
    </div>
  );
}
