import { AREA_NAMES, ALL_AREAS, MONTH_NAMES } from "./route";
import { cellOf, combine, loadedOf, MONTHS, round, valueOf } from "./stats";
import type { Answer, Area, AnomalyResult, Chart, Data, Intent, Statistic, Variable } from "./types";

const UNIT: Record<Variable, string> = { temp: "°C", psal: "PSU" };
const VNAME: Record<Variable, string> = { temp: "temperature", psal: "salinity" };
const DIGITS: Record<Variable, number> = { temp: 2, psal: 3 };
const STAT_LABEL: Record<Statistic, string> = { mean: "Mean", min: "Lowest", max: "Highest", median: "Median" };
const SHORT = MONTH_NAMES.map((m) => m.slice(0, 3));
const CAVEAT = "These are unverified flags, not confirmed bad data. The rule detector catches almost none of the bad temperature readings, so a short list does not mean the temperatures are clean.";

const num = (v: number | null | undefined, d = 3) => (v === null || v === undefined ? "—" : v.toFixed(d));
const sea = (a: Area[]) => (a.length === 1 ? `the ${AREA_NAMES[a[0]]}` : "both seas");
const span = (y: string[]) => (y.length === 1 ? y[0] : `${y[0]}–${y.at(-1)}`);
const inSpan = (y: string[]) => (y.length === 1 ? `in ${y[0]}` : `from ${y[0]} to ${y.at(-1)}`);
const other = (a: Area): Area => (a === "arabian_sea" ? "bay_of_bengal" : "arabian_sea");
const grid = (head: string[], rows: string[][]) => ["| " + head.join(" | ") + " |", "| " + head.map(() => "---").join(" | ") + " |", ...rows.map((r) => "| " + r.join(" | ") + " |")].join("\n");
const signed = (x: number, d: number) => (x > 0 ? "+" : "") + x.toFixed(d);

const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);
export function suggestionsFor(i: Intent, data: Data): string[] {
  return buildSuggestions(i, data).map(cap);
}
function buildSuggestions(i: Intent, data: Data): string[] {
  const L = loadedOf(data);
  const years = [...new Set(Object.values(L.years).flat())].sort();
  if (!years.length) return ["What data is loaded?", "Help"];
  const a = i.areas.length === 1 ? i.areas[0] : "arabian_sea";
  const y = i.years.length ? i.years : years;
  const where = `in the ${AREA_NAMES[a]}`;
  if (i.topic === "stats") {
    const v = i.variable ?? "temp";
    const out: string[] = [];
    if (i.areas.length === 1) out.push(`Compare with the ${AREA_NAMES[other(a)]}`);
    if (years.length > 1 && (i.view !== "trend" || y.length < 2)) out.push(`${VNAME[v]} trend ${years[0]} to ${years.at(-1)} ${where}`);
    if (i.view !== "profile") out.push(`${VNAME[v]} depth profile ${where} in ${y.at(-1)}`);
    if (i.view !== "seasonal") out.push(`Seasonal cycle of ${VNAME[v]} ${where}`);
    if (i.view !== "extreme") out.push(`Which month is the ${v === "psal" ? "saltiest" : "warmest"} ${where}?`);
    out.push(`What about ${VNAME[v === "temp" ? "psal" : "temp"]}?`, `Suspicious readings ${where} in ${y.at(-1)}`);
    return out.slice(0, 4);
  }
  if (i.topic === "anomalies") {
    const out = i.years.length > 1 ? [] : [`Anomaly rate by year in ${i.areas.length === 1 ? AREA_NAMES[a] : "both seas"}`];
    if (i.detector !== "forest") out.push(`Suspicious readings by the forest model ${where} in ${y.at(-1)}`);
    if (i.detector !== "both") out.push(`Compare both detectors ${where} in ${y.at(-1)}`);
    out.push(`Average temperature at 100 dbar ${where} in ${y.at(-1)}`, "What data is loaded?");
    return out.slice(0, 4);
  }
  return [years.length > 1 ? `Average temperature at the surface from ${years[0]} to ${years.at(-1)}` : `Average temperature at the surface in ${years[0]}`, `Compare salinity in both seas in ${years.at(-1)}`,
    `Suspicious readings in the Arabian Sea in ${years.at(-1)}`, "Which month is the warmest in the Bay of Bengal?"];
}

