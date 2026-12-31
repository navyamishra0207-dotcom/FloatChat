// Turns a message into an Intent. Everything here is deterministic and validated: a language model may help
// classify (see llm.ts) but its output goes through sanitize() too, so only known values ever reach the data.
import type { Area, Intent, Statistic, Topic, Variable, View } from "./types";

export const AREA_NAMES: Record<Area, string> = { arabian_sea: "Arabian Sea", bay_of_bengal: "Bay of Bengal" };
export const AREA_PATTERNS: Record<Area, RegExp> = { arabian_sea: /\barabian\b/i, bay_of_bengal: /\bbengal\b/i };
export const ALL_AREAS = Object.keys(AREA_NAMES) as Area[];
export const DEPTHS_DEFAULT = [0, 10, 25, 50, 75, 100, 150, 200, 300, 500, 750, 1000];
export const MAX_QUESTION = 300;
export const MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const MONTH_KEYS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];

export type Loaded = { years: Record<Area, string[]>; depths: number[] };
export type Slots = Partial<Omit<Intent, "areas" | "years">> & { areas: Area[]; years: string[] };
export type Parsed = { slots: Slots; followUp: boolean };

const YEAR = "(?:19|20)\\d\\d";
const nearest = (list: number[], x: number) => list.reduce((b, v) => (Math.abs(v - x) < Math.abs(b - x) ? v : b));
const unique = <T,>(xs: T[]) => [...new Set(xs)];

export function expandYears(q: string, latest: string): string[] {
  const out: string[] = [];
  const range = new RegExp(`\\b(?:(?:between|from)\\s+)?(${YEAR})\\s*(?:to|through|thru|until|till|[-–—])\\s*(${YEAR})\\b|\\b(?:between|from)\\s+(${YEAR})\\s+and\\s+(${YEAR})\\b`, "gi");
  let rest = q;
  for (const m of q.matchAll(range)) {
    const a = Number(m[1] ?? m[3]), b = Number(m[2] ?? m[4]);
    for (let y = Math.min(a, b); y <= Math.max(a, b) && y - Math.min(a, b) < 25; y++) out.push(String(y));
    rest = rest.replace(m[0], " ");
  }
  const since = new RegExp(`\\b(?:since|after|starting|from)\\s+(${YEAR})\\b`, "i").exec(rest);
  if (since) for (let y = Number(since[1]); y <= Number(latest) && y - Number(since[1]) < 25; y++) out.push(String(y));
  else out.push(...(rest.match(new RegExp(`\\b${YEAR}\\b`, "g")) ?? []));
  return unique(out).sort();
}

