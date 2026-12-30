// Decide which fixed question type a message is. No free-form queries ever reach the data.
export const AREAS = { arabian_sea: /\barabian\b/i, bay_of_bengal: /\bbengal\b/i } as const;
export type Area = keyof typeof AREAS;
export const DEPTHS = [0, 10, 50, 100, 200, 500, 1000];
export const MAX_QUESTION = 300;
const MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];

export type Intent =
  | { kind: "status" }
  | { kind: "anomalies"; area: Area; year: string; detector: "rule" | "forest" }
  | { kind: "stats"; area: Area; year: string; variable: "temp" | "psal"; depth: number; month: number | null }
  | { kind: "need"; message: string }
  | { kind: "refuse" };

export function parse(q: string): Intent {
  const areas = (Object.keys(AREAS) as Area[]).filter((a) => AREAS[a].test(q));
  const years = [...new Set(q.match(/\b(?:19|20)\d\d\b/g) ?? [])];
  const area = areas.length === 1 ? areas[0] : null;
  const year = years.length === 1 ? years[0] : null;
  const where = "Name one sea (Arabian Sea or Bay of Bengal) and one year";

  if (/\b(?:anomal\w*|suspicious|faulty|outliers?|unusual readings?|flagged)\b/i.test(q)) {
    if (!area || !year) return { kind: "need", message: `${where}, for example: find suspicious readings in the Arabian Sea in 2022.` };
    return { kind: "anomalies", area, year, detector: /\b(?:forest|model|isolation)\b/i.test(q) ? "forest" : "rule" };
  }
  const variable = /\b(?:salinity|salt|psal|psu)\b/i.test(q) ? "psal"
    : /\b(?:temperature|temp|warm|cold|degc)\b/i.test(q) ? "temp" : null;
  if (/\b(?:mean|average|median|statistics?|stats?|typical)\b/i.test(q) || variable) {
    if (!variable) return { kind: "need", message: "Say whether you mean temperature or salinity." };
    if (!area || !year) return { kind: "need", message: `${where}, for example: average temperature at 100 dbar in the Bay of Bengal in 2022.` };
    const d = /(\d{1,4})\s*(?:dbar|db|m\b|metres?|meters?)/i.exec(q);
    const wanted = /\bsurface\b/i.test(q) ? 0 : d ? Number(d[1]) : null;
    if (wanted === null) return { kind: "need", message: `Give a depth in dbar. Loaded depths: ${DEPTHS.join(", ")}.` };
    const depth = DEPTHS.reduce((best, x) => (Math.abs(x - wanted) < Math.abs(best - wanted) ? x : best));
    const m = MONTHS.findIndex((name) => new RegExp(`\\b${name}[a-z]*\\b`, "i").test(q));
    return { kind: "stats", area, year, variable, depth, month: m >= 0 ? m + 1 : null };
  }
  if (/\b(?:data status|status|(?:what|which) (?:data|years|areas)\b.*\b(?:loaded|available|have)|what(?:'s| is)? (?:loaded|available)|how many profiles)\b/i.test(q)) return { kind: "status" };
  return { kind: "refuse" };
}