export function answer(i: Intent, data: Data, assumed: string[] = []): Answer {
  const base = { context: i, assumed, suggestions: suggestionsFor(i, data) };
  const refuse = (text: string): Answer => ({ ...base, refused: true, evidence: null, text });
  switch (i.topic) {
    case "help": return { ...base, evidence: null, text: [
      "I answer questions about **Argo float data** in the Arabian Sea and Bay of Bengal. You can ask about:",
      "", "- **Temperature and salinity** at a depth: monthly values, yearly trends, seasonal cycles, depth profiles, the warmest or saltiest month.",
      "- **Comparisons** between the two seas, between years, and between the two anomaly detectors.",
      "- **Suspicious readings** (anomalies): the worst profiles, or the share flagged each year.",
      "- **What data is loaded**, by sea and year.", "",
      "Follow-ups work: after one answer, try *What about salinity?* or *And in 2021?*. Pick a suggestion below, or ask in your own words."].join("\n") };
    case "status": return statusAnswer(base, data);
    case "anomalies": return anomaliesAnswer(i, base, data, refuse);
    default: return statsAnswer(i, base, data, refuse);
  }
}

type Base = { context: Intent; assumed: string[]; suggestions: string[] };

function statusAnswer(base: Base, data: Data): Answer {
  const s = data.status, L = loadedOf(data);
  const years = [...new Set(Object.values(L.years).flat())].sort();
  if (!years.length) return { ...base, evidence: s, text: "No Argo data has been loaded into this site yet." };
  const counts = s.profiles_by_year;
  const cell = (a: Area, y: string) => (counts?.[a]?.[y] !== undefined ? counts[a]![y].toLocaleString("en-US") : L.years[a].includes(y) ? "loaded" : "—");
  const rows = years.map((y) => [y, ...ALL_AREAS.map((a) => cell(a, y))]);
  const evidence = { profiles: s.profiles, first: String(s.first).slice(0, 10), last: String(s.last).slice(0, 10), by_year: Object.fromEntries(years.map((y) => [y, Object.fromEntries(ALL_AREAS.map((a) => [AREA_NAMES[a], counts?.[a]?.[y] ?? null]))])) };
  return { ...base, evidence, text: [
    `This site holds **${s.profiles.toLocaleString("en-US")} profiles** from ${String(s.first).slice(0, 10)} to ${String(s.last).slice(0, 10)}, for ${years[0]}–${years.at(-1)}.`,
    "", grid(["Year", ...ALL_AREAS.map((a) => `${AREA_NAMES[a]} profiles`)], rows), "",
    "Last live ingest: " + (s.last_live_ingest ?? "not run yet") + "."].join("\n") };
}

