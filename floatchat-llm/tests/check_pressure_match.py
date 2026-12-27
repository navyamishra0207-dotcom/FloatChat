
from pathlib import Path
import xarray as xr
import pandas as pd
import numpy as np

base = Path(__file__).resolve().parents[1]

incois_folder = base / "Data" / "incois_argo_data"
doxy_folder = base / "Data" / "doxy_data"

years = range(2019, 2026)
regions = ["bay_of_bengal", "arabian_sea"]


def load_data(folder, region, year, is_doxy):

    files = list(folder.glob(f"*{region}*{year}.nc"))

    if not files:
        return None

    ds = xr.open_dataset(files[0])

    if is_doxy:
        columns = {
            "platform_number": "platform",
            "cycle_number": "cycle",
            "pres": "pressure"
        }
    else:
        columns = {
            "PLATFORM_NUMBER": "platform",
            "CYCLE_NUMBER": "cycle",
            "PRES": "pressure"
        }

    df = ds[
        list(columns.keys())
    ].to_dataframe().reset_index()

    ds.close()

    df = df.rename(columns=columns)

    df["platform"] = df["platform"].astype(str).str.strip()
    df["cycle"] = pd.to_numeric(df["cycle"], errors="coerce")
    df["pressure"] = pd.to_numeric(
        df["pressure"], errors="coerce"
    )

    df = df.dropna(subset=["platform", "cycle", "pressure"])

    return df


print("\nPRESSURE MATCHING ANALYSIS")
print("=" * 70)

for region in regions:

    for year in years:

        incois = load_data(
            incois_folder, region, year, False
        )

        doxy = load_data(
            doxy_folder, region, year, True
        )

        if incois is None or doxy is None:
            continue

        keys = ["platform", "cycle"]

        common_keys = pd.MultiIndex.from_frame(
            incois[keys].drop_duplicates()
        ).intersection(
            pd.MultiIndex.from_frame(
                doxy[keys].drop_duplicates()
            )
        )

        common = pd.DataFrame(
            common_keys.tolist(),
            columns=keys
        )

        if common.empty:
            print(f"\n{region.upper()} {year}: No common profiles")
            continue

        doxy_common = doxy.merge(
            common, on=keys, how="inner"
        )

        incois_groups = {
            key: group["pressure"].to_numpy()
            for key, group in incois.groupby(keys)
        }

        differences = []

        for key, group in doxy_common.groupby(keys):

            if key not in incois_groups:
                continue

            p1 = incois_groups[key]
            p2 = group["pressure"].to_numpy()

            p1 = np.sort(p1)

            positions = np.searchsorted(p1, p2)

            left = np.clip(positions - 1, 0, len(p1) - 1)
            right = np.clip(positions, 0, len(p1) - 1)

            nearest = np.minimum(
                np.abs(p2 - p1[left]),
                np.abs(p2 - p1[right])
            )

            differences.extend(nearest.tolist())

        differences = np.array(differences)

        if len(differences) == 0:
            continue

        print(f"\n{region.upper()} {year}")
        print("-" * 45)
        print("Common profiles:", len(common))
        print("DOXY observations in common profiles:",
              len(differences))

        print("Exact/near-exact (<= 0.1 dbar):",
              np.sum(differences <= 0.1))

        print("Within 1 dbar:",
              np.sum(differences <= 1))

        print("Within 5 dbar:",
              np.sum(differences <= 5))

        print("Median pressure difference:",
              round(float(np.median(differences)), 3),
              "dbar")

        print("Maximum pressure difference:",
              round(float(np.max(differences)), 3),
              "dbar")

print("\nPRESSURE ANALYSIS COMPLETED!")
