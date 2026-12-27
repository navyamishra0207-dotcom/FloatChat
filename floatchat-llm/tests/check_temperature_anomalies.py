
from pathlib import Path
import pandas as pd

DATA = (
    Path(__file__).resolve().parents[1]
    / "Data"
    / "processed"
    / "incois_clean.parquet"
)

df = pd.read_parquet(
    DATA,
    columns=[
        "platform", "cycle", "temperature",
        "salinity", "pressure", "depth_m",
        "region", "year", "time"
    ]
)

print("=" * 65)
print("FLOATCHAT TEMPERATURE ANOMALY ANALYSIS")
print("=" * 65)

zero = df[df["temperature"] == 0]
near_zero = df[df["temperature"].between(0, 0.1)]
negative = df[df["temperature"] < 0]

print("\n1. TEMPERATURE COUNTS")
print("Total observations:", len(df))
print("Exactly 0°C:", len(zero))
print("Between 0 and 0.1°C:", len(near_zero))
print("Negative temperatures:", len(negative))

print("\n2. NEAR-ZERO DEPTH DISTRIBUTION")

bins = [-1, 1, 10, 50, 100, 500, 1000, 2000]
labels = [
    "0-1 m",
    "1-10 m",
    "10-50 m",
    "50-100 m",
    "100-500 m",
    "500-1000 m",
    "1000-2000 m"
]

depth_groups = pd.cut(
    near_zero["depth_m"],
    bins=bins,
    labels=labels
)

print(depth_groups.value_counts(sort=False))

print("\n3. MOST AFFECTED FLOATS")

print(
    near_zero.groupby("platform")
    .size()
    .sort_values(ascending=False)
    .head(20)
)

print("\n4. REGIONAL DISTRIBUTION")

print(near_zero.groupby("region").size())

print("\n5. YEARLY DISTRIBUTION")

print(near_zero.groupby("year").size())

print("\n6. NEAR-ZERO MEASUREMENTS BELOW 100 METRES")

deep = near_zero[near_zero["depth_m"] > 100]

print(deep.to_string(index=False))

print("\n7. ASSOCIATED SALINITY STATISTICS")

print(near_zero["salinity"].describe())

print("\n8. TEMPERATURES BELOW 5°C BY DEPTH")

cold = df[df["temperature"] < 5]

print(
    pd.cut(cold["depth_m"], bins=bins, labels=labels)
    .value_counts(sort=False)
)

output = DATA.parent / "temperature_anomalies.csv"

df[df["temperature"] <= 0.1].to_csv(
    output,
    index=False
)

print("\nReport saved:", output)
print("\nAnalysis complete.")
