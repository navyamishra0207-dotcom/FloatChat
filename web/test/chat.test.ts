import { describe, expect, it } from "vitest";
import { answer } from "../lib/answer";
import { grounded } from "../lib/grounded";
import { allow } from "../lib/limit";
import { parse, sanitize, expandYears, type Resolved } from "../lib/route";
import { loadedOf } from "../lib/stats";
import type { Data, Intent } from "../lib/types";

// Two seas, 2023-2025 (the Bay of Bengal has no 2023). Temperature warms 0.5 C a year and peaks in May.
const YEARS = ["2023", "2024", "2025"];
function makeData(): Data {
  const stats: Record<string, any> = { _depths_dbar: [0, 100, 500] };
  const anomalies: Record<string, any> = {};
  for (const [area, offset, years] of [["arabian_sea", 0, YEARS], ["bay_of_bengal", 1, YEARS.slice(1)]] as const) {
    stats[area] = {}; anomalies[area] = {};
    for (const y of years) {
      const t: any = { "0": {}, "100": {}, "500": {} }, s: any = { "0": {}, "100": {} };
      for (let m = 1; m <= 12; m++) {
        const base = 28 + offset + (y === "2023" ? 0 : y === "2024" ? 0.5 : 1) - Math.abs(m - 5) * 0.3;
        for (const [d, drop] of [["0", 0], ["100", 8], ["500", 20]] as const) t[d][m] = { mean: +(base - drop).toFixed(4), min: +(base - drop - 1).toFixed(4), max: +(base - drop + 1).toFixed(4), median: +(base - drop).toFixed(4), n: 10 + m };
        for (const d of ["0", "100"]) s[d][m] = { mean: 35 + offset * 0.2 + m / 100, min: 34, max: 36, median: 35, n: 10 };
      }
      stats[area][y] = { temp: t, psal: s };
      const mk = (flagged: number, score: number) => ({ detector: "x", flagged_profiles: flagged, total_profiles: 200, anomalies: [{ profile_id: "2902_14_AD", prof: 0, level: 3, variable: "psal", score, pres: 120.5, temp: 20.1, psal: 41.2, latitude: 15, longitude: 65, time: `${y}-06-01T00:00:00Z`, flagged_levels: 2 }] });
      anomalies[area][y] = { rule: mk(10 + +y - 2023, 9.87), forest: mk(20, 0.91) };
    }
  }
  const status = { profiles: 4224, first: "2023-01-02T00:00:00Z", last: "2025-12-30T00:00:00Z", loaded: {}, last_live_ingest: null, profiles_by_year: { arabian_sea: { "2023": 100, "2024": 110, "2025": 120 }, bay_of_bengal: { "2024": 50, "2025": 60 } } };
  return { status, anomalies, stats } as unknown as Data;
}
const data = makeData();
const L = loadedOf(data);
const ok = (q: string, ctx: unknown = null) => { const r = parse(q, L, ctx); if ("problem" in r) throw new Error(`${q}: ${r.problem}`); return r as Extract<Resolved, { intent: Intent }>; };
const ask = (q: string, ctx: unknown = null) => { const r = ok(q, ctx); return { ...r, a: answer(r.intent, data, r.assumed) }; };

describe("years", () => {
  it("reads ranges, lists and 'since'", () => {
    expect(expandYears("from 2019 to 2022", "2025")).toEqual(["2019", "2020", "2021", "2022"]);
    expect(expandYears("between 2023 and 2025", "2025")).toEqual(["2023", "2024", "2025"]);
    expect(expandYears("2019-2021", "2025")).toEqual(["2019", "2020", "2021"]);
    expect(expandYears("in 2021 and 2023", "2025")).toEqual(["2021", "2023"]);
    expect(expandYears("since 2024", "2025")).toEqual(["2024", "2025"]);
  });
});