function statsAnswer(i: Intent, base: Base, data: Data, refuse: (t: string) => Answer): Answer {
  const v = i.variable ?? "temp", depth = i.depth ?? 0, st = i.statistic ?? "mean", dg = DIGITS[v], unit = UNIT[v];
  const L = loadedOf(data);
  const areas = i.areas, years = i.years;
  const label = `${STAT_LABEL[st].toLowerCase()} ${VNAME[v]} at ${depth} dbar`;
  const missingStat = st !== "mean" && !years.some((y) => areas.some((a) => cellOf(data, a, y, v, depth, 1) || MONTHS.some((m) => cellOf(data, a, y, v, depth, m)?.[st] !== undefined)));
  if (missingStat) return refuse(`The ${STAT_LABEL[st].toLowerCase()} value is not in the data loaded so far. Ask for the mean, or wait for the next data refresh.`);
  const nothing = () => refuse(`I have no ${label} for ${areas.map((a) => AREA_NAMES[a]).join(" or ")} ${inSpan(years)}. Loaded years: ${[...new Set(Object.values(L.years).flat())].sort().join(", ") || "none"}.`);
  const unitNote = `(${unit})`;

  if (i.view === "profile") {
    const depths = L.depths;
    const per = areas.map((a) => depths.map((d) => combine(years.flatMap((y) => (i.month ? [cellOf(data, a, y, v, d, i.month)] : MONTHS.map((m) => cellOf(data, a, y, v, d, m)))), st)));
    if (per.every((col) => col.every((c) => c.value === null))) return nothing();
    const when = i.month ? `${MONTH_NAMES[i.month - 1]} ${span(years)}` : span(years);
    const rows = depths.map((d, k) => [`${d}`, ...areas.map((_, j) => num(round(per[j][k].value, dg), dg))]);
    const chart: Chart = { type: "profile", title: `${VNAME[v]} by depth, ${when}`, yLabel: `${VNAME[v]} ${unitNote}`, x: depths.map(String), series: areas.map((a, j) => ({ name: AREA_NAMES[a], values: per[j].map((c) => round(c.value, dg)) })) };
    const evidence = { variable: VNAME[v], statistic: st, unit, period: when, by_depth_dbar: Object.fromEntries(areas.map((a, j) => [AREA_NAMES[a], Object.fromEntries(depths.map((d, k) => [d, round(per[j][k].value, dg)]))])) };
    return { ...base, evidence, chart, text: [`${STAT_LABEL[st]} ${VNAME[v]} by depth in ${sea(areas)}, ${when}. Depth is in dbar.`, "", grid(["Depth (dbar)", ...areas.map((a) => `${AREA_NAMES[a]} ${unitNote}`)], rows)].join("\n") };
  }

  if (i.view === "extreme") {
    const want = i.extreme ?? "max";
    const all = areas.flatMap((a) => years.flatMap((y) => MONTHS.map((m) => ({ a, y, m, c: cellOf(data, a, y, v, depth, m) })))).filter((r) => r.c);
    if (!all.length) return nothing();
    all.sort((p, q) => (want === "max" ? q.c!.mean - p.c!.mean : p.c!.mean - q.c!.mean));
    const top = all.slice(0, 5);
    const word = v === "temp" ? (want === "max" ? "warmest" : "coldest") : want === "max" ? "saltiest" : "freshest";
    const rows = top.map((r, k) => [`${k + 1}`, AREA_NAMES[r.a], MONTH_NAMES[r.m - 1], r.y, `${num(round(r.c!.mean, dg), dg)} ${unit}`, r.c!.n.toLocaleString("en-US")]);
    const evidence = { variable: VNAME[v], depth_dbar: depth, unit, ranking: `${word} monthly means`, top: top.map((r) => ({ area: AREA_NAMES[r.a], month: MONTH_NAMES[r.m - 1], year: r.y, mean: round(r.c!.mean, dg), profiles: r.c!.n })) };
    return { ...base, evidence, text: [`The **${word} months** at ${depth} dbar in ${sea(areas)}, ${span(years)}, by monthly mean ${VNAME[v]}. **${MONTH_NAMES[top[0].m - 1]} ${top[0].y}** in the ${AREA_NAMES[top[0].a]} is the ${word.replace("est", "est")} at ${num(round(top[0].c!.mean, dg), dg)} ${unit}.`, "", grid(["Rank", "Sea", "Month", "Year", "Mean", "Profiles"], rows)].join("\n") };
  }

  if (i.view === "seasonal") {
    const per = areas.map((a) => MONTHS.map((m) => combine(years.map((y) => cellOf(data, a, y, v, depth, m)), st)));
    if (per.every((col) => col.every((c) => c.value === null))) return nothing();
    const rows = MONTHS.map((m, k) => [MONTH_NAMES[m - 1], ...areas.map((_, j) => num(round(per[j][k].value, dg), dg))]);
    const chart: Chart = { type: "line", title: `Seasonal cycle of ${label}, ${span(years)}`, yLabel: `${VNAME[v]} ${unitNote}`, x: SHORT, series: areas.map((a, j) => ({ name: AREA_NAMES[a], values: per[j].map((c) => round(c.value, dg)) })) };
    const evidence = { variable: VNAME[v], statistic: st, depth_dbar: depth, unit, years: span(years), by_month: Object.fromEntries(areas.map((a, j) => [AREA_NAMES[a], Object.fromEntries(MONTHS.map((m, k) => [MONTH_NAMES[m - 1], round(per[j][k].value, dg)]))])) };
    return { ...base, evidence, chart, text: [`Seasonal cycle of ${label} in ${sea(areas)}, combining ${span(years)}. Each month combines all its profiles in those years.`, "", grid(["Month", ...areas.map((a) => `${AREA_NAMES[a]} ${unitNote}`)], rows)].join("\n") };
  }

  if (i.view === "monthly" || (i.view === "compare" && years.length === 1)) {
    const y = years[0];
    const per = areas.map((a) => MONTHS.map((m) => cellOf(data, a, y, v, depth, m)));
    const months = i.month ? [i.month] : MONTHS;
    if (per.every((col) => months.every((m) => !col[m - 1]))) return nothing();
    const val = (j: number, m: number) => round(valueOf(per[j][m - 1], st), dg);
    const head = ["Month", ...areas.map((a) => `${AREA_NAMES[a]} ${unitNote}`), ...(areas.length > 1 ? ["Difference"] : []), "Profiles"];
    const rows = months.map((m) => {
      const vals = areas.map((_, j) => val(j, m));
      const diff = areas.length > 1 && vals[0] !== null && vals[1] !== null ? signed(vals[0] - vals[1], dg) : "—";
      return [MONTH_NAMES[m - 1], ...vals.map((x) => num(x, dg)), ...(areas.length > 1 ? [diff] : []), areas.map((_, j) => per[j][m - 1]?.n.toLocaleString("en-US") ?? "—").join(" / ")];
    });
    const chart: Chart | undefined = months.length > 1 ? { type: "line", title: `${label}, ${y}`, yLabel: `${VNAME[v]} ${unitNote}`, x: SHORT, series: areas.map((a, j) => ({ name: AREA_NAMES[a], values: MONTHS.map((m) => val(j, m)) })) } : undefined;
    const evidence = { variable: VNAME[v], statistic: st, depth_dbar: depth, unit, year: y, by_month: Object.fromEntries(areas.map((a, j) => [AREA_NAMES[a], Object.fromEntries(months.map((m) => [MONTH_NAMES[m - 1], { value: val(j, m), profiles: per[j][m - 1]?.n ?? 0 }]))])) };
    return { ...base, evidence, chart, text: [`${STAT_LABEL[st]} ${VNAME[v]} at ${depth} dbar in ${sea(areas)}, ${i.month ? `${MONTH_NAMES[i.month - 1]} ` : ""}${y}. One quality-controlled value per profile, taken near the depth.`, "", grid(head, rows)].join("\n") };
  }

  // trend and compare over several years: one value per year and area
  const per = areas.map((a) => years.map((y) => combine(MONTHS.filter((m) => !i.month || m === i.month).map((m) => cellOf(data, a, y, v, depth, m)), st)));
  if (per.every((col) => col.every((c) => c.value === null))) return st === "median" ? refuse("A median can only be shown month by month, so I can't give it per year. Try the mean, or name one month and year.") : nothing();
  const dp = (j: number, k: number) => round(per[j][k].value, dg);
  const head = ["Year", ...areas.map((a) => `${AREA_NAMES[a]} ${unitNote}`), ...(areas.length > 1 ? ["Difference"] : areas.length === 1 && years.length > 1 ? ["Change vs first year"] : []), "Profiles"];
  const rows = years.map((y, k) => {
    const vals = areas.map((_, j) => dp(j, k));
    const first = areas.length === 1 ? dp(0, years.findIndex((_, kk) => dp(0, kk) !== null)) : null;
    const extra = areas.length > 1 ? [vals[0] !== null && vals[1] !== null ? signed(vals[0]! - vals[1]!, dg) : "—"]
      : years.length > 1 ? [vals[0] !== null && first !== null ? signed(vals[0] - first, dg) : "—"] : [];
    return [y, ...vals.map((x) => num(x, dg)), ...extra, areas.map((_, j) => per[j][k].n.toLocaleString("en-US")).join(" / ")];
  });
  const chart: Chart | undefined = years.length > 1 ? { type: "line", title: `${label}${i.month ? `, ${MONTH_NAMES[i.month - 1]}` : ""} by year`, yLabel: `${VNAME[v]} ${unitNote}`, x: years, series: areas.map((a, j) => ({ name: AREA_NAMES[a], values: years.map((_, k) => dp(j, k)) })) } : undefined;
  const facts = areas.map((a, j) => {
    const idx = years.map((_, k) => k).filter((k) => dp(j, k) !== null);
    if (idx.length < 2) return null;
    const f = idx[0], l = idx.at(-1)!;
    return { area: AREA_NAMES[a], first_year: years[f], first_value: dp(j, f), last_year: years[l], last_value: dp(j, l), change: round(dp(j, l)! - dp(j, f)!, dg) };
  }).filter(Boolean);
  const evidence = { variable: VNAME[v], statistic: st, depth_dbar: depth, unit, month: i.month ? MONTH_NAMES[i.month - 1] : "all months", by_year: Object.fromEntries(areas.map((a, j) => [AREA_NAMES[a], Object.fromEntries(years.map((y, k) => [y, dp(j, k)]))])), change_first_to_last: facts };
  const summary = facts.map((f) => f && `In the ${f.area}, ${VNAME[v]} went from **${num(f.first_value, dg)} ${unit}** in ${f.first_year} to **${num(f.last_value, dg)} ${unit}** in ${f.last_year} (${signed(f.change as number, dg)} ${unit}).`);
  return { ...base, evidence, chart, text: [`${STAT_LABEL[st]} ${VNAME[v]} at ${depth} dbar in ${sea(areas)}, ${span(years)}. Each year combines its months, weighted by the number of profiles.`, ...(summary.length ? ["", ...summary.map((s) => s!)] : []), "", grid(head, rows)].join("\n") };
}

