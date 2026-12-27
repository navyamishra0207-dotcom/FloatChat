
from pathlib import Path

import xarray as xr
import pandas as pd
import numpy as np


# --------------------------------------------------
# STEP 1: Define paths and matching thresholds
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parents[1]

INCOIS_DIR = BASE_DIR / "Data" / "incois_argo_data"
DOXY_DIR = BASE_DIR / "Data" / "doxy_data"

REGIONS = ["BAY_OF_BENGAL", "ARABIAN_SEA"]
YEARS = range(2019, 2026)

PRESSURE_TOLERANCE = 1.0       # dbar
TIME_TOLERANCE = 24.0          # hours
LATITUDE_TOLERANCE = 0.01      # degrees
LONGITUDE_TOLERANCE = 0.01     # degrees


# --------------------------------------------------
# STEP 2: Find the NetCDF file
# --------------------------------------------------

def find_file(folder, region, year):

    for file in folder.glob("*.nc"):

        filename = file.stem.lower()
        filename = filename.replace(" ", "_").replace("-", "_")

        if region.lower() in filename and str(year) in filename:
            return file

    return None


# --------------------------------------------------
# STEP 3: Load and standardize the data
# --------------------------------------------------

def load_data(file, source):

    with xr.open_dataset(file) as ds:

        if source == "INCOIS":

            df = pd.DataFrame({
                "platform": ds["PLATFORM_NUMBER"].values,
                "cycle": ds["CYCLE_NUMBER"].values,
                "time": ds["time"].values,
                "latitude": ds["latitude"].values,
                "longitude": ds["longitude"].values,
                "pressure": ds["PRES"].values
            })

        else:

            df = pd.DataFrame({
                "platform": ds["platform_number"].values,
                "cycle": ds["cycle_number"].values,
                "time": ds["time"].values,
                "latitude": ds["latitude"].values,
                "longitude": ds["longitude"].values,
                "pressure": ds["pres"].values
            })

    # Standardize float IDs and cycle numbers
    df["platform"] = pd.to_numeric(
        df["platform"], errors="coerce"
    ).astype("Int64")

    df["cycle"] = pd.to_numeric(
        df["cycle"], errors="coerce"
    ).astype("Int64")

    # Convert timestamps
    df["time"] = pd.to_datetime(
        df["time"], errors="coerce", utc=True
    )

    # Remove observations without essential matching fields
    df = df.dropna(
        subset=["platform", "cycle", "pressure"]
    )

    df = df[np.isfinite(df["pressure"])]

    return df


# --------------------------------------------------
# STEP 4: Find nearest pressure observations
# --------------------------------------------------

def compare_profiles(incois, doxy):

    keys = ["platform", "cycle"]

    incois_groups = incois.groupby(keys)
    doxy_groups = doxy.groupby(keys)

    common_keys = (
        set(incois_groups.groups.keys())
        & set(doxy_groups.groups.keys())
    )

    results = []

    for key in sorted(common_keys):

        inc = incois_groups.get_group(key)
        dox = doxy_groups.get_group(key)

        inc = inc.sort_values("pressure").reset_index(drop=True)
        dox = dox.reset_index(drop=True)

        inc_pressure = inc["pressure"].to_numpy()
        dox_pressure = dox["pressure"].to_numpy()

        # Find the nearest INCOIS pressure for every DOXY row
        positions = np.searchsorted(
            inc_pressure, dox_pressure
        )

        left = np.clip(
            positions - 1, 0, len(inc_pressure) - 1
        )

        right = np.clip(
            positions, 0, len(inc_pressure) - 1
        )

        left_diff = np.abs(
            dox_pressure - inc_pressure[left]
        )

        right_diff = np.abs(
            dox_pressure - inc_pressure[right]
        )

        nearest = np.where(
            left_diff <= right_diff, left, right
        )

        matched_inc = inc.iloc[nearest].reset_index(drop=True)

        # Calculate pressure differences
        pressure_diff = np.abs(
            dox["pressure"] - matched_inc["pressure"]
        )

        # Calculate time differences in hours
        time_diff = (
            dox["time"] - matched_inc["time"]
        ).abs().dt.total_seconds() / 3600

        # Calculate latitude differences
        latitude_diff = np.abs(
            dox["latitude"] - matched_inc["latitude"]
        )

        # Calculate longitude differences
        longitude_diff = np.abs(
            (
                dox["longitude"]
                - matched_inc["longitude"]
                + 180
            ) % 360 - 180
        )

        profile_result = pd.DataFrame({
            "pressure_diff": pressure_diff,
            "time_diff": time_diff,
            "latitude_diff": latitude_diff,
            "longitude_diff": longitude_diff
        })

        results.append(profile_result)

    if not results:
        return len(common_keys), pd.DataFrame()

    return len(common_keys), pd.concat(
        results, ignore_index=True
    )