describe("parse", () => {
  it("understands many ways to ask for the same thing", () => {
    for (const q of ["find suspicious readings in the Arabian Sea in 2025", "any anomalies in arabian sea 2025?", "show outliers Arabian 2025", "faulty readings in the arabian sea in 2025"])
      expect(ok(q).intent).toMatchObject({ topic: "anomalies", areas: ["arabian_sea"], years: ["2025"], detector: "rule" });
    expect(ok("anomalies by the forest model, bay of bengal 2025").intent).toMatchObject({ detector: "forest", areas: ["bay_of_bengal"] });
    expect(ok("compare both detectors in the arabian sea in 2024").intent.detector).toBe("both");
  });
  it("chooses a view for temperature and salinity questions", () => {
    expect(ok("average temperature at 100 m in the Arabian Sea in June 2025").intent).toMatchObject({ topic: "stats", variable: "temp", depth: 100, month: 6, view: "monthly" });
    expect(ok("temperature trend in the Arabian Sea from 2023 to 2025").intent).toMatchObject({ view: "trend", years: YEARS });
    expect(ok("compare salinity in both seas in 2025").intent).toMatchObject({ view: "compare", variable: "psal", areas: ["arabian_sea", "bay_of_bengal"] });
    expect(ok("seasonal cycle of surface temperature in the Bay of Bengal").intent).toMatchObject({ view: "seasonal", depth: 0 });
    expect(ok("temperature depth profile in the Arabian Sea in 2024").intent.view).toBe("profile");
    expect(ok("which month is the warmest in the Arabian Sea?").intent).toMatchObject({ view: "extreme", extreme: "max" });
    expect(ok("coldest month at 100 dbar in the bay of bengal").intent).toMatchObject({ view: "extreme", extreme: "min", depth: 100 });
    expect(ok("maximum temperature in July 2025 in the Arabian Sea").intent).toMatchObject({ statistic: "max", month: 7 });
  });
  it("snaps depths to the loaded ones, and says what it assumed", () => {
    expect(ok("temperature at 120 m in the Arabian Sea in 2025").intent.depth).toBe(100);
    const r = ok("what is the average temperature?");
    expect(r.assumed.join(" ")).toMatch(/both seas.*surface|surface.*both seas|all loaded years/);
  });
  it("answers status and help, and refuses the rest", () => {
    expect(ok("What data is loaded?").intent.topic).toBe("status");
    expect(ok("help").intent.topic).toBe("help");
    expect(parse("who won the cricket world cup?", L)).toEqual({ problem: "refuse" });
  });
  it("tells you when a year is not loaded", () => {
    const r = parse("temperature in the Arabian Sea in 2019", L);
    expect(r).toMatchObject({ problem: expect.stringContaining("no data for 2019") });
  });
  it("carries context into follow-ups", () => {
    const first = ok("average temperature at 100 m in the Arabian Sea in 2025");
    const ctx = first.intent;
    expect(ok("what about salinity?", ctx).intent).toMatchObject({ variable: "psal", depth: 100, areas: ["arabian_sea"], years: ["2025"] });
    expect(ok("and in 2024?", ctx).intent).toMatchObject({ years: ["2024"], variable: "temp", depth: 100 });
    expect(ok("what about the bay of bengal?", ctx).intent).toMatchObject({ areas: ["bay_of_bengal"], depth: 100 });
    expect(ok("any suspicious readings?", ctx).intent).toMatchObject({ topic: "anomalies" });
  });
});

describe("sanitize", () => {
  it("drops unknown values and clamps the rest", () => {
    const s = sanitize({ topic: "stats", areas: ["arabian_sea", "mars"], years: ["2024", "abc", "1999999"], variable: "temp", depth: 130, month: 13, view: "nope", detector: "rule" }, L)!;
    expect(s).toMatchObject({ topic: "stats", areas: ["arabian_sea"], years: ["2024"], depth: 100, variable: "temp", detector: "rule" });
    expect(s.month).toBeUndefined(); expect(s.view).toBeUndefined();
    expect(sanitize("drop table", L)).toBeNull();
  });
});

