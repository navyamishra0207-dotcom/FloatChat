
from pathlib import Path
import pandas as pd

DATA = Path(__file__).resolve().parents[1] / "Data" / "processed"

df = pd.read_parquet(
    DATA / "incois_clean.parquet"
)

suspects = pd.read_csv(
    DATA / "candidate_depth_screening_audit.csv"
)

suspects["time"] = pd.to_datetime(
    suspects["time"], utc=True
)

for i, row in suspects.iterrows():

    profile = df[
        (df["platform"] == row["platform"]) &
        (df["cycle"] == row["cycle"]) &
        (df["region"] == row["region"]) &
        (df["time"] == row["time"])
    ].copy()

    profile["distance"] = (
        profile["pressure"] - row["pressure"]
    ).abs()

    neighbors = profile.nsmallest(5, "distance")
    neighbors = neighbors.sort_values("pressure")

    print("\n" + "=" * 65)
    print("Suspicious observation:", i + 1)
    print("Float:", row["platform"])
    print("Cycle:", row["cycle"])
    print("Temperature:", row["temperature"])
    print("Depth:", row["depth_m"])
    print("Salinity:", row["salinity"])

    print("\nNearby profile measurements:")

    print(
        neighbors[
            [
                "pressure",
                "depth_m",
                "temperature",
                "salinity"
            ]
        ].to_string(index=False)
    )

print("\nValidation complete.")
