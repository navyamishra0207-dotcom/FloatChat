# FloatChat engine

The Python query engine and Gemini explanations. It has no screen of its own.

    python -m venv venv && venv/bin/pip install -r requirements.txt
    venv/bin/python run.py -m unittest test_argo_connector test_audit test_llm

Set `GEMINI_API_KEY` in a private `.env` file. Set `ARGO_API_URL` and `ARGO_API_TOKEN` to answer anomaly
questions through `floatchat-ml`. Most calculations need the prepared `Data/` folder, which is not in the
repository. See `docs/ADJUSTED.md` and `docs/ARGO_QC.md`.
