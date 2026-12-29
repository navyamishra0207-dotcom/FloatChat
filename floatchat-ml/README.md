# FloatChat ML

Live Argo ingest, anomaly detection and the tool API. The language model lives in `../floatchat-llm`;
this folder only evaluates data and returns figures.

## Run

Python 3.11, from this folder:

    python3.11 -m venv .venv
    .venv/bin/pip install -r requirements.txt
    .venv/bin/python backfill.py arabian_sea 2022   # download one area and year
    .venv/bin/python ml_interface.py                # flag suspicious readings
    ARGO_API_TOKEN=<secret> .venv/bin/python api.py # tool API on port 8001

Then set `ARGO_API_URL=http://127.0.0.1:8001` and the same `ARGO_API_TOKEN` in FloatChat's `.env`.

Tests: `.venv/bin/pytest -q`. Details are in `argo_ml_context.md` and `CONTRACT.md`.

## Known limits

The rule detector works for salinity; it catches almost none of the bad temperature readings.
