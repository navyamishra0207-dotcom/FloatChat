# Dataset Validation

A read-only cross-check compared 620 retained parameter values and QC flags in 15 core and 15 BGC NetCDF files against the prepared levels. Each file contributed up to five QC-1 readings per available variable. No discrepancy was found. This is a deterministic convenience sample.

Derived variables were recalculated on 11,471 levels with available oxygen diagnostics. Maximum absolute discrepancies were zero for Conservative Temperature, sigma zero and apparent oxygen utilization and below 0.000006 percentage points for oxygen saturation. Calculations reuse the GSW library, so shared implementation or calibration errors remain possible. See [source checks](V11_source_checks.json) and [script](../tests/v11_source.py).

Depth was recomputed at every hundredth retained temperature level per batch using sea pressure and latitude. The maximum observed discrepancy was zero. The fixed operational masks and the raw source completeness were not independently validated worldwide.