export function parseSlots(q: string, loaded: Loaded): Parsed {
  const all = unique(Object.values(loaded.years).flat()).sort();
  const latest = all.at(-1) ?? "2025";
  const s: Slots = { areas: ALL_AREAS.filter((a) => AREA_PATTERNS[a].test(q)), years: expandYears(q, latest) };
  if (/\b(?:all years|every year|each year|over the years|year by year|year over year|across (?:all )?years|annual|yearly|long[- ]term|decade)\b/i.test(q)) s.years = all;
  if (/\b(?:both|compare|comparison|versus|vs\.?|between the two|difference)\b/i.test(q) && s.areas.length < 2 && !/\bbetween\s+\d/i.test(q)) s.areas = [...ALL_AREAS];

  // topic
  let topic: Topic | undefined;
  if (/\b(?:help|what can you (?:do|answer|tell)|what (?:questions|can i ask)|how (?:do|can) i (?:use|ask)|capabilit\w+|examples?)\b/i.test(q)) topic = "help";
  else if (/\b(?:anomal\w*|suspicious|faulty|outliers?|bad (?:readings?|data|values?)|flagged|unusual (?:readings?|profiles?)|data quality|detectors?|isolation forest|forest model)\b/i.test(q) && !/\bannual anomal/i.test(q)) topic = "anomalies";
  else if (/\b(?:temperature|temp|salinity|salty|saltiest|freshest|fresher|warm\w*|cold\w*|hot\w*|cool\w*|sst|psu|degc|celsius|mean|average|median|typical|statistics?|stats?|climatolog\w*|profile of)\b/i.test(q)) topic = "stats";
  else if (/\b(?:loaded|coverage|available|status|which years|what years|what data|how many (?:profiles?|floats?|files?)|data (?:set|available)|years? (?:do you|are)|latest|last update)\b/i.test(q)) topic = "status";
  if (topic) s.topic = topic;

  if (/\b(?:salinity|salty|saltiest|freshest|fresher|psu|salt)\b/i.test(q)) s.variable = "psal";
  else if (/\b(?:temperature|temp|warm\w*|cold\w*|hot\w*|cool\w*|sst|degc|celsius|heat)\b/i.test(q)) s.variable = "temp";
  if (/\b(?:sst|sea surface|surface)\b/i.test(q)) s.depth = 0;
  const d = /(\d{1,4})\s*(?:dbar|db|m\b|metres?|meters?)/i.exec(q);
  if (d) s.depth = nearest(loaded.depths, Number(d[1]));
  const m = MONTH_KEYS.findIndex((k) => new RegExp(`\\b${k}[a-z]*\\b`, "i").test(q.replace(/\bmay\s+(?:i|you|we)\b/i, "")));
  if (m >= 0) s.month = m + 1;

  if (/\b(?:median)\b/i.test(q)) s.statistic = "median";
  else if (/\b(?:maximum|max|peak value|highest (?:value|reading)|largest)\b/i.test(q)) s.statistic = "max";
  else if (/\b(?:minimum|min|lowest (?:value|reading)|smallest)\b/i.test(q)) s.statistic = "min";

  const hot = /\b(?:warmest|hottest|saltiest|highest|peak|maximum month)\b/i.test(q), cold = /\b(?:coldest|coolest|freshest|lowest)\b/i.test(q);
  if ((hot || cold) && !s.statistic) { s.view = "extreme"; s.extreme = hot ? "max" : "min"; }
  else if (/\b(?:profile|vertical|by depth|with depth|all depths|depth structure|water column)\b/i.test(q)) s.view = "profile";
  else if (/\b(?:seasonal|season|climatolog\w*|typical year|average year|each month)\b/i.test(q)) s.view = "seasonal";
  else if (/\b(?:trend|warming|cooling|change[sd]?|increas\w*|decreas\w*|over time|rising|falling|drift)\b/i.test(q)) s.view = "trend";
  else if (/\b(?:compare|comparison|versus|vs\.?|difference)\b/i.test(q)) s.view = "compare";
  else if (/\b(?:monthly|by month|month by month)\b/i.test(q)) s.view = "monthly";

  if (/\b(?:both detectors|both models|compare detectors|rule and forest|rule vs forest)\b/i.test(q)) s.detector = "both";
  else if (/\b(?:forest|isolation|machine[- ]learning|ml model|model)\b/i.test(q)) s.detector = "forest";
  else if (/\b(?:rule|robust|z-score)\b/i.test(q)) s.detector = "rule";

  const cue = /^\s*(?:and|also|now|then|what about|how about|same|what if|ok(?:ay)?|try|instead|only|just)\b|\b(?:instead|same (?:for|but|thing)|that (?:one|area|year)|there)\b/i.test(q);
  const words = q.trim().split(/\s+/).length;
  return { slots: s, followUp: cue || (!s.topic && words <= 8) };
}

const TOPICS: Topic[] = ["stats", "anomalies", "status", "help"];
const VIEWS: View[] = ["monthly", "trend", "seasonal", "profile", "compare", "extreme"];
const STATISTICS: Statistic[] = ["mean", "min", "max", "median"];