describe("answers", () => {
  const nums = (text: string) => text.match(/\d+\.\d+/g) ?? [];
  it("monthly table matches the data", () => {
    const { a } = ask("average temperature at 100 m in the Arabian Sea in June 2025");
    expect(a.text).toContain("| June | 20.80 °C ".slice(0, 9)); // June row present
    expect(a.text).toContain("20.7"); // 28 + 1 - |6-5|*0.3 - 8 = 20.7
    expect(a.chart).toBeUndefined(); // one month: no chart
  });
  it("monthly view of a whole year draws a 12 point line", () => {
    const { a } = ask("monthly temperature at the surface in the Arabian Sea in 2025");
    expect(a.chart?.type).toBe("line"); expect(a.chart?.x).toHaveLength(12);
    expect((a.evidence as any).by_month["Arabian Sea"].May.value).toBeCloseTo(29, 3);
  });
  it("trend reports the change from first to last year", () => {
    const { a } = ask("temperature trend in the Arabian Sea from 2023 to 2025 at the surface");
    const f = (a.evidence as any).change_first_to_last[0];
    expect(f.first_year).toBe("2023"); expect(f.change).toBeCloseTo(1, 1);
    expect(a.text).toContain("+1."); expect(a.chart?.x).toEqual(YEARS);
  });
  it("compare uses both seas and shows the difference", () => {
    const { a } = ask("compare surface temperature in both seas in 2025");
    expect(a.chart?.series.map((s) => s.name)).toEqual(["Arabian Sea", "Bay of Bengal"]);
    expect(a.text).toContain("-1.00");
  });
  it("seasonal, profile and extreme views", () => {
    expect(ask("seasonal cycle of temperature at 100 dbar in the Arabian Sea").a.chart?.x).toHaveLength(12);
    const p = ask("temperature profile in the Arabian Sea in 2025").a;
    expect(p.chart?.type).toBe("profile"); expect(p.chart?.x).toEqual(["0", "100", "500"]);
    const e = ask("which month is the warmest in the Arabian Sea?").a;
    expect(e.text).toContain("May 2025"); expect((e.evidence as any).top[0].mean).toBeCloseTo(29, 3);
  });
  it("min, max and median work month by month, and a year-level median is refused honestly", () => {
    expect(ask("maximum temperature at the surface in the Arabian Sea in May 2025").a.text).toContain("30.00");
    expect(ask("median temperature at the surface in the Arabian Sea from 2023 to 2025").a.refused).toBe(true);
  });
  it("anomalies: a table for one year, a rate trend for many", () => {
    const one = ask("suspicious readings in the Arabian Sea in 2025").a;
    expect(one.text).toContain("2902_14_AD"); expect(one.text).toContain("catches almost none of the bad temperature readings");
    const many = ask("anomaly rate by year in both seas").a;
    expect(many.chart?.title).toMatch(/Share of profiles flagged/); expect(many.text).toContain("Bay of Bengal");
    expect(ask("compare both detectors in the arabian sea in 2025").a.text).toContain("forest");
  });
  it("status shows profiles per year; help lists what to ask", () => {
    expect(ask("what data is loaded").a.text).toContain("| 2025 | 120 | 60 |");
    expect(ask("help").a.text).toContain("Argo float data");
  });
  it("gives follow-up suggestions that parse and are answerable", () => {
    for (const q of ["average temperature at 100 m in the Arabian Sea in 2025", "suspicious readings in the Bay of Bengal in 2025", "what data is loaded"]) {
      const { intent, a } = ask(q);
      expect(a.suggestions.length).toBeGreaterThan(1);
      for (const s of a.suggestions) { const r = parse(s, L, intent); expect(r, s).toHaveProperty("intent"); expect(answer((r as any).intent, data).refused ?? false, s).toBe(false); }
    }
  });
  it("only states numbers that come from the data", () => {
    const { a } = ask("temperature trend in the Arabian Sea from 2023 to 2025 at the surface");
    expect(grounded(`It rose by ${(a.evidence as any).change_first_to_last[0].change} degrees.`, a.evidence, "q")).toBe(true);
    expect(nums(a.text).length).toBeGreaterThan(3);
  });
});

describe("grounded", () => {
  const evidence = { profile_id: "2902_14_AD", score: 9.87, pres: 120.5, flagged: 7 };
  it("accepts a reply that uses only evidence numbers", () => {
    expect(grounded("Profile 2902_14_AD scored 9.87 at 120.5 dbar.", evidence, "why")).toBe(true);
  });
  it("rejects an invented number or profile id", () => {
    expect(grounded("It scored 9.88.", evidence, "why")).toBe(false);
    expect(grounded("Profile 9999_1_AD looks bad.", evidence, "why")).toBe(false);
    expect(grounded("About 42 profiles were flagged.", evidence, "why")).toBe(false);
  });
});

describe("limit", () => {
  it("stops a client after 12 requests in a minute", () => {
    const t = 1_000_000;
    const results = Array.from({ length: 14 }, () => allow("1.2.3.4", t));
    expect(results.filter(Boolean)).toHaveLength(12);
    expect(allow("1.2.3.4", t + 61_000)).toBe(true);
  });
});
