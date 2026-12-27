# Regional comparisons across all 26 fields

This update covers the adjusted-data workflow. It preserves the existing calculation engine, filters and credentials. Source backups are in archive/pre_comparison_matrix. Older V11 snapshot reports predate this change.

## Behavior

- The shared grammar in src/regional_language.py uses the application's field names and aliases. Long names such as the 10 m wind magnitude or upper 100 m heat content keep their embedded units. Every comparison must consume the full input or defer to the existing planner.
- The assistant resolves repeated measurements, reversed basin order, abbreviated regions, different placements of years and levels, explicit statistics and comparisons of lists of variables. It preserves compatible filters for edits. Temperature and salinity in one request get separate calculations and axes.
- Surface measurements and layer diagnostics reject unsupported sampling levels. The app distinguishes depths in metres from pressure in decibars, and clarifies conflicting scopes. The parser version is part of the adjusted session cache key.
- For a regional comparison with one or both regions missing, the UI withholds a two-region graph. An observed value of zero is still a measurement. When both regions have data but no shared months, the app reports separate samples. The overlap check now includes medians and derived measurements. Matched calendar months alone do not guarantee matched locations, sampling depths or individual days.
- Differences in oxygen saturation use percentage points. Greater depth is described as deeper. Depth-resolved comparisons without a level identify the pooled scope. An average sampling depth or pressure describes where observations were collected, not basin bathymetry.

## Test evidence

| Check | Result |
| --- | --- |
| Registry grammar | 26 fields × 10 forms, plus 52 level compatibility checks and 26 measurement edits |
| [Offline chat](logs/comparison_final.log) | 156 turns across 26 chats, 32 distinct strings, 0 Gemini requests |
| [Graph checks](logs/comparison_final.jsonl) | 52 graph requests. 48 exact Plotly value and region comparisons, 2 single-region and 2 empty selections |
| [Cross-variable Streamlit](logs/comparison_ui.log) | 17 turns, including 2-field edits, chart trace checks, missing observations, pH overlap and invalid depth |
| [Original oxygen UI scenario](logs/comparison_original.log) | 4 turns with weighting changes and chart reuse |
| [Numerical reference](logs/comparison_reference2.log) | 176 regional count and value pairs matched, including mean and median checks. 12 empty queries confirmed |
| [Full regression](logs/comparison_suite_final.log) | 132 tests passed |

The [actual answers](REGIONAL_COMPARISON_ANSWERS.md) are from the matrix run. Each parameter was run once through a multi-turn sequence. The 260 question forms are routing checks, not 260 independent data runs. The matrix preceded final refinements to chart captions, time ranges and multi-variable edits. Streamlit checks and targeted tests covered those changes separately. Offline runs exercise local routes, not the external model. Source links were checked for presence. No new expert literature review or dataset download was performed.

The initial baseline used an offline assistant with no Gemini client. An unresolved request was counted as a failure when it reached that unavailable client. The baseline stopped each chat at its first unmet check. The final matrix distinguishes sparse coverage from software failures.

The separate reference script reads the local prepared Parquet files with pandas and NumPy. It uses the requested calendar and levels, without generating SQL from the assistant's plan. It verifies aggregation against the available products, not raw sensor calibration or the original derivation of every grid product. The first reference run treated locally untestable spike checks as failures. The corrected verifier excludes flagged spikes (1), retains untested entries (−1) subject to the official QC and other screening filters, and checks actual group membership, counts and values. This matches the existing policy. Unchecked spike tests remain a limitation.

## Reproduce from PowerShell

Use a fresh output label for regional_matrix.py to preserve the saved log. The reference script reads the saved comparison_final snapshot. It can require substantial memory on the full core profile files.

~~~powershell
.\venv\Scripts\python.exe run.py -m unittest discover -s tests
.\venv\Scripts\python.exe run.py regional_matrix.py comparison_repeat
.\venv\Scripts\python.exe run.py comparison_ui.py
.\venv\Scripts\python.exe run.py regional_ui.py
.\venv\Scripts\python.exe tests/comparison_reference.py
~~~

