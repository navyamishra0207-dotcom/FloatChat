
from pathlib import Path
import xarray as xr

base = Path(__file__).resolve().parents[1]

folders = [
    base / "Data" / "incois_argo_data",
    base / "Data" / "doxy_data"
]

for folder in folders:
    print("\n" + "=" * 65)
    print("FOLDER:", folder.name)
    print("=" * 65)

    files = sorted(folder.glob("*.nc"))

    print("Total files:", len(files))

    for file in files:
        print("\nFile:", file.name)

        try:
            ds = xr.open_dataset(file)

            print("Rows:", ds.sizes.get("row", "Unknown"))
            print("Variables:", list(ds.data_vars))

            print(
                "Start:",
                ds.attrs.get("time_coverage_start", "Unknown")
            )

            print(
                "End:",
                ds.attrs.get("time_coverage_end", "Unknown")
            )

            ds.close()

        except Exception as e:
            print("ERROR:", e)

print("\nFILE INSPECTION COMPLETED!")
