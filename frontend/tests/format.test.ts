import { describe, expect, it } from "vitest";
import { day, money, num, parseNumber, percent } from "../lib/format";
import { translate, translateNote } from "../lib/i18n";

const plain = (s: string) => s.replace(/[\u202f\u00a0]/g, " ").replace(/\u2212/g, "-");

describe("European formats", () => {
  it("writes money with a comma and a trailing euro sign", () => {
    expect(plain(money(1234.5, { cents: true }))).toBe("1 234,50 €");
    expect(plain(money(-20))).toBe("-20 €");
    expect(money(null)).toBe("–");
  });
  it("writes percentages and numbers", () => {
    expect(plain(percent(0.1234, 1))).toBe("12,3 %");
    expect(plain(num(1234.56, 1))).toBe("1 234,6");
  });
  it("reads both French and English typing", () => {
    expect(parseNumber("1 234,56")).toBe(1234.56);
    expect(parseNumber("1234.56")).toBe(1234.56);
    expect(parseNumber("-12,5")).toBe(-12.5);
    expect(parseNumber("abc")).toBeNull();
    expect(parseNumber("")).toBeNull();
  });
  it("writes dates in the chosen language", () => {
    expect(day("2027-02-01", "fr")).toContain("févr");
  });
});

describe("translation", () => {
  it("fills variables and uses the singular for one", () => {
    expect(translate("en", "{n} months late", { n: 1 })).toBe("1 month late");
    expect(translate("en", "{n} months late", { n: 3 })).toBe("3 months late");
    expect(translate("fr", "{n} years", { n: 1 })).toBe("1 an");
  });
  it("keeps the numbers of a calculation note", () => {
    expect(translateNote("fr", "average over 12 full months")).toBe("moyenne sur 12 mois complets");
  });
  it("names server identifiers in both languages", () => {
    expect(translate("en", "monthly")).toBe("monthly");
    expect(translate("fr", "monthly")).toBe("chaque mois");
  });
});
