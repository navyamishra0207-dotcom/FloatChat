export type Area = "arabian_sea" | "bay_of_bengal";
export type Variable = "temp" | "psal";
export type Statistic = "mean" | "min" | "max" | "median";

export type Anomaly = {
  profile_id: string; prof: number; level: number; variable: string; score: number;
  pres: number | null; temp: number | null; psal: number | null;
  latitude: number; longitude: number; time: string; flagged_levels: number;
};
export type AnomalyResult = { detector: string; anomalies: Anomaly[]; flagged_profiles: number; total_profiles: number };
// min, max and median are missing in data exported before they were added.
export type Cell = { mean: number; n: number; min?: number; max?: number; median?: number };
export type Stats = Partial<Record<Area, Record<string, Partial<Record<Variable, Record<string, Record<string, Cell>>>>>>>;
export type Status = {
  profiles: number; first: string | null; last: string | null;
  loaded: Record<string, { matched: number; done: number; failed: number }>;
  last_live_ingest: string | null;
  profiles_by_year?: Partial<Record<Area, Record<string, number>>>;
};
export type Data = {
  status: Status;
  anomalies: Partial<Record<Area, Record<string, Partial<Record<"rule" | "forest", AnomalyResult>>>>>;
  stats: Stats & { _depths_dbar?: number[] };
};

export type Topic = "stats" | "anomalies" | "status" | "help";
export type View = "monthly" | "trend" | "seasonal" | "profile" | "compare" | "extreme";
/** What a question means once it is understood. Also sent back by the page as context for follow-ups. */
export type Intent = {
  topic: Topic;
  areas: Area[];
  years: string[];
  variable?: Variable;
  depth?: number;
  month?: number | null;
  statistic?: Statistic;
  view?: View;
  extreme?: "max" | "min";
  detector?: "rule" | "forest" | "both";
};

export type Chart = {
  type: "line" | "profile"; // profile: value on x, depth down the y axis
  title: string;
  yLabel: string;
  x: string[]; // category labels (months, years) or depths for a profile
  series: { name: string; values: (number | null)[] }[];
};
export type Answer = {
  text: string; evidence: unknown | null; refused?: boolean; chart?: Chart;
  suggestions: string[]; context?: Intent; assumed?: string[];
};
