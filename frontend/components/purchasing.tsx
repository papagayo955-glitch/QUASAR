"use client";
import { useState } from "react";
import { send, useApi, useCalc } from "@/lib/api";
import { day, money, num, percent, today } from "@/lib/format";
import { useRefresh } from "@/lib/hooks";
import { useT } from "@/lib/i18n";
import type { Me } from "@/lib/types";
import { C, Chart } from "./charts";
import { Button, Empty, ErrorNote, Figure, Loading, NumberField, PercentField, Section, SelectField, Slider, Source, TextField, useAction } from "./ui";

type Price = { key: string; id?: number; group: string; name: string; price: number; unit: string; place: string; coverage: string; date: string; source: string; url: string; own: boolean; quantity: number };
type Rents = { cities: Record<string, { rent_m2: number; coverage: string }>; source: string; url: string; period: string; what_en: string; what_fr: string };
type Inflation = { value: number; period: string; source: string; url: string };
type Prices = { items: Price[]; rents: Rents; inflation: Inflation };
type Power = { buys: Price[]; erosion: { year: number; real_value: number; needed: number }[]; inflation: number; inflation_reference: Inflation; rent: null | { city: string; monthly: number; m2_for_amount: number; rent_m2: number; coverage: string; source: string; url: string; period: string }; essential_months: number | null; annual: number };
const GROUPS = { housing: "Housing", groceries: "Groceries", transport: "Transport", entertainment: "Entertainment", travel: "Travel", consumer: "Consumer goods" } as Record<string, string>;

export function PowerTab({ me }: { me: Me }) {
  const { t, lang } = useT();
  const refresh = useRefresh();
  const { data: base } = useApi<Prices>("/prices");
  const [v, setV] = useState({ amount: 100, place: me.profile.city ?? "Paris", inflation: null as number | null, years: 5, surface: 35 });
  const { data: r, error } = useCalc<Power>("/purchasing-power", v.amount > 0 ? v : null);
  const [own, setOwn] = useState({ name: "", group: "groceries", price: 0, unit: "", place: "", observed_on: today() });
  const act = useAction();
  if (!base) return <Loading />;
  const places = Object.keys(base.rents.cities);
  const last = r?.erosion.at(-1);
  return (
    <div className="space-y-10">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <NumberField label={t("Amount")} value={v.amount} onChange={(x) => setV({ ...v, amount: x ?? 0 })} />
        <SelectField label={t("City")} value={places.includes(v.place) ? v.place : ""} onChange={(x) => setV({ ...v, place: x })} options={[["", t("Anywhere in France")], ...places.map((p): [string, string] => [p, p])]} />
        <PercentField label={t("Inflation per year")} allowEmpty value={v.inflation} onChange={(x) => setV({ ...v, inflation: x })} hint={t("Empty uses {p}, {m}.", { p: percent(base.inflation.value, 1), m: day(base.inflation.period, lang) })} />
        <Slider label={t("Years ahead")} value={v.years} min={1} max={30} onChange={(x) => setV({ ...v, years: x })} format={(x) => num(x)} />
      </div>
      {!r ? <Loading error={error} /> : (
        <>
          <p className="max-w-[46rem] font-serif text-[1.6rem] leading-[1.45]">{t("Every month, {a} is {y} per year.", { a: money(v.amount), y: money(r.annual) })}{" "}
            {r.essential_months !== null && t("It equals {n} months of your essential spending.", { n: num(r.essential_months, 1) })}{" "}
            {last && <>{t("With prices rising {p} a year, {a} will buy what", { p: percent(r.inflation, 1), a: money(v.amount) })} <Figure f={{ value: last.real_value, kind: "projection", how: "amount ÷ (1 + inflation) ^ years", unit: "eur" }} /> {t("buys today, {n} years from now.", { n: v.years })}</>}</p>
          <div className="grid gap-10 lg:grid-cols-2">
            <Section title={t("What {a} buys", { a: money(v.amount) })} note={t("Only prices with a source and a date are used. Add your own below to cover your daily life.")}>
              <table className="data w-full"><thead><tr><th scope="col">{t("Item")}</th><th scope="col" className="r">{t("Price")}</th><th scope="col" className="r">{t("Quantity")}</th></tr></thead><tbody>{r.buys.map((b) => (
                <tr key={b.key}><td>{b.name}<span className="block text-sm text-muted">{b.coverage && `${b.coverage}. `}<Source name={b.source} url={b.url} date={b.date} /></span></td><td className="r">{money(b.price, { cents: true })}<span className="block text-sm text-muted">{b.unit}</span></td><td className="r font-medium">{num(b.quantity, 1)}</td></tr>))}</tbody></table>
            </Section>
            <div className="space-y-10">
              <Chart title={t("Real value over time")} rows={r.erosion.map((e) => ({ label: t("Year {n}", { n: e.year }), real: e.real_value, needed: e.needed }))} series={[{ key: "real", name: t("What it will be worth in today's money"), color: C.green, dash: true }, { key: "needed", name: t("Amount needed to buy the same"), color: C.orange, dash: true }]} zero={false} fmt={(x) => money(x, { cents: true })} note={t("Projection at a constant rate. Actual inflation varies.")} />
              {r.rent && <Section title={t("Renting in {c}", { c: r.rent.city })}>
                <Slider label={t("Surface")} value={v.surface} min={9} max={150} onChange={(x) => setV({ ...v, surface: x })} format={(x) => `${num(x)} m²`} />
                <p className="mt-2">{t("At the median of {p} per m², {s} m² cost", { p: money(r.rent.rent_m2, { cents: true }), s: v.surface })} <Figure className="font-semibold" f={{ value: r.rent.monthly, kind: "estimate", how: "median rent per m² × surface", unit: "eur" }} /> {t("per month before charges, and {a} rents {m} m².", { a: money(v.amount), m: num(r.rent.m2_for_amount, 1) })}</p>
                <p className="mt-2 text-sm text-muted">{lang === "fr" ? base.rents.what_fr : base.rents.what_en} <Source name={r.rent.source} url={r.rent.url} date={r.rent.period} /></p></Section>}
            </div>
          </div>
        </>
      )}
      <Section title={t("Prices you have seen")} note={t("Record what you actually pay. These stay private and appear in the list above.")}>
        <form className="grid items-end gap-3 sm:grid-cols-2 lg:grid-cols-[2fr_1.2fr_1fr_1fr_1fr_1.2fr_auto]" onSubmit={(e) => { e.preventDefault(); act.run(async () => { await send("POST", "/prices", { ...own, unit: own.unit || "unit" }); setOwn({ ...own, name: "", price: 0 }); await refresh(); }); }}>
          <TextField label={t("Item")} value={own.name} onChange={(x) => setOwn({ ...own, name: x })} required maxLength={120} />
          <SelectField label={t("Group")} value={own.group} onChange={(x) => setOwn({ ...own, group: x })} options={Object.entries(GROUPS).map(([k, l]) => [k, t(l)])} />
          <NumberField label={t("Price")} value={own.price} onChange={(x) => setOwn({ ...own, price: x ?? 0 })} /><TextField label={t("Unit")} value={own.unit} onChange={(x) => setOwn({ ...own, unit: x })} placeholder="kg" maxLength={40} />
          <TextField label={t("City")} value={own.place} onChange={(x) => setOwn({ ...own, place: x })} maxLength={80} /><TextField label={t("Date")} type="date" value={own.observed_on} onChange={(x) => setOwn({ ...own, observed_on: x })} required /><Button type="submit" busy={act.busy} disabled={!own.name || own.price <= 0}>{t("Add")}</Button>
        </form><ErrorNote text={act.error} />
        <ul className="mt-3">{base.items.filter((i) => i.own).map((i) => <li key={i.key} className="flex items-center gap-3">{i.name}, {money(i.price, { cents: true })} / {i.unit} <Button look="quiet" onClick={() => act.run(async () => { await send("DELETE", `/prices/${i.id}`); await refresh(); })}>{t("Remove")}</Button></li>)}</ul>
      </Section>
    </div>
  );
}

