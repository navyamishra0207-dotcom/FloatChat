# FloatChat v6 operations

This is a local Streamlit application on Windows. Start in the project root with the prepared environment and the existing private configuration.

    .\venv\Scripts\python.exe -m streamlit run app.py

## Reproducing the verification

Use run.py so that the source, script and test folders are on the import path. No provider is needed for these checks. The full integrity check rereads all recorded local assets. The regression suite also runs Streamlit scenarios. Some older test utilities write their own reports.

    .\venv\Scripts\python.exe run.py v6_health.py --deep
    .\venv\Scripts\python.exe run.py -m unittest discover -s tests
    .\venv\Scripts\python.exe run.py v6_sources_check.py
    .\venv\Scripts\python.exe run.py v6_history_check.py
    .\venv\Scripts\python.exe run.py verify_measurement_language.py
    .\venv\Scripts\python.exe run.py verify_adjusted.py
    .\venv\Scripts\python.exe run.py v6_ui.py
    .\venv\Scripts\python.exe run.py v6_eval.py --fresh

The evaluator saves one complete turn per line. The offline run uses direct calculations and reference notes. It measures question routing, cited evidence membership, year/region/statistic selection, numerical agreement and safe refusals. The 500 cases include repeated topics in different forms. Topic anchors and excerpt matches cannot establish semantic correctness. Treat results used during development as regression checks. Use a separate, blind set with scientist review for an independent accuracy estimate.

## Gemini operations and recovery

Only the configured Gemini client is used. The embedding model runs locally. Keep .env on this machine. Each Streamlit session has a bounded in-memory cache. A process-shared FIFO SQLite queue in Data/runtime reserves a slot before each SDK attempt. Keep this directory on a local disk, outside cross-device synchronization for deployment. Two machines with copies of the database cannot enforce a shared limit. Do not erase a quota ledger to retry sooner.

The application allows at most 12 starts in 60 seconds, with 5.05 seconds between admissions. The SDK makes one attempt per admission. The wrapper allows three attempts in total, with exponential backoff and server delay hints. Unclassified quota failures stop the affected request. A daily exhaustion signal pauses further requests until the Pacific reset. Attempts, approximate input budgets and reported total usage are stored without prompt bodies or keys. Byte-based input reservations include the request configuration and a safety margin. They can reject long prompts early.

Set GEMINI_RPD and GEMINI_TPM to conservative values within the actual project allocation. GEMINI_RPD defaults to 0, which means rely on provider daily signals. GEMINI_TPM defaults to 200000, GEMINI_MAX_INPUT_BUDGET to 95000 and GEMINI_QUEUE_SECONDS to 120. These are local settings, not inferred Gemini entitlements. Other programs using the same key can consume quota outside this queue. Check [Gemini limits](https://ai.google.dev/gemini-api/docs/rate-limits).

    .\venv\Scripts\python.exe run.py v6_eval.py --smoke --live
    .\venv\Scripts\python.exe run.py v6_eval.py --challenge --live

Run the same command to continue after quota reset. Exit 2 indicates an incomplete run. Exit 1 indicates a failed check. Use --fresh for a new evaluation only. It preserves the prior report under a timestamped name. Omitting both --smoke and --challenge with --live schedules all 500, which can use substantial quota. Keep the same sources and code for a resumed evaluation. Use --fresh if either has changed.

## Refresh and rollback

Stop Streamlit before replacing datasets or indexes. Work in a separate release directory. Preserve .env and runtime state privately. The pre-v6 checkpoint in archive contains code and the earlier library, without original observations, credentials, large model assets or the virtual environment. Restore it into an empty directory and reattach original data, models and private configuration.

The historical file list derives from the installed GDAC index snapshots. Use the original cached core and synthetic profiles where available. The build only admits historical records between 2005 and 2018. The newer baseline is preserved separately. Use a new staging directory if extraction rules change, because historical parts are cached by source digest.

    .\venv\Scripts\python.exe run.py v6_history.py inventory
    .\venv\Scripts\python.exe run.py v6_sources.py history
    .\venv\Scripts\python.exe run.py v6_sources.py environment
    .\venv\Scripts\python.exe run.py v6_history.py
    .\venv\Scripts\python.exe run.py build_environment.py
    .\venv\Scripts\python.exe run.py adjusted_inventory.py --extended
    .\venv\Scripts\python.exe run.py build_knowledge_base.py
    .\venv\Scripts\python.exe run.py v6_manifest.py
    .\venv\Scripts\python.exe run.py v6_health.py --deep

Optional paper discovery uses v6_library.py catalog followed by v6_library.py download. Review new titles, author credits, licenses and retraction status before publication. Sources with failed downloads or unmatched DOI are omitted. Leave existing search metadata and the rejected list available for audit. Rebuild the index and manifest after adding reviewed text or PDF files. Source hashes detect local changes after acquisition. They do not establish publisher signatures or grant redistribution rights.

## Scientific scope

The Arabian Sea box uses 50°E to below 78°E and 5–25°N. The Bay of Bengal box uses 78–96°E and 5–23°N. These are operational boundaries. Dates use UTC. No dates means 2019–2025. Explicit earlier dates access the extension. Legacy INCOIS modes retain their original limits.

Adjusted Argo uses A/D values and good flags on position, time, pressure and requested input fields. Optional local screening handles selected extremes and spikes. It can exclude genuine freshwater or unusual events. It cannot catch all artifacts. Levels are weighted equally. A comparison does not establish causation. Depth uses TEOS-10 with latitude. The source pressure ceiling of 2000 dbar limits which depths can be observed. A target interval matches measurements without vertical interpolation.

Monthly ERSST and daily OISST are separate products. The gridded atmospheric calculations use cosine latitude weights and an approximate ocean mask from the closest 2005 OISST cell. Coastal land influence remains possible. Monthly wind magnitude is calculated from monthly mean eastward and northward components within each cell before spatial averaging. It can underestimate the time mean of instantaneous speeds. Rain is a daily rate. Latent and sensible heat flux are separate native fields, not a complete heat budget. Time averages give equal weight to each daily or monthly estimate. Float bootstrap intervals do not quantify gridded product errors.

