import { describe, expect, it } from "vitest";
import { answer } from "../lib/answer";
import { grounded } from "../lib/grounded";
import { allow } from "../lib/limit";
import { parse } from "../lib/route";
import type { Data } from "../lib/types";

const data = {
  status: { profiles: 1200, first: "2022-01-02T00:00:00Z", last: "2022-12-30T00:00:00Z", loaded: { "arabian_sea:2022": { matched: 10, done: 10, failed: 0 } }, last_live_ingest: null },
  anomalies: { arabian_sea: { "2022": { rule: { detector: "rule", flagged_profiles: 7, total_profiles: 1200, anomalies: [
    { profile_id: "2902_14_AD", prof: 0, level: 3, variable: "psal", score: 9.87, pres: 120.5, temp: 20.1, psal: 41.2, latitude: 15, longitude: 65, time: "2022-06-01T00:00:00Z", flagged_levels: 2 }] } } } },
  stats: { arabian_sea: { "2022": { temp: { "100": { "6": { mean: 22.4567, n: 31 }, "7": { mean: 21.5, n: 28 } } } } } },
} as unknown as Data;

describe("parse", () => {
  it("routes the three supported questions", () => {
    expect(parse("find suspicious readings in the Arabian Sea in 2022")).toEqual({ kind: "anomalies", area: "arabian_sea", year: "2022", detector: "rule" });
    expect(parse("anomalies by the forest model, bay of bengal 2021")).toMatchObject({ detector: "forest", area: "bay_of_bengal" });
    expect(parse("average temperature at 120 m in the Arabian Sea in June 2022")).toEqual({ kind: "stats", area: "arabian_sea", year: "2022", variable: "temp", depth: 100, month: 6 });
    expect(parse("What data is loaded?")).toEqual({ kind: "status" });
  });
  it("asks for what is missing and refuses the rest", () => {
    expect(parse("find anomalies in 2022").kind).toBe("need");
    expect(parse("salinity in the Arabian Sea in 2022").kind).toBe("need");
    expect(parse("who won the cricket world cup?")).toEqual({ kind: "refuse" });
  });
});

describe("answer", () => {
  it("returns figures that match the data, with the caveat", () => {
    const a = answer(parse("suspicious readings in the Arabian Sea in 2022"), data);
    expect(a.text).toContain("2902_14_AD");
    expect(a.text).toContain("**7 of 1,200 profiles**");
    expect(a.text).toContain("catches almost none of the bad temperature readings");
  });
  it("gives one month or all months of a mean", () => {
    expect(answer(parse("mean temperature at 100 dbar in the Arabian Sea in June 2022"), data).text).toContain("22.457 °C");
    expect(answer(parse("mean temperature at 100 dbar in the Arabian Sea in 2022"), data).text).toContain("| July | 21.500 °C | 28 |");
  });
  it("says so when the area or year is not loaded", () => {
    const a = answer(parse("suspicious readings in the Bay of Bengal in 2022"), data);
    expect(a.refused).toBe(true);
    expect(a.text).toContain("arabian sea 2022");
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
  it("stops a client after 8 requests in a minute", () => {
    const t = 1_000_000;
    const results = Array.from({ length: 10 }, () => allow("1.2.3.4", t));
    expect(results.filter(Boolean)).toHaveLength(8);
    expect(allow("1.2.3.4", t + 61_000)).toBe(true);
  });
});
