# FloatChat V8 operating guide

## Run locally

Use the existing Python environment with the private Gemini configuration. Run from the project directory.

    .\venv\Scripts\python.exe -m streamlit run app.py

Use adjusted Argo mode with local checks enabled. The baseline remains 2019–2025. Dates in the historical release start in 2005. For the separate BGC extract, request 2026 explicitly. Neither the prepared data nor the reviewed notes train model weights.

## Questions to try in a fresh chat

1. Compare oxygen in both seas at 300 m in 2021
2. And at 150 m?
3. Use equal weight per profile
4. Restrict to shared months
5. Plot this

The sampling expander shows the retained levels, float and profile counts, largest share, shared-month mean, quality metadata and a geographic scatter plot. A shared month is a specific calendar month and year. Equal weighting per profile first averages the retained levels in that profile. All means describe the observed samples. None automatically represents a basin-wide spatial average. See [official Argo guidance](https://argo.ucsd.edu/data/how-to-use-argo-files/).

For a second demo, ask for the shallowest 18 degree isotherm in the Arabian Sea in 2020, then use the deepest crossing instead. Only exact hits and adjacent retained temperature levels that bracket the target are used. No interpolation across an excluded level or a gap over 25 m. The 25 m cap is a configurable local policy, not an Argo standard. Existing inverse temperature searches use a tolerance unless isotherm crossing is requested. Depth is derived with [TEOS-10](https://www.teos-10.org/pubs/gsw/v3_04/html/gsw_z_from_p.html).

## Release data

The snapshot in Data/v8_inventory comes from the [Argo GDAC](https://doi.org/10.17882/42182). Its manifest records the index date, access time, URLs, SHA-256 digests and measured coverage. It is a regional extract, not an assigned global snapshot DOI. The public index identifies candidate instruments. Only adjusted measurements with good QC are eligible. A missing value does not establish zero concentration. The separate product supports single-year BGC requests, not a continuous 2025–2026 series or 2026 core and NOAA products. Do not silently pool the releases. Negative or absent reported errors are shown as metadata issues and never used to form confidence bounds.

The following tools reuse the frozen index and source files. Run in a separate working copy for a new snapshot. The second command verifies cached downloads, resumes missing files and rebuilds the separate 2026 extract. Keep the original archive and releases unchanged.

    .\venv\Scripts\python.exe run.py v8_inventory.py
    .\venv\Scripts\python.exe run.py v8_bgc.py

## Retrieval and evidence

The parallel window database stores bounded embeddings, character spans, parent row IDs and checksums. Search maps the best matching window back to its original parent. The full indexed text and the original lexical retrieval remain available. The method notes in knowledge_base/v8_methods.json are labelled paraphrases with source URLs. Their inclusion does not mean the entire underlying work was retrieved. References expose the selected text for review. A source check verifies provenance and cannot certify the scientific entailment of every clause.

    .\venv\Scripts\python.exe run.py v8_index.py
    .\venv\Scripts\python.exe run.py v8_retrieval.py

To force the original index, set $env:FLOATCHAT_WINDOWS='0' in PowerShell before starting Streamlit. Set it to '1' to test the alternative. Restart after changing modes. Missing, incomplete or stale window indexes fall back to V7. Existing matching parents are checkpointed. Keep the original knowledge_index/search.db for either mode.

## QA and recovery

    .\venv\Scripts\python.exe run.py -m unittest discover -s tests
    .\venv\Scripts\python.exe run.py v8_audit.py
    .\venv\Scripts\python.exe run.py v7_eval.py --v8
    .\venv\Scripts\python.exe run.py v8_ui.py
    .\venv\Scripts\python.exe run.py v7_ui.py
    .\venv\Scripts\python.exe run.py v8_run.py repeat
    .\venv\Scripts\python.exe run.py v8_values.py repeat

The last two commands create a new offline run called repeat and independently recompute its numerical groups. For a new run, pick an unused name. For the staged Gemini evaluations use the following commands. Repeating the identical selection restores earlier turns and skips completed questions. No key belongs on the command line.

    .\venv\Scripts\python.exe run.py v8_run.py live --live --science
    .\venv\Scripts\python.exe run.py v8_run.py theory --live --theory
    .\venv\Scripts\python.exe run.py v8_run.py mixed --live --mixed
    .\venv\Scripts\python.exe run.py v8_run.py focus --live --focus
    .\venv\Scripts\python.exe run.py v8_run.py verified --live --focus
    .\venv\Scripts\python.exe run.py v8_report.py

When a provider or daily quota pause occurs, keep the SQLite ledger and JSONL files. Wait for availability and resume the same command. No additional key or external model is needed. The local limiter admits at most 12 attempts per rolling minute including retries. It cannot coordinate unrelated applications using the same cloud project. See the [quota settings and recovery guide](V7_OPERATIONS.md).

To roll back, restore archive/pre_v8.zip into a separate working copy paired with the original data, models and index. The archive is a pre-edit source snapshot. It excludes credentials, the virtual environment and measurement archives.
