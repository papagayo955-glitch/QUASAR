export type Kind = "recorded" | "assumption" | "estimate" | "projection";
export type Fig<V = number> = { value: V | null; kind: Kind; how: string; unit: string };
export type Flows = { income: number; expense: number; net: number; fixed: number; variable: number; essential: number; discretionary: number };
export type Me = {
  id: number; email: string; name: string; created_at: string;
  settings: { language?: "en" | "fr"; ai_enabled?: boolean; ai_transactions?: boolean; ai_intellect?: boolean };
  profile: { country?: string; city?: string; currency?: string; housing?: string; employment?: string; contract?: string; currencies?: string[]; salary?: Partial<SalaryInput> };
  ai: { configured: boolean; model: string | null };
};
export type SalaryInput = { status: string; gross_monthly: number; months: number; bonus_annual: number; monthly_hours: number; health_plan_monthly: number; civil_bonus_share: number; withholding_rate: number | null; parts: number; couple: boolean; other_taxable_annual: number };
export type Account = { id: number; name: string; kind: string; currency: string; opening_balance: number; opening_date: string; archived: boolean; transactions: number; balance: number | null };
export type Category = { id: number; key: string; name_en: string; name_fr: string; kind: "income" | "expense" | "transfer"; nature: "fixed" | "variable"; essential: boolean };
export type Tx = { id: number; date: string; amount: number; currency: string; description: string; merchant: string; category_id: number | null; account_id: number; notes: string; source: string; original: Record<string, string> | null; import_batch_id: number | null };
export type Goal = { id: number; name: string; kind: string; target_amount: number; saved_amount: number; monthly_contribution: number; target_date: string | null; priority: number; status: string; remaining: number; progress: number; required_monthly: Fig; projected_months: number | null; projected_date: Fig<string>; months_late: number; on_track: boolean };
export type Insight = { id: string; tone: "risk" | "watch" | "good" | "note"; title: string; body: string; calc: string; kind: Kind; weight: number; transaction_ids: number[] };
export type Upcoming = { date: string; name: string; amount: number; direction: "in" | "out"; category: string; cadence: string; key: string };
export type Recurring = { key: string; name: string; direction: "in" | "out"; cadence: string; amount: number; last_amount: number; annual: number; monthly: number; last: string; next: string; active: boolean; count: number; category: string; category_id: number | null; variable: boolean; price_change: { from: number; to: number; pct: number; since: string } | null; transaction_ids: number[] };
export type SeriesPoint = { start: string; label: string; income: number; expense: number; net: number; savings_rate: number | null; liquid: number; savings_balance: number; net_position: number; partial: boolean };
export type Overview = {
  granularity: string; start: string; end: string; label: string; partial: boolean; days_compared: number; has_previous: boolean; currency: string;
  figures: Record<string, Fig>; previous: Flows; averages: Flows & { months: number };
  distribution: { key: string; amount: number; previous: number; nature: string; essential: boolean }[];
  series: SeriesPoint[]; insights: Insight[]; upcoming: Upcoming[]; goals: Goal[]; first_date: string | null; last_date: string | null; has_accounts: boolean; has_transactions: boolean;
};