# --------------------------------------------------
# STEP 5: Print difference statistics
# --------------------------------------------------

def print_statistics(name, values, unit):

    valid = values.dropna()

    print(f"\n{name}:")

    if valid.empty:
        print("  No valid values")
        return

    print(f"  Median: {valid.median():.6f} {unit}")
    print(f"  Mean: {valid.mean():.6f} {unit}")
    print(f"  95th percentile: {valid.quantile(0.95):.6f} {unit}")
    print(f"  Maximum: {valid.max():.6f} {unit}")
    print(f"  Missing values: {values.isna().sum()}")


# --------------------------------------------------
# STEP 6: Analyze all regions and years
# --------------------------------------------------

print("=" * 70)
print("METADATA MATCHING ANALYSIS")
print("=" * 70)

total_observations = 0
total_pressure_pass = 0
total_all_pass = 0

summary = []

for region in REGIONS:

    for year in YEARS:

        print(f"\n{region} {year}")
        print("-" * 60)

        incois_file = find_file(
            INCOIS_DIR, region, year
        )

        doxy_file = find_file(
            DOXY_DIR, region, year
        )

        if incois_file is None or doxy_file is None:
            print("Required file not found.")
            continue

        incois = load_data(incois_file, "INCOIS")
        doxy = load_data(doxy_file, "DOXY")

        common_profiles, result = compare_profiles(
            incois, doxy
        )

        if result.empty:
            print("No common profiles.")
            continue

        total = len(result)

        print(f"Common profiles: {common_profiles}")
        print(f"Observations compared: {total}")

        # Display difference statistics
        print_statistics(
            "Pressure difference",
            result["pressure_diff"],
            "dbar"
        )

        print_statistics(
            "Time difference",
            result["time_diff"],
            "hours"
        )

        print_statistics(
            "Latitude difference",
            result["latitude_diff"],
            "degrees"
        )

        print_statistics(
            "Longitude difference",
            result["longitude_diff"],
            "degrees"
        )

        # Check individual matching conditions
        pressure_pass = (
            result["pressure_diff"] <= PRESSURE_TOLERANCE
        )

        time_pass = (
            result["time_diff"] <= TIME_TOLERANCE
        )

        latitude_pass = (
            result["latitude_diff"] <= LATITUDE_TOLERANCE
        )

        longitude_pass = (
            result["longitude_diff"] <= LONGITUDE_TOLERANCE
        )

        # All conditions must be satisfied
        all_pass = (
            pressure_pass
            & time_pass
            & latitude_pass
            & longitude_pass
        )

        print("\nMATCHING RESULTS")
        print("-" * 40)

        print(f"Pressure within 1 dbar: {pressure_pass.sum()}")
        print(f"Time within 24 hours: {time_pass.sum()}")
        print(f"Latitude within 0.01 degrees: {latitude_pass.sum()}")
        print(f"Longitude within 0.01 degrees: {longitude_pass.sum()}")

        print(f"\nPassing all conditions: {all_pass.sum()}")
        print(f"Failed observations: {total - all_pass.sum()}")
        print(f"Overall match rate: {all_pass.mean() * 100:.2f}%")

        total_observations += total
        total_pressure_pass += pressure_pass.sum()
        total_all_pass += all_pass.sum()

        summary.append({
            "region": region,
            "year": year,
            "common_profiles": common_profiles,
            "observations_compared": total,
            "pressure_pass": pressure_pass.sum(),
            "time_pass": time_pass.sum(),
            "latitude_pass": latitude_pass.sum(),
            "longitude_pass": longitude_pass.sum(),
            "all_conditions_pass": all_pass.sum(),
            "match_percentage": all_pass.mean() * 100
        })


# --------------------------------------------------
# STEP 7: Overall results
# --------------------------------------------------

print("\n" + "=" * 70)
print("OVERALL METADATA MATCHING SUMMARY")
print("=" * 70)

print(f"Total observations compared: {total_observations}")
print(f"Passing pressure condition: {total_pressure_pass}")
print(f"Passing all conditions: {total_all_pass}")
print(f"Failed observations: {total_observations - total_all_pass}")

if total_observations > 0:

    overall_percentage = (
        total_all_pass / total_observations
    ) * 100

    print(f"Overall matching percentage: {overall_percentage:.2f}%")

if total_pressure_pass > 0:

    metadata_percentage = (
        total_all_pass / total_pressure_pass
    ) * 100

    print(
        f"Pressure-matched observations also passing metadata checks: "
        f"{metadata_percentage:.2f}%"
    )

# Save summary as CSV
if summary:

    summary_df = pd.DataFrame(summary)

    output_file = BASE_DIR / "reports/metadata_matching_summary.csv"

    summary_df.to_csv(output_file, index=False)

    print(f"\nSummary saved to: {output_file}")

print("\nMETADATA MATCHING ANALYSIS COMPLETED!")
