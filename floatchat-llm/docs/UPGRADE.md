# FloatChat | Assistant upgrade

Launch with the existing project environment from PowerShell.

    .\venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8528

Keep GEMINI_API_KEY and GEMINI_MODEL in the private .env file. Gemini is the only generative service. Scientific literature and measurements are processed locally with MiniLM, BM25, DuckDB, pandas, SciPy and GSW. Open requests send their text, recent context and selected excerpts to Gemini. Numeric summaries and reviewed plans may appear in that context. Do not enter secrets. The user interface still checks for the key at startup.

## How to use it

Choose Adjusted Argo. The original snapshot retains the previous engine. Ask for a property, scope, units and years where relevant. Try these questions in sequence.

1. What was the median oxygen saturation at 120 dbar in the Arabian Sea in 2024?
2. Now the other sea, please.
3. At 180 dbar instead?
4. Show yearly mean NOAA sea surface temperature in both seas.
5. During the warmest year by mean temperature at 80 dbar in the Arabian Sea, what was mean dissolved oxygen at that pressure?

Answer settings control the default surface layer and whether additional sample counts are shown. Explicit depth intervals take priority. The app retains six turns locally and can pass five prior turns to the open planner. New chat clears active context. Use Clear session cache to forget stored responses. Local calculation caching is revision-aware and limited to 64 plans. Similar wording that resolves to an identical validated plan reuses the computation. Broad embedding similarity alone never authorizes using a different stored result.

### Reviewed feedback

Use saved corrections is off by default. Enable it only on a trusted local installation. Under Review answer you can record a failure, inspect a plan, adjust its fields or approve it. A new chat uses the approved plan on a matching standalone question. Similar examples can be found with MiniLM. Corrections store the question, notes and optional plan in Data/feedback.sqlite on this computer. They persist across restarts and are shared by local users of the installation. Forget removes a record. Only approve questions with complete standalone scope. A corrected plan recomputes values against the current files and QC selection. This does not fine-tune Gemini. The feedback database is excluded from Git.

### Limits and verification

The app accepts validated plans with at most six tasks. A ranked year can feed a later calculation. Annual series support signed differences, percent change, ordinary least squares slopes, anomalies about the mean of available annual estimates, and approximate Student t intervals across years. The latter treat the annual estimates as independent. Short, incomplete, autocorrelated or unevenly sampled records limit inference. Celsius and pH percentage changes are rejected. Correlation does not establish causation. Time-series groups can be missing. Counts, dates, bounds, quantile ordering, source excerpts and citation IDs receive local checks. An answer can still miss intent, especially with ambiguous units, hypothetical questions and unsupported operations.

The app spaces Gemini attempts by at least 5.05 seconds using a shared SQLite clock. This covers planners, research, simplification and retries across processes in this workspace. It cannot count unrelated applications using the same API key. Research can take several calls, especially when evidence is insufficient. The rate limiter does not remove daily quota limits.

## Data additions

[Argo notes](../docs/ADJUSTED.md) describe the earlier core and synthetic records. The adjusted mode has 19 selectable fields including measurements, depth, computed diagnostics and the separate NOAA product. The period is January 2019 through December 2025. The original boxes are geographic approximations.

- [NOAA ERSSTv5](https://psl.noaa.gov/data/gridded/data.noaa.ersst.v5.html) adds 14,700 regional ocean cell-months. A monthly regional estimate uses the cosine of grid latitude for area weighting. Statistics weight the monthly estimates equally. This 2° monthly reconstruction is separate from Argo near-surface samples. Do not use it to detect daily heatwaves. Winds, rainfall, currents and forecasts are outside the measurement catalog.
- [TEOS-10](https://www.teos-10.org/) supplies Absolute Salinity, Conservative Temperature and potential density anomaly referenced to the surface. Oxygen saturation is measured oxygen divided by [equilibrium concentration](https://www.teos-10.org/pubs/gsw/v3_04/html/gsw_O2sol.html), expressed as a percentage. Apparent oxygen utilization is equilibrium minus measured oxygen. These use paired synthetic levels.
- Mixed layer depth estimates use the first 0.03 kg/m³ density anomaly increase relative to 10 m with linear interpolation, following the [threshold approach](https://doi.org/10.1029/2004JC002378). Profiles must bracket 10 m and reach 100 m. The reference gap cannot exceed 15 m and gaps along the crossing search cannot exceed 25 m. Searches stop at 300 m.
- Thermocline, halocline and pycnocline estimates select the midpoint of the strongest cooling, absolute salinity gradient and positive density gradient, respectively. The allowed midpoint range is 10–300 m and sample spacing is 1–25 m. These are resolution-sensitive descriptors. Different scientific definitions can yield other layer depths.
- Upper 100 m heat content is a trapezoidal integral of Conservative Temperature relative to 0 °C with reference density 1025 kg/m³ and heat capacity 3991.868 J/(kg K). It extends the shallowest value to the surface only when it lies within 5 m, and rejects gaps larger than 20 m. The result is in GJ/m². It is not a full-column energy inventory.

The library contains 49 documents and 2,887 passages, including linked paraphrased reference notes. Some original articles were inaccessible to the downloader. Summary evidence is identified in the UI. Citations should be checked in the linked original for research use.

### Rebuild

After rebuilding the original adjusted data, run the following in the same environment. The current workspace already contains the prepared files. Download commands require network access. Local notes and source registries should be preserved with the library.

    python -m pip install scipy
    python run.py build_science.py
    python run.py fetch_sst.py
    python run.py build_knowledge_base.py

## Evaluation

Open [the searchable 200-question report](../reports/FloatChat_200.html). The questions are in cases.json. Baseline records in evaluation/001.json through 200.json are the last live or local turn for each case. The final files are offline replays. Development reruns replaced selected earlier records. The test set uses structured families of prompts and 10 initially reserved challenges. 25 cases test follow-up context. The last ten informed additional fixes and are no longer an untouched validation set. This benchmark cannot establish universal accuracy or predict the cost mix for new conversations.

The 200 retained turns used 72 Gemini calls. Including earlier attempts and targeted reruns the workspace logged 115 calls with a maximum of 12 in a rolling minute. The output checks cover 145 calculations or coverage questions, 25 source checks and 30 ambiguity or scope checks. The references use pandas on the same underlying files. A 15-profile spot check independently recalculates diagnostics. Citation matching checks indexed passages, URLs and pages, not independent peer review. Test results apply to the installed data snapshot.

Run offline from the project directory.

    python run.py reference200.py
    python run.py holdout_reference.py
    python run.py check200.py
    python run.py replay200.py
    python run.py report200.py
    python run.py -m unittest test_v5 test_audit test_rag test_llm test_inverse
    python run.py test_v5_ui.py

To repeat all live model calls, back up evaluation first and run python run.py evaluate_app.py --redo. This overwrites records and consumes Gemini quota. Rebuild reports after testing. The request log totals in this version describe the original project audit.
