# Adjusted data in FloatChat

## Source and coverage

The [Argo GDAC](https://doi.org/10.17882/42182) download uses the profile and synthetic profile indexes from [Ifremer](https://data-argo.ifremer.fr/). Data/argo_qc/regional_files.json lists the selected files. Individual JSON sidecars record download provenance. The index selected 264 core files and 58 synthetic files. Files can cover the same float. Counts of sampled levels cannot be added to estimate unique measurements.

The extract covers 2019–2025 UTC, adjusted pressure from 0 through 2,000 dbar, and two approximate geographic boxes. The Arabian Sea spans 50°E up to but excluding 78°E and 5–25°N. The Bay spans 78–96°E and 5–23°N. These are broad boxes without coastline or basin masks.

There are 10,482,154 core and 620,662 synthetic levels before flag selection. The following inventory uses good flags and precedes optional local checks. The full report is in Data/processed/adjusted/coverage.json.

| Field | Arabian Sea levels | Bay levels | Observed months out of 84, Arabian / Bay |
|---|---:|---:|---:|
| Temperature | 8,958,084 | 1,341,935 | 84 / 84 |
| Practical salinity | 7,361,379 | 1,073,192 | 84 / 84 |
| Dissolved oxygen | 320,971 | 140,110 | 84 / 74 |
| Chlorophyll-a | 160,962 | 73,485 | 60 / 58 |
| In situ pH, total scale | 29,013 | 44,793 | 19 / 9 |
| Nitrate | 14,715 | 8,138 | 31 / 9 |
| Particle backscatter at 700 nm | 236,699 | 96,878 | 60 / 61 |

pH in the Arabian Sea comes from a single float in 2023–24. Bay pH and nitrate are available only during April–December 2025. Check sampling dates and floats before comparing. Synthetic profiles can include values aligned to a common pressure axis. Additional parameters and raw-only observations are outside this extract.

## Calculation policy

Follow [Argo guidance](https://argo.ucsd.edu/data/how-to-use-argo-files/) for interpretation. The local policy selects adjusted A or D values, retaining only flag 1 on time, position, pressure, and all measurements needed for each calculation. Temperature and salinity use core profiles unless paired with biogeochemistry. Depth is derived from adjusted pressure and latitude using GSW. No raw substitution is made. Official flags do not guarantee physical plausibility.

Extra local checks default on. Temperature must be at least 10, 5, 3 or 1 °C through 50, 200, 500 m or deeper respectively and at most 35 °C. Salinity must lie within 20–42. Negative oxygen, chlorophyll, nitrate and backscatter are excluded. The neighbour test in prepare_adjusted.py checks good adjacent readings within 25 dbar in a profile. It flags a central value outside the interval between neighbours by more than 6 °C or 0.9 salinity units below 500 dbar in pressure value, or 2 °C and 0.3 at 500 dbar and above. These local heuristics can exclude genuine freshwater and low-concentration samples. They can miss isolated bad readings. Toggle them off to compare against official flags alone.

Each retained observation carries equal weight. Results are sensitive to sampling frequency, location and vertical spacing. Nominal levels use ±5 m or dbar by default. Calendar seasons use DJF, MAM, JJA and SON. Correlations are descriptive Pearson coefficients on complete levels. They do not establish a mechanism. Means for separate variables use independent samples.

## Snapshot checks

With extra checks on, the 15 ± 0.1 °C query has 76,466 matches, median 292.98 m and interquartile interval 232.60–342.81 m. Regional medians are 301.54 m in the Arabian Sea and 180.82 m in the Bay. These are depths of sampled readings, not interpolated isotherm depths per profile. The annual temperature query at 100 ± 5 dbar uses 105,116 observations across 14 region-year groups. verify_adjusted.py compares the summary calculations against pandas and samples the original NetCDF fields and flags.

## Rebuild from cached files or fetch missing files

Run these commands in the project environment. Back up the processed directory to reproduce this exact snapshot before any update. Downloads use cached indexes and skip existing files. A fresh cache may retrieve revised GDAC observations and change regression totals.

    python run.py regional_index.py
    python run.py build_adjusted.py
    python run.py prepare_adjusted.py
    python run.py adjusted_inventory.py
    python run.py build_science.py
    python run.py verify_adjusted.py

Gemini handles routing, query planning and literature synthesis. A typed plan restricts SQL fields and operators. Numeric results are calculated locally. The app shows plans, available data, citations and export controls beneath the answer. Gemini can still misinterpret scope or miss a source. Inspect the filters and source quotes for important decisions.
