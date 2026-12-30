import anomalies from "../data/anomalies.json";
import stats from "../data/stats.json";
import status from "../data/status.json";
import type { Data } from "./types";

// Static imports so the files are bundled with the server route. Refreshed by .github/workflows/data.yml.
export const data = { status, anomalies, stats } as unknown as Data;
