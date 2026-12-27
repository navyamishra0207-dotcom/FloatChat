> Historical result for Original snapshot. See [adjusted results](../docs/ADJUSTED.md) for the current default.

# FloatChat Argo quality audit

## What changed

The app defaults to official raw Argo QC when all three enriched Parquet files are available and current. Use the sidebar toggle to reproduce the original regional screening. Explicit unscreened queries bypass both policies after the original cleaning. Previously displayed answers retain their original results. Direct Python calls to query_engine keep legacy behavior unless qc_policy.official.set(True) is called in the current context.

The input files did not include flags. The source cache contains 119 core multi-profile files and 58 synthetic BGC files indexed using the [Argo GDAC](https://data-argo.ifremer.fr/). These counts include floats present in both collections. Each downloaded NetCDF has a JSON file containing its URL, download timestamp and last-modified header. No original measurements were replaced.

## Matching

Each measurement must match a single GDAC level on float WMO, cycle, raw pressure at float32 precision, time within one second and coordinates within 0.00001 degrees. Available raw parameters must agree. For 373,092 core rows, local temperature precision exceeded GDAC precision. A rounding tolerance of 0.000502 °C (half the documented 0.001 °C step plus float32 allowance) was allowed only with exact salinity and a source resolution of 0.001 °C. The rounded_qc indicator records those matches. Ambiguous matches are excluded. Negative one is a local missing marker, never an Argo flag.

- Core profiles matched 2,896,619 of 2,916,766 records. 20,147 remained unmatched.
- Oxygen profiles matched 873,073 of 876,672 records. 3,599 remained unmatched.
- After requiring flag 1 on all relevant fields, 2,634,591 temperature, 2,380,721 salinity and 42,952 oxygen observations passed. Counts are independent.
- The policy checks PRES_QC, JULD_QC, POSITION_QC and the requested TEMP_QC, PSAL_QC and DOXY_QC fields, including condition variables. Matched oxygen analyses check the metadata from both profiles. This strict choice also excludes interpolated positions. No local thresholds are added in official mode.

[Argo profile guidance](https://argo.ucsd.edu/data/how-to-use-argo-files/) distinguishes raw data from adjusted products. The app retains raw values. A good raw flag does not make these delayed-mode adjusted measurements. In particular 828,872 raw oxygen values have flag 3. Do not interpret the remaining oxygen subset as representative of the entire basin.

## Annual temperature at 100 ± 5 dbar

Of 29,665 candidate measurements, 26,011 passed, 371 had missing QC and 3,283 failed at least one flag. The legacy filter retained 29,664. Results are weighted by observation, not by month, area or float. The [CSV](../reports/yearly_100dbar.csv) includes counts and months observed. The [live response](../reports/yearly_100dbar.json) includes the validated query plan. The 2025 file cutoff is not necessarily the last observation in a selected pressure window.

## Rebuild and verify

Run from the project root using the project virtual environment.

    python run.py fetch_qc.py
    python run.py build_qc.py
    python run.py yearly_live.py
    python run.py verify_qc.py
    python run.py test_qc_ui.py

The fetch command uses existing files if present. To obtain a fresh snapshot, archive Data/argo_qc separately before fetching. Rebuild after changes to local data. The live command sends the sample question to Gemini. The verifier checks all 14 year and region cells against NetCDF directly. The UI test fixes the parser output to exercise the screening toggle offline. Its expected counts refer to this snapshot.
