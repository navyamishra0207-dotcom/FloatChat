# Argo anomaly project

## Goal
Read live Argo ocean float profiles, flag anomalies and show them on a small dashboard.
Shared interfaces are in `CONTRACT.md`; constants and the SQLite schema are in `config.py`.

## Data source and facts
- Public, read-only: `https://data-argo.ifremer.fr`, index `ar_index_this_week_prof.txt`; files under `/dac/<file>`.
- A NetCDF file can hold several profiles (N_PROF); every one is stored. `profiles` has one row per `profile_id`,
  with metadata from profile 0; levels, rejects and anomalies carry the profile index `prof`.
- Variables: platform, cycle, direction, data mode (R, A, D), time (days since 1950-01-01 UTC), position,
  pressure, temperature, salinity, their QC flags and adjusted values (including adjusted pressure).
- Missing values are masked arrays. `profile_id` is `platform_cycle_direction`, shared by real-time and delayed-mode files.
- Offline fixtures: 4 NetCDF files and `index_sample.txt` in `fixtures/`.

## Assumptions
- Only rows missing identity or pressure are rejected. A level with pressure but no temperature or salinity is stored.
  Rows with bad QC flags are kept with their flags.
  Empty padding slots (no pressure, temperature or salinity) are skipped, not rejected.
- A real-time file never replaces a delayed-mode one, and older data never replaces newer of the same rank.
- A reissued file that is unusable keeps the last good data, is recorded as a reject and marked `failed`.
- Pending files run newest `date_update` first; up to a tenth of the per-run limit retries failed files.
  `meta.last_ingest` does not advance when files were attempted and none succeeded.
  A reissued file with a new `profile_id` removes the old profile and its rows.
- Anomaly baseline: median/MAD score per 10-degree region, depth bin and variable, on raw values, ignoring QC flags.
  Each platform counts equally: median and MAD are taken over one median per platform.
- QC flags 3 and 4 on delayed-mode adjusted values serve as evaluation labels. Only scorable levels are counted;
  the rest are reported as `unscored`.
  The injected-anomaly check samples only scorable values; with none, its recall is None.

## Limits
- Anomaly detection has not been shown to find QC-bad data. No delayed-mode accuracy figure exists yet.
- At most `ARGO_MAX_FILES` (default 200) files per run, so the database is a sample, not the whole archive.
- Anomalies need at least 5 different floats (and 30 levels) in the same 10-degree cell and depth bin,
  so a small or one-week load may show none.
- The baseline is statistical, not a trained model. `explain()` is a text template; no LLM is called.
- The dashboard serves an in-memory snapshot refreshed every 30 seconds, so it can lag the database.
- Targets such as cached API p99 under 1.2 ms (`bench_latency.py`) are goals until measured.

## How to run
Python 3.11.

```sh
python3.11 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python pipeline_worker.py --once   # ingest and detect (needs network)
python ml_interface.py             # detection count and evaluations
python app.py                      # http://127.0.0.1:8000
python -m pytest                   # offline tests
python bench_latency.py
docker build -t argo-ml . && docker run -p 8000:8000 -v argo-data:/data argo-ml
```

Settings (environment): `ARGO_DATA_DIR`, `ARGO_MAX_FILES`, `ARGO_POLL_SECONDS`, `ARGO_HOST`, `ARGO_PORT`.
The container runs `start.sh`, which starts both the worker (`pipeline_worker.py`) and the dashboard (`app.py`);
if either exits, the other is stopped. Data is kept in `/data`.

On macOS python.org builds, if downloads fail certificate verification, set `SSL_CERT_FILE=/etc/ssl/cert.pem`.
Never disable verification.

## Connector for an AI portal
The portal's AI calls these tools: `query_stats`, `find_anomalies`, `data_status`, `search_literature`.

- MCP on the same machine: run `.venv/bin/python mcp_server.py` (stdio).
- MCP over HTTP: `ARGO_API_TOKEN=... python mcp_server.py --http` serves `/mcp` on port 8002.
- Plain HTTP: `ARGO_API_TOKEN=... python api.py` serves `POST /tools/<name>` on port 8001, described at `/openapi.json`.
- Send `Authorization: Bearer <token>`. Both listen on 127.0.0.1 unless `ARGO_HOST` is set, with no TLS,
  so put a TLS proxy in front before exposing them.

A question is answered only for an area and year that was loaded: `python backfill.py arabian_sea 2022`.
Areas are rectangles in `config.AREAS`. Statistics take one quality-flagged-good value per profile.

## Model, papers and tracking
- `python model.py` trains the Isolation Forest, compares it with the rule on held-out floats and logs to MLflow.
- Put txt, md or pdf files in `papers/`, then `python literature.py`. The first run downloads the embedding model.
- `python evaluate_queries.py` checks 30 answers against the source files.
- MLflow runs: `mlflow ui --backend-store-uri sqlite:///data/mlflow.db`.
- DVC is set up without git, so it records current data hashes but keeps no history until the folder is a git repository.