type CityCost = { city: string; rent: number; rent_m2: number; coverage: string; other: number; transport_pass: number | null; total: number };
type Cities = { a: CityCost; b: CityCost; difference: number; ratio: number; same_zone: boolean; sources: { what: string; source: string; url: string; period: string }[]; salary?: { net_a: number; net_b: number; gross_b: number }; other_basis: string; other_input: number };
type Countries = { available: boolean; a: string; b: string; pli_a: number; pli_b: number; year: number; amount: number; equivalent: number; source: string; url: string };
const CODES = ["FR", "DE", "ES", "IT", "PT", "BE", "NL", "LU", "IE", "AT", "EL", "PL", "CZ", "SE", "DK", "FI", "CH", "NO", "RO", "HU"];

export function CitiesTab({ me }: { me: Me }) {
  const { t, lang } = useT();
  const refresh = useRefresh();
  const { data: base } = useApi<Prices>("/prices");
  const [v, setV] = useState({ a: "Paris", b: me.profile.city && me.profile.city !== "Paris" ? me.profile.city : "Lyon", surface: 35, other_monthly: null as number | null, net_salary: 2500 as number | null });
  const [w, setW] = useState({ a: "FR", b: "PT", amount: 2000 });
  const names = Object.keys(base?.rents.cities ?? {});
  const known = names.includes(v.b) ? v : { ...v, b: "Lyon" };
  const { data: r, error } = useCalc<Cities>("/compare/cities", base ? known : null);
  const { data: k } = useCalc<Countries>("/compare/countries", w.amount > 0 ? w : null);
  const act = useAction();
  const country = (c: string) => new Intl.DisplayNames(lang, { type: "region" }).of(c === "EL" ? "GR" : c) ?? c;
  const opts = CODES.map((c): [string, string] => [c, country(c)]).sort((x, y) => x[1].localeCompare(y[1]));
  if (!base) return <Loading />;
  return (
    <div className="space-y-12">
      <Section title={t("The same life in two French cities")}>
        <div className="mb-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <SelectField label={t("City A")} value={v.a} onChange={(x) => setV({ ...v, a: x })} options={names.map((n) => [n, n])} /><SelectField label={t("City B")} value={known.b} onChange={(x) => setV({ ...v, b: x })} options={names.map((n) => [n, n])} />
          <Slider label={t("Surface")} value={v.surface} min={9} max={150} onChange={(x) => setV({ ...v, surface: x })} format={(x) => `${num(x)} m²`} />
          <NumberField label={t("Other spending in city A")} allowEmpty value={v.other_monthly} onChange={(x) => setV({ ...v, other_monthly: x })} hint={t("Empty uses your average without rent.")} /><NumberField label={t("Net salary in city A")} allowEmpty value={v.net_salary} onChange={(x) => setV({ ...v, net_salary: x })} />
        </div>
        {!r ? <Loading error={error} /> : (
          <>
            {r.salary && <p className="mb-4 max-w-[46rem] font-serif text-[1.6rem] leading-[1.45]">{t("To keep the life {s} net gives you in {a}, you would need", { s: money(r.salary.net_a), a: r.a.city })} <Figure className="font-medium" f={{ value: r.salary.net_b, kind: "estimate", how: "net salary + difference in monthly cost", unit: "eur" }} /> {t("net in {b}.", { b: r.b.city })}</p>}
            <table className="data w-full max-w-3xl"><thead><tr><th scope="col">{t("Per month")}</th><th scope="col" className="r">{r.a.city}</th><th scope="col" className="r">{r.b.city}</th></tr></thead><tbody>
              <tr><td>{t("Rent, {n} m²", { n: v.surface })}</td><td className="r">{money(r.a.rent)}</td><td className="r">{money(r.b.rent)}</td></tr><tr><td>{t("Everything else")}</td><td className="r">{money(r.a.other)}</td><td className="r">{money(r.b.other)}</td></tr>
              <tr className="font-semibold"><td>{t("Total")}</td><td className="r">{money(r.a.total)}</td><td className="r">{money(r.b.total)}</td></tr><tr className="text-muted"><td>{t("Of which monthly transport pass")}</td><td className="r">{r.a.transport_pass ? money(r.a.transport_pass, { cents: true }) : t("no sourced price")}</td><td className="r">{r.b.transport_pass ? money(r.b.transport_pass, { cents: true }) : t("no sourced price")}</td></tr></tbody></table>
            <div className="mt-3 max-w-3xl space-y-1 text-sm text-muted">{r.same_zone && <p>{t("No official figure compares everyday prices between these two cities, so they are treated as equal. Only rent differs.")}</p>}<p>{lang === "fr" ? base.rents.what_fr : base.rents.what_en}</p>{r.sources.map((s) => <p key={s.what}><Source name={s.source} url={s.url} date={s.period} /></p>)}</div>
          </>)}
      </Section>
      <Section title={t("Between two countries")} note={t("Uses Eurostat price levels for household consumption. National averages, rent included.")}>
        <div className="mb-5 grid max-w-3xl gap-4 sm:grid-cols-3"><SelectField label={t("Country A")} value={w.a} onChange={(x) => setW({ ...w, a: x })} options={opts} /><SelectField label={t("Country B")} value={w.b} onChange={(x) => setW({ ...w, b: x })} options={opts} /><NumberField label={t("Amount in country A")} value={w.amount} onChange={(x) => setW({ ...w, amount: x ?? 0 })} /></div>
        {k && (k.available ? <><p className="max-w-[46rem] font-serif text-[1.6rem] leading-[1.45]">{t("What costs {x} in {a} costs about", { x: money(k.amount), a: country(k.a) })} <Figure className="font-medium" f={{ value: k.equivalent, kind: "estimate", how: "amount × price level B ÷ price level A", unit: "eur" }} /> {t("in {b}.", { b: country(k.b) })}</p><p className="mt-2 text-sm text-muted">{t("Price levels {y}, EU = 100: {a} {x}, {b} {z}.", { y: k.year, a: country(k.a), x: num(k.pli_a, 1), b: country(k.b), z: num(k.pli_b, 1) })} <Source name={k.source} url={k.url} date={String(k.year)} /></p></>
          : <Empty title={t("Price levels have not been downloaded")} text={t("They come from Eurostat when indicators are refreshed.")}><Button busy={act.busy} onClick={() => act.run(async () => { await send("POST", "/indicators/refresh"); await refresh(); })}>{t("Download now")}</Button></Empty>)}<ErrorNote text={act.error} />
      </Section>
    </div>
  );
}
