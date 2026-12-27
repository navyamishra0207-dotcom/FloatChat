
from pathlib import Path
import xarray as xr
import pandas as pd

base = Path(__file__).resolve().parents[1]

incois_folder = base / "Data" / "incois_argo_data"
doxy_folder = base / "Data" / "doxy_data"

years = range(2019, 2026)
regions = ["bay_of_bengal", "arabian_sea"]


def load_profiles(folder, region, year, is_doxy):
    files = list(folder.glob(f"*{region}*{year}.nc"))

    if not files:
        return None

    ds = xr.open_dataset(files[0])

    if is_doxy:
        platform = "platform_number"
        cycle = "cycle_number"
        pressure = "pres"
    else:
        platform = "PLATFORM_NUMBER"
        cycle = "CYCLE_NUMBER"
        pressure = "PRES"

    df = ds[
        [platform, cycle, "time", "latitude",
         "longitude", pressure]
    ].to_dataframe().reset_index()

    ds.close()

    df = df.rename(columns={
        platform: "platform",
        cycle: "cycle",
        pressure: "pressure"
    })

    df["platform"] = df["platform"].astype(str).str.strip()
    df["cycle"] = pd.to_numeric(df["cycle"], errors="coerce")

    return df


for region in regions:
    for year in years:

        print("\n" + "=" * 55)
        print(region.upper(), year)
        print("=" * 55)

        incois = load_profiles(
            incois_folder, region, year, False
        )

        doxy = load_profiles(
            doxy_folder, region, year, True
        )

        if incois is None or doxy is None:
            print("One or both files are missing.")
            continue

        # Identify unique float-cycle combinations
        incois_profiles = set(
            zip(incois["platform"], incois["cycle"])
        )

        doxy_profiles = set(
            zip(doxy["platform"], doxy["cycle"])
        )

        common = incois_profiles.intersection(doxy_profiles)

        print("INCOIS profiles:", len(incois_profiles))
        print("DOXY profiles:", len(doxy_profiles))
        print("Common profiles:", len(common))

        print(
            "Common floats:",
            len(set(p[0] for p in common))
        )

        print("INCOIS observations:", len(incois))
        print("DOXY observations:", len(doxy))

print("\nOVERLAP CHECK COMPLETED!")
