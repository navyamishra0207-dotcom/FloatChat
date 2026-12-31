import { ALL_AREAS, DEPTHS_DEFAULT, type Loaded } from "./route";
import type { Area, Cell, Data, Statistic, Variable } from "./types";

export function loadedOf(data: Data): Loaded {
  const years = { arabian_sea: [], bay_of_bengal: [] } as Record<Area, string[]>;
  for (const a of ALL_AREAS) years[a] = Object.keys(data.stats[a] ?? {}).sort();
  return { years, depths: data.stats._depths_dbar?.length ? data.stats._depths_dbar : DEPTHS_DEFAULT };
}

export const cellOf = (d: Data, a: Area, year: string, v: Variable, depth: number, month: number): Cell | undefined =>
  d.stats[a]?.[year]?.[v]?.[String(depth)]?.[String(month)];

export const valueOf = (c: Cell | undefined, st: Statistic): number | null => (c ? (c[st] ?? null) : null);

/** One number for several months or years. Means are weighted by profile count; min and max are exact;
 *  a median cannot be combined, so it is reported as unavailable (null). */
export function combine(cells: (Cell | undefined)[], st: Statistic): { value: number | null; n: number } {
  const have = cells.filter((c): c is Cell => !!c);
  const n = have.reduce((t, c) => t + c.n, 0);
  if (!have.length) return { value: null, n: 0 };
  if (st === "mean") return { value: have.reduce((t, c) => t + c.mean * c.n, 0) / n, n };
  if (st === "median") return { value: null, n };
  const vals = have.map((c) => c[st]).filter((x): x is number => typeof x === "number");
  if (vals.length < have.length) return { value: null, n };
  return { value: st === "min" ? Math.min(...vals) : Math.max(...vals), n };
}
export const round = (x: number | null, d: number) => (x === null ? null : Number(x.toFixed(d)));
export const MONTHS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12];
