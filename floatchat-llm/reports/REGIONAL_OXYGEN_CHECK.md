# Regional oxygen comparison

The independent check used pandas on Data/processed/adjusted/Sprof_checked.parquet. Keep nonmissing doxy with time_qc, position_qc, pressure_qc and doxy_qc all equal to 1. This gives 461,081 readings. The app's local sign filter removes 818 below zero. This is an additional analysis choice that can raise the mean.

| Region | Retained readings | Reading mean | Sampled cell area mean |
|---|---:|---:|---:|
| Arabian Sea | 320,896 | 40.278 | 55.085 |
| Bay of Bengal | 139,367 | 48.412 | 52.970 |

Values in µmol/kg. The second estimator averages the readings in each occupied 1° latitude and longitude cell and weights those means by the cosine of the cell centre latitude. Both estimators pool depth levels and dates. Neither is a volume-weighted basin mean. Differences in sampling can change the sign of the comparison.

[Four-turn UI check](logs/regional_ui.log) · [Regression log](logs/regional_suite.log). Run the UI check from the project root with `venv\Scripts\python.exe run.py regional_ui.py`. The older V11 manifest describes the preceding snapshot. The affected source files were backed up under archive/pre_regional_comparison.