function anomaliesAnswer(i: Intent, base: Base, data: Data, refuse: (t: string) => Answer): Answer {
  const dets = i.detector === "both" ? (["rule", "forest"] as const) : ([i.detector ?? "rule"] as const);
  const get = (a: Area, y: string, d: "rule" | "forest"): AnomalyResult | undefined => data.anomalies[a]?.[y]?.[d];
  const combos = i.areas.flatMap((a) => i.years.flatMap((y) => dets.map((d) => ({ a, y, d, r: get(a, y, d) })))).filter((c) => c.r);
  if (!combos.length) return refuse(`The ${dets.join(" or ")} detector has no results for ${sea(i.areas)} ${inSpan(i.years)}. The forest model only appears once the data workflow has trained it.`);
  if (i.areas.length === 1 && i.years.length === 1 && dets.length === 1) {
    const { a, y, d, r } = combos[0];
    if (!r!.anomalies.length) return { ...base, evidence: r, text: `No readings were flagged in the ${AREA_NAMES[a]} in ${y} by the ${d} detector. ${CAVEAT}` };
    const top = r!.anomalies.slice(0, 10);
    const rows = top.map((x) => [x.profile_id, x.time.slice(0, 10), num(x.pres, 1), num(x.temp), num(x.psal), x.flagged_levels.toLocaleString("en-US"), num(x.score, 2)]);
    const evidence = { area: AREA_NAMES[a], year: y, detector: d, flagged_profiles: r!.flagged_profiles, total_profiles: r!.total_profiles, anomalies: top };
    return { ...base, evidence, text: [`The ${d} detector flagged readings in **${r!.flagged_profiles.toLocaleString("en-US")} of ${r!.total_profiles.toLocaleString("en-US")} profiles** in the ${AREA_NAMES[a]} in ${y}. Worst reading of the top profiles. ${CAVEAT}`, "",
      grid(["Profile", "Date", "Pressure (dbar)", "Temperature (°C)", "Salinity (PSU)", "Flagged levels", "Score"], rows)].join("\n") };
  }
  const share = (r: AnomalyResult) => (r.total_profiles ? round((100 * r.flagged_profiles) / r.total_profiles, 1) : null);
  const rows = combos.map(({ a, y, d, r }) => [AREA_NAMES[a], y, d, r!.flagged_profiles.toLocaleString("en-US"), r!.total_profiles.toLocaleString("en-US"), `${num(share(r!), 1)}%`, r!.anomalies[0] ? `${r!.anomalies[0].profile_id} (${num(r!.anomalies[0].score, 2)})` : "—"]);
  const names = [...new Set(combos.map((c) => `${AREA_NAMES[c.a]}${dets.length > 1 ? ` · ${c.d}` : ""}`))];
  const yrs = [...new Set(combos.map((c) => c.y))].sort();
  const series = names.map((n) => ({ name: n, values: yrs.map((y) => { const c = combos.find((k) => k.y === y && `${AREA_NAMES[k.a]}${dets.length > 1 ? ` · ${k.d}` : ""}` === n); return c ? share(c.r!) : null; }) }));
  const chart: Chart | undefined = yrs.length > 1 ? { type: "line", title: "Share of profiles flagged, by year", yLabel: "profiles flagged (%)", x: yrs, series } : undefined;
  const evidence = { detector: dets.join(" and "), rows: combos.map(({ a, y, d, r }) => ({ area: AREA_NAMES[a], year: y, detector: d, flagged_profiles: r!.flagged_profiles, total_profiles: r!.total_profiles, share_percent: share(r!), top_profile: r!.anomalies[0]?.profile_id ?? null, top_score: r!.anomalies[0] ? round(r!.anomalies[0].score, 2) : null })) };
  return { ...base, evidence, chart, text: [`Share of profiles with flagged readings in ${sea(i.areas)}, ${span(i.years)}. ${CAVEAT}`, "", grid(["Sea", "Year", "Detector", "Flagged", "Profiles", "Share", "Worst profile (score)"], rows)].join("\n") };
}
