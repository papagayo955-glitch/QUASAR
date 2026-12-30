"use client";
import { useState } from "react";
import { CitiesTab, PowerTab } from "@/components/purchasing";
import { Calculator, CompareTab, TargetTab } from "@/components/salary";
import { Loading, PageHead, ProvenanceKey, Tabs } from "@/components/ui";
import { useApi } from "@/lib/api";
import { useT } from "@/lib/i18n";
import type { Me } from "@/lib/types";

type Tab = "calc" | "target" | "compare" | "power" | "places";

export default function Salary() {
  const { t } = useT();
  const [tab, setTab] = useState<Tab>("calc");
  const { data: me, error } = useApi<Me>("/me");
  if (!me) return <Loading error={error} />;
  return (
    <>
      <PageHead title={t("Salary and purchasing power")} intro={t("What a salary really gives you, what the life you want requires, and what money buys where you live.")} />
      <Tabs label={t("Tools")} value={tab} onChange={setTab} options={[["calc", t("Salary calculator")], ["target", t("Salary target")], ["compare", t("Compare salaries")], ["power", t("Purchasing power")], ["places", t("Cities and countries")]]} />
      <div className="pt-7">
        {tab === "calc" && <Calculator me={me} />}{tab === "target" && <TargetTab me={me} />}{tab === "compare" && <CompareTab me={me} />}{tab === "power" && <PowerTab me={me} />}{tab === "places" && <CitiesTab me={me} />}
      </div>
      <div className="mt-10"><ProvenanceKey /></div>
    </>
  );
}
