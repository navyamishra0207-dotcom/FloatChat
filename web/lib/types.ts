export type Anomaly = {
  profile_id: string; prof: number; level: number; variable: string; score: number;
  pres: number | null; temp: number | null; psal: number | null;
  latitude: number; longitude: number; time: string; flagged_levels: number;
};
export type AnomalyResult = { detector: string; anomalies: Anomaly[]; flagged_profiles: number; total_profiles: number };
export type MonthStat = { mean: number; n: number };
export type Stats = Record<string, Record<string, Record<string, Record<string, Record<string, MonthStat>>>>>;
export type Status = {
  profiles: number; first: string | null; last: string | null;
  loaded: Record<string, { matched: number; done: number; failed: number }>;
  last_live_ingest: string | null;
};
export type Data = {
  status: Status;
  anomalies: Record<string, Record<string, Partial<Record<"rule" | "forest", AnomalyResult>>>>;
  stats: Record<string, unknown>;
};
export type Answer = { text: string; evidence: unknown | null; refused?: boolean; narrated?: boolean };
