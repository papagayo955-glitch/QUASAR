import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, it } from "vitest";
import { fr } from "../lib/fr";
import { labels } from "../lib/labels";

const root = join(__dirname, "..");
const files = ["app", "components"].flatMap((d) => (readdirSync(join(root, d), { recursive: true }) as string[]).filter((f) => f.endsWith(".tsx")).map((f) => join(root, d, f)));
const vars = (s: string) => (s.match(/\{\w+\}/g) ?? []).sort().join();

it("has a French text for every literal passed to t()", () => {
  const missing = new Set<string>();
  for (const f of files) for (const m of readFileSync(f, "utf8").matchAll(/(?<![\w.])t\(\s*"((?:[^"\\]|\\.)*)"/g)) {
    const key = JSON.parse(`"${m[1]}"`) as string;
    if (fr[key] === undefined && !labels[key]) missing.add(key);
  }
  expect([...missing]).toEqual([]);
});

it("keeps the same variables in both languages", () => {
  expect(Object.entries(fr).filter(([k, v]) => vars(k) !== vars(v))).toEqual([]);
});