/** Check anything that came from the browser or a language model; unknown values are dropped. */
export function sanitize(raw: unknown, loaded: Loaded): Slots | null {
  if (!raw || typeof raw !== "object") return null;
  const o = raw as Record<string, unknown>;
  const pick = <T extends string>(v: unknown, allowed: readonly T[]): T | undefined => (typeof v === "string" && (allowed as readonly string[]).includes(v) ? (v as T) : undefined);
  const areas = Array.isArray(o.areas) ? unique(o.areas.filter((a): a is Area => ALL_AREAS.includes(a as Area))) : [];
  const years = Array.isArray(o.years) ? unique(o.years.map(String).filter((y) => new RegExp(`^${YEAR}$`).test(y))).sort().slice(0, 25) : [];
  const s: Slots = { areas, years };
  s.topic = pick(o.topic, TOPICS);
  s.view = pick(o.view, VIEWS);
  s.statistic = pick(o.statistic, STATISTICS);
  s.variable = pick<Variable>(o.variable, ["temp", "psal"]);
  s.extreme = pick(o.extreme, ["max", "min"] as const);
  s.detector = pick(o.detector, ["rule", "forest", "both"] as const);
  if (typeof o.depth === "number" && Number.isFinite(o.depth) && o.depth >= 0 && o.depth <= 2000) s.depth = nearest(loaded.depths, o.depth);
  if (typeof o.month === "number" && Number.isInteger(o.month) && o.month >= 1 && o.month <= 12) s.month = o.month;
  return s.topic ? s : { ...s, topic: undefined };
}

export type Resolved = { intent: Intent; assumed: string[] } | { problem: string };

/** Fill the gaps from the earlier question (for follow-ups) or from sensible defaults, and say which. */
export function resolve(parsed: Parsed, context: Slots | null, loaded: Loaded): Resolved {
  const { slots: s, followUp } = parsed;
  const inherit = followUp && context ? context : null;
  const topic = s.topic ?? inherit?.topic;
  if (!topic) return { problem: "refuse" };
  const sameTopic = inherit && inherit.topic === topic;
  const allYears = unique(Object.values(loaded.years).flat()).sort();
  if (topic === "help" || topic === "status") return { intent: { topic, areas: s.areas, years: s.years }, assumed: [] };
  if (!allYears.length) return { problem: "No data has been loaded into this site yet." };
  const assumed: string[] = [];
  const areas = s.areas.length ? s.areas : (inherit?.areas.length ? inherit.areas : [...ALL_AREAS]);
  if (!s.areas.length && !inherit?.areas.length) assumed.push("both seas");
  const wantedYears = s.years.length ? s.years : (inherit?.years.length ? inherit.years : []);
  const have = unique(areas.flatMap((a) => loaded.years[a])).sort();
  let years = wantedYears.filter((y) => have.includes(y));
  if (wantedYears.length && !years.length) return { problem: `I have no data for ${wantedYears.join(", ")} in ${areas.map((a) => AREA_NAMES[a]).join(" or ")}. Loaded years: ${have.length ? `${have[0]}–${have.at(-1)}` : "none"}.` };
  if (wantedYears.length > years.length) assumed.push(`only ${years.join(", ")} is loaded`);
  if (!wantedYears.length) { years = have; assumed.push(`all loaded years (${have[0]}–${have.at(-1)})`); }
  const intent: Intent = { topic, areas, years };
  if (topic === "anomalies") {
    intent.detector = s.detector ?? (sameTopic ? inherit?.detector : undefined) ?? "rule";
    return { intent, assumed };
  }
  intent.variable = s.variable ?? inherit?.variable ?? "temp";
  if (!s.variable && !inherit?.variable) assumed.push("temperature");
  intent.depth = s.depth ?? inherit?.depth ?? 0;
  if (s.depth === undefined && inherit?.depth === undefined) assumed.push("the surface (0 dbar)");
  intent.month = s.month ?? (sameTopic && !s.view ? inherit?.month : undefined) ?? null;
  intent.statistic = s.statistic ?? inherit?.statistic ?? "mean";
  let view = s.view ?? (sameTopic && !s.years.length && !s.areas.length ? inherit?.view : undefined);
  if (view === "compare" && areas.length < 2) { intent.areas = [...ALL_AREAS]; }
  if (!view) view = areas.length > 1 && years.length === 1 ? "compare" : years.length > 1 && !intent.month ? "trend" : "monthly";
  if (view === "monthly" && years.length > 1) view = "trend";
  if (view === "monthly" && areas.length > 1) view = "compare";
  intent.view = view;
  if (view === "extreme") intent.extreme = s.extreme ?? inherit?.extreme ?? "max";
  return { intent, assumed };
}

export function parse(q: string, loaded: Loaded, context: unknown = null): Resolved {
  const parsed = parseSlots(q, loaded);
  return resolve(parsed, sanitize(context, loaded), loaded);
}
