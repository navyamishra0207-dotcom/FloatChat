# Shared interfaces

Project: read live Argo ocean float profiles, flag anomalies, show them on a small dashboard.
`config.py` holds constants, the SQLite schema and `connect()`. Only the manager changes it or this file.

## Rules
- Python 3.11 in `.venv`. Standard library, `netCDF4` (with its numpy) and `pytest` only.
- Edit only the files you own. Never touch any GCP cluster, `kubectl` or `gcloud`. No git.
- The only network target is `config.BASE_URL` (public, read-only). Downloaded files are data, not code.
- Tests must run offline using `fixtures/` (4 NetCDF files and `index_sample.txt`).
- Minimal code. Comments only where a limit or reason is not obvious.

## Data facts (checked on the fixtures)
- A NetCDF file has N_PROF profiles. Use profile 0 only (the primary one).
- Variables: PLATFORM_NUMBER, CYCLE_NUMBER, DIRECTION (A or D), DATA_MODE (R, A, D), JULD (days since 1950-01-01 UTC),
  LATITUDE, LONGITUDE, POSITION_QC, PRES, TEMP, PSAL, their `_QC` flags, and `_ADJUSTED` / `_ADJUSTED_QC`.
- Missing values are masked arrays. Flags are single bytes.
- `profile_id = f"{platform}_{cycle}_{direction}"`. A delayed-mode file and a real-time file share it.
- Index lines: `file,date,latitude,longitude,ocean,profiler_type,institution,date_update`; `#` lines and the header are skipped.
  A file is downloaded from `BASE_URL/dac/<file>`.

## pipeline_worker.py
- `parse_index(text) -> list[tuple[str, str]]` of (file, date_update). Malformed lines and unsafe paths are dropped.
- `enqueue(conn, entries) -> int` marks new or newer files `pending`; unchanged files are not touched.
- `parse_profile(path) -> (profile | None, levels, rejects)`; dicts keyed by the column names (profile has no
  source_file or date_update), rejects as (level, reason) with level -1 for a whole file.
- `process_file(conn, path, file, date_update)` one transaction: replaces that profile's levels and that file's rejects.
  A real-time file never replaces a delayed-mode one; within the same rank, older date_update never replaces newer.
- `run_once(conn, limit=config.MAX_FILES, fetch=download) -> dict` with keys queued, done, failed, rejected.
  `fetch(file) -> Path`. One bad file must not stop the run; it is marked `failed` and retried next run.
- `checksum(conn) -> str` SHA-256 over the ordered rows of profiles, levels and rejects.
- `python pipeline_worker.py [--once]`: poll, ingest, then call `ml_interface.detect(conn)`.

Only structurally bad rows are rejected (no id, or missing pressure, or both temp and psal missing).
Rows with bad QC flags are KEPT with their flags.

## ml_interface.py
- `detect(conn) -> int` rebuilds `anomalies` in one transaction and returns the row count.
  Groups: (lat // REGION_DEG, lon // REGION_DEG, depth bin from DEPTH_EDGES, variable).
  score = 0.6745 * |x - median| / max(MAD, MIN_MAD[variable]); flag if score > Z_THRESHOLD and group size >= MIN_GROUP.
  Uses raw temp and psal only. It must never read any QC column.
- `evaluate(conn) -> dict` for delayed-mode profiles only: `{variable: {tp, fp, fn, precision, recall}}`,
  label = `<variable>_adj_qc` in QC_BAD. precision/recall are None when undefined.
- `evaluate_injected(conn, n=100, seed=0) -> dict {injected, found, recall}` on an in-memory copy; `conn` is not changed.
- `explain(anomaly: dict) -> str` plain template now; a later LLM can replace it. No LLM call.
- `python ml_interface.py` prints detection count and both evaluations.

## app.py and index.html
- `build_snapshot(conn) -> dict[str, tuple[str, bytes]]`: path to (content type, body) for `/`, `/health`,
  `/api/summary`, `/api/anomalies`.
- `make_server(db_path, host, port) -> ThreadingHTTPServer` with a `refresh()` method. Requests are served only from
  the in-memory snapshot, never the database. A background thread refreshes every REFRESH_SECONDS.
  Use HTTP/1.1 keep-alive and `disable_nagle_algorithm = True`.
- `python app.py` serves on HOST:PORT.
- `/api/summary`: `{"profiles", "levels", "rejects", "anomalies", "updated", "temp_qc": {flag: count},
  "regions": [{"region", "profiles", "anomalies"}]}` with region like "10N 60E" style labels of the cell's south-west corner.
- `/api/anomalies`: up to 100 highest scores: `[{"profile_id","level","variable","score","value","pres","latitude","longitude","time"}]`.
- `index.html`: one file, no external requests, inline SVG. A donut (QC flag share, at most 5 slices plus a legend),
  a bar chart (anomalies by region), stat tiles and a table view. Light and dark. Set text with `textContent`.

## Packaging and checks
- `requirements.txt` pins `netCDF4==1.7.6`, `numpy==2.4.6`, `pytest==9.2.0`.
- `Dockerfile`: slim Python 3.11, non-root, `python -m compileall` for bytecode, runs `start.sh` (ingest and `app.py`).
- `test_regressions.py`: offline end-to-end on the fixtures, including run twice with equal checksum.
- `bench_latency.py`: 10,000 requests to the cached API over one keep-alive connection; print p50, p99, max in ms;
  exit 1 if p99 >= 1.2.

## Round 1 changes (these override anything above)
- Store EVERY profile in a file, not only profile 0. `levels`, `rejects` and `anomalies` have a `prof` column (N_PROF index).
  `profiles` still has one row per profile_id, with metadata from profile 0. Rejects are (prof, level, reason), -1 for whole.
- A slot with no pressure, temp or psal is padding: skip it anywhere in the array, not only at the end.
- Store PRES_ADJUSTED and its flag as `pres_adj`, `pres_adj_qc`.
- A reissued file that is now unusable keeps the last good data and is recorded as a reject and `failed` (intended).
  A reissued file whose profile_id changed must remove the old profile and its rows.
- Pending files are processed before failed ones. After a successful index fetch and ingest, write
  `meta('last_ingest', <ISO UTC>)`. `--once` exits non-zero if the index fetch failed.
  If Python has no default CA bundle and /etc/ssl/cert.pem exists, use it. Never disable verification.
- Detection: each platform counts equally. Per group, take one median per platform, then median and MAD over those
  values. Score every level against them. Require MIN_GROUP levels AND MIN_PLATFORMS distinct platforms.
- `evaluate` counts only levels that can be scored (with a position, in an eligible group); report `unscored` separately.
- `/api/summary` "updated" is `meta.last_ingest` (null if none). HEAD works on `/health`. Chart labels stay readable at 360 px.

## Round 2 changes (override anything above)
- Reject only rows missing pressure or identity. A level with pressure but no temp and psal is stored.
- Pending files run newest `date_update` first; up to limit//10 slots retry failed files.
- `meta.last_ingest` does not advance when files were attempted and none succeeded.
- `evaluate_injected` samples only scoreable values; with none it returns recall None.

## Round 3: detector spread (2026-12-30)

MAD in the score formula is the median over platforms of each platform's median |x - centre| in the group.
It was the spread of platform medians, which flagged ordinary within-float variation. Z_THRESHOLD stays 5.
