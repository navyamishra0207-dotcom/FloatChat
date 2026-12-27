# FloatChat V9 verification tracker

The pre-edit snapshot is archive/pre_v9.zip. The verified archive has 216 entries. Existing datasets and previous reports are retained. The audit applies to the adjusted workflow.

| Area | Implemented checks | Remaining work |
| --- | --- | --- |
| 1. Sensor QC | V8 NetCDF nitrate reference reproduced. Per-platform A/D and pressure mode, sign exclusion and error metadata in summary tables. | External calibration and offset review, full filter waterfall for all analyses. |
| 2. Scope | Check calendar month, year, level and units on single tasks. Reject unsupported time-of-day filters. Correct crossing statistic and grouping. | Complex multi-task constraints and local-time filters. |
| 3. Conversation | Preserve original answer on graph then explain. Carry 2026, month and sampling choices across short amendments. | Long conversations with ambiguous references. |
| 4. Statistics | Reading, profile, float and cell sensitivity. Depth bands, calendar anomalies, monthly lags, median pairwise trend and residual diagnostics. | Formal serial-dependence corrections, multiplicity-adjusted inference and independent validation of interval coverage. |
| 5. Representation | Occupied cells, shared months, float omission range and grouped sample dominance. | True basin polygons, coastal masks and spatially matched samples. |
| 6. Science | Improved method selection, context, causality limits and mechanism recovery. | Broader independent scientific review. |
| 7. Search | Reranked the hybrid pool. Paired comparison saved in reports/V9_search.json. | Larger independently labelled relevance set. |
| 8. Provenance | Distinguish summaries and indexed text. Link cited lines to passages and record hashes. Recover catalogued findings only when all anchors match. | Source spans establish textual provenance only. Independent assessment of semantic support is pending. |
| 9. Data | Separate 2026 core snapshot, date and uniqueness checks, source URLs and hashes. Retained V8 BGC. | Additional WOA, bathymetry, rivers, satellite, currents and storm products remain unintegrated. |
| 10. UI | 13-turn Streamlit checks, depth-band charts, sensor and monthly diagnostics, CSV context. | Browser accessibility and device testing. |
| 11. Operations | Local SQLite timing, request counts, categories and reuse flags. Existing workspace-wide Gemini limiter retained. | Cross-host admission control, deployment load tests and cross-session isolation review. |
| 12. Evaluation | Frozen numerical questions, independent pandas reference, historical probes, live-enabled science and regression tests. | Independent blind expert assessment. |

## Reproduction

Use the existing virtual environment and run from the repository root.

~~~powershell
venv\Scripts\python.exe run.py -m unittest discover -s tests
venv\Scripts\python.exe run.py v9_check.py hold_final
venv\Scripts\python.exe run.py v9_check.py replay_final
venv\Scripts\python.exe run.py v9_audit.py
venv\Scripts\python.exe run.py v9_ui.py
venv\Scripts\python.exe run.py v9_retrieval.py
venv\Scripts\python.exe run.py v9_live.py
~~~

The last command uses the configured Gemini account. It checkpoints whole turns under a revision-specific reports/V9_live_*.jsonl name. Rerun on the same revision after a pause. A changed revision starts a fresh evaluation. Pass that file path to v9_audit.py to check citation markers and evidence text. No other provider is used. Rebuild a missing 2026 core release with run.py v9_core.py. This uses cached, checksummed public GDAC inputs and fetches missing files. Keep the index and data together as a single dated release.
