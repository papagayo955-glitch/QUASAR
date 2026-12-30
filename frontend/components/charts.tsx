"use client";
import { type ReactNode, useState } from "react";
import { Area, Bar, BarChart, CartesianGrid, ComposedChart, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { money, num } from "@/lib/format";
import { useT } from "@/lib/i18n";
import { cx } from "./ui";

export type Series = { key: string; name: string; color: string; dash?: boolean };
export type Row = { label: string } & Record<string, number | string | [number, number] | null>;
const GRID = "#2a2d2f";
const TICK = { fill: "#9aa09c", fontSize: 12 };
export const C = { green: "#2fa36f", blue: "#4f93d8", orange: "#e0813a", violet: "#8d7fe0", gold: "#b98a12", rose: "#d45f8f" };

const compact = (v: number) => (Math.abs(v) >= 10000 ? `${num(v / 1000, 0)} k` : num(v, Math.abs(v) < 10 ? 1 : 0));

type Fmt = (v: number) => string;
type TipProps = { active?: boolean; label?: string | number; payload?: readonly { payload?: Row }[]; series: Series[]; fmt: Fmt; band?: { key: string; name: string } };

function Tip({ active, label, payload, series, fmt, band }: TipProps) {
  const row = payload?.[0]?.payload;
  if (!active || !row) return null;
  const b = band ? row[band.key] : null;
  return (
    <div className="rounded-lg border border-line-strong bg-raised px-3 py-2 text-sm shadow-xl">
      <p className="mb-1 text-muted">{label}</p>
      {series.map((s) => typeof row[s.key] === "number" && (
        <p key={s.key} className="flex items-center justify-between gap-5"><span className="flex items-center gap-2"><Key s={s} />{s.name}</span><span className="num font-medium">{fmt(row[s.key] as number)}</span></p>
      ))}
      {band && Array.isArray(b) && <p className="num text-muted">{band.name}: {fmt(b[0])} – {fmt(b[1])}</p>}
    </div>
  );
}

function Key({ s }: { s: Series }) {
  return <span aria-hidden className="inline-block w-3.5 border-t-2" style={{ borderColor: s.color, borderStyle: s.dash ? "dashed" : "solid" }} />;
}

type Props = {
  title: string; rows: Row[]; series: Series[]; kind?: "line" | "bar"; height?: number; fmt?: Fmt; band?: { key: string; name: string }; aside?: ReactNode; note?: ReactNode; zero?: boolean; mark?: string; bare?: boolean;
};

export function Chart({ title, rows, series, kind = "line", height = 260, fmt = (v) => money(v), band, aside, note, zero = true, mark, bare }: Props) {
  const { t } = useT();
  const [table, setTable] = useState(false);
  const common = (
    <>
      <CartesianGrid vertical={false} stroke={GRID} />
      <XAxis dataKey="label" tick={TICK} tickLine={false} axisLine={{ stroke: "#3d4244" }} minTickGap={28} dy={4} />
      <YAxis tick={TICK} tickLine={false} axisLine={false} width={52} tickFormatter={compact} domain={zero ? [(min: number) => Math.min(0, min), "auto"] : ["auto", "auto"]} />
      <Tooltip cursor={kind === "bar" ? { fill: "#ffffff0a" } : { stroke: "#565c5e" }} content={(p) => <Tip {...(p as unknown as Omit<TipProps, "series" | "fmt">)} series={series} fmt={fmt} band={band} />} isAnimationActive={false} />
    </>
  );
  return (
    <figure className={cx(!bare && "panel", "min-w-0")}>
      <figcaption className="mb-3 flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <h3>{title}</h3>
        <div className="flex flex-wrap items-center gap-3">{aside}<button type="button" className="text-sm text-muted hover:text-ink" aria-pressed={table} onClick={() => setTable(!table)}>{table ? t("Show chart") : t("Show table")}</button></div>
      </figcaption>
      {series.length > 1 && !table && <ul className="mb-2 flex flex-wrap gap-x-5 gap-y-1 text-sm text-muted">{series.map((s) => <li key={s.key} className="flex items-center gap-2"><Key s={s} />{s.name}</li>)}</ul>}
      {table ? (
        <div className="max-h-80 overflow-auto"><table className="data w-full"><thead><tr><th scope="col">{t("Period")}</th>{series.map((s) => <th key={s.key} scope="col" className="r">{s.name}</th>)}</tr></thead>
          <tbody>{rows.map((r, i) => <tr key={i}><td>{r.label}</td>{series.map((s) => <td key={s.key} className="r">{typeof r[s.key] === "number" ? fmt(r[s.key] as number) : "–"}</td>)}</tr>)}</tbody></table></div>
      ) : (
        <div style={{ height }} role="img" aria-label={`${title}. ${t("Use the table view for exact values.")}`}>
          <ResponsiveContainer width="100%" height="100%">
            {kind === "bar" ? (
              <BarChart data={rows} barGap={2} barCategoryGap="28%" margin={{ top: 6, right: 4, left: 0, bottom: 4 }}>
                {common}
                {series.map((s) => <Bar key={s.key} dataKey={s.key} name={s.name} fill={s.color} maxBarSize={22} radius={[4, 4, 0, 0]} isAnimationActive={false} />)}
              </BarChart>
            ) : (
              <ComposedChart data={rows} margin={{ top: 6, right: 8, left: 0, bottom: 4 }}>
                {common}
                {band && <Area dataKey={band.key} name={band.name} stroke="none" fill={series[0].color} fillOpacity={0.14} isAnimationActive={false} activeDot={false} />}
                {mark && <ReferenceLine x={mark} stroke="#565c5e" />}
                {zero && <ReferenceLine y={0} stroke="#3d4244" />}
                {series.map((s) => <Line key={s.key} dataKey={s.key} name={s.name} type="linear" stroke={s.color} strokeWidth={2} strokeDasharray={s.dash ? "6 4" : undefined} dot={false} activeDot={{ r: 4, stroke: "#17191a", strokeWidth: 2 }} isAnimationActive={false} connectNulls />)}
              </ComposedChart>
            )}
          </ResponsiveContainer>
        </div>
      )}
      {note && <div className="mt-3 max-w-[75ch] text-sm text-muted">{note}</div>}
    </figure>
  );
}
