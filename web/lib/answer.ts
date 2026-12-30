import { type Intent } from "./route";
import type { Answer, AnomalyResult, Data, MonthStat } from "./types";

const TITLE = { arabian_sea: "Arabian Sea", bay_of_bengal: "Bay of Bengal" } as const;
const UNIT = { temp: "°C", psal: "PSU" } as const;
const NAME = { temp: "temperature", psal: "salinity" } as const;
const MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const CAVEAT = "These are unverified flags, not confirmed bad data. The rule detector catches almost none of the bad temperature readings, so a short list does not mean the temperatures are clean.";

const num = (v: number | null | undefined, d = 3) => (v === null || v === undefined ? "—" : v.toFixed(d));

export function loadedList(data: Data): string {
  const keys = Object.keys(data.status.loaded ?? {});
  return keys.length ? keys.map((k) => k.replace("_", " ").replace(":", " ")).join(", ") : "none yet";
}

export function answer(intent: Intent, data: Data): Answer {
  switch (intent.kind) {
    case "refuse":
      return { refused: true, evidence: null, text: "I only answer three kinds of question, about the Arabian Sea and Bay of Bengal in the years that are loaded: suspicious readings (anomalies), average temperature or salinity at a depth, and what data is loaded. I can't answer other questions because I have no data to check them against." };
    case "need":
      return { refused: true, evidence: null, text: intent.message };
    case "status": {
      const s = data.status;
      if (!s.profiles) return { evidence: s, text: "No Argo data has been loaded into this site yet." };
      return { evidence: s, text: `This site holds **${s.profiles.toLocaleString("en-US")} profiles** from ${String(s.first).slice(0, 10)} to ${String(s.last).slice(0, 10)}.\n\nLoaded: ${loadedList(data)}.\n\nLast live ingest: ${s.last_live_ingest ?? "not run yet"}.` };
    }
    case "anomalies": {
      const r: AnomalyResult | undefined = data.anomalies[intent.area]?.[intent.year]?.[intent.detector];
      const where = `${TITLE[intent.area]} in ${intent.year}`;
      if (!r) return { refused: true, evidence: null, text: `The ${intent.detector} detector has no results for ${where}. Loaded: ${loadedList(data)}.` };
      if (!r.anomalies.length) return { evidence: r, text: `No readings were flagged in the ${where} by the ${intent.detector} detector. ${CAVEAT}` };
      const rows = r.anomalies.slice(0, 10).map((a) =>
        `| ${a.profile_id} | ${a.time.slice(0, 10)} | ${num(a.pres, 1)} | ${num(a.temp)} | ${num(a.psal)} | ${a.flagged_levels.toLocaleString("en-US")} | ${num(a.score, 2)} |`);
      const evidence = { area: TITLE[intent.area], year: intent.year, detector: intent.detector, flagged_profiles: r.flagged_profiles, total_profiles: r.total_profiles, anomalies: r.anomalies.slice(0, 10) };
      return { evidence, text: [
        `The ${intent.detector} detector flagged readings in **${r.flagged_profiles.toLocaleString("en-US")} of ${r.total_profiles.toLocaleString("en-US")} profiles** in the ${where}. Worst reading of the top profiles. ${CAVEAT}`,
        "", "| Profile | Date | Pressure (dbar) | Temperature (°C) | Salinity (PSU) | Flagged levels | Score |", "| --- | --- | --- | --- | --- | --- | --- |", ...rows,
      ].join("\n") };
    }
    case "stats": {
      const months = (data.stats as any)?.[intent.area]?.[intent.year]?.[intent.variable]?.[String(intent.depth)] as Record<string, MonthStat> | undefined;
      const where = `${NAME[intent.variable]} at ${intent.depth} dbar in the ${TITLE[intent.area]}, ${intent.year}`;
      if (!months || !Object.keys(months).length) return { refused: true, evidence: null, text: `I have no ${where}. Loaded: ${loadedList(data)}.` };
      const unit = UNIT[intent.variable];
      const picked = intent.month ? { [String(intent.month)]: months[String(intent.month)] } : months;
      const entries = Object.entries(picked).filter(([, v]) => v);
      if (!entries.length) return { refused: true, evidence: null, text: `I have no ${where} for ${MONTH_NAMES[(intent.month ?? 1) - 1]}.` };
      const evidence = { area: TITLE[intent.area], year: intent.year, variable: NAME[intent.variable], depth_dbar: intent.depth, unit, monthly_mean: Object.fromEntries(entries.map(([m, v]) => [MONTH_NAMES[Number(m) - 1], v])) };
      const rows = entries.map(([m, v]) => `| ${MONTH_NAMES[Number(m) - 1]} | ${num(v.mean, 3)} ${unit} | ${v.n.toLocaleString("en-US")} |`);
      return { evidence, text: [`Monthly mean ${where}. One quality-controlled value per profile, taken within a tolerance of the depth.`, "", "| Month | Mean | Profiles |", "| --- | --- | --- |", ...rows].join("\n") };
    }
  }
}
