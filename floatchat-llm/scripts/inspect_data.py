import xarray as xr
from pathlib import Path

# Main project directory
BASE_DIR = Path(__file__).resolve().parents[1]

# Your two data folders
DATA_FOLDERS = [
    BASE_DIR / "Data" / "doxy_data",
    BASE_DIR / "Data" / "incois_argo_data"
]

# NetCDF file extensions
EXTENSIONS = {".nc", ".nc4", ".cdf"}


def inspect_folder(folder):
    print("\n" + "=" * 70)
    print("FOLDER:", folder.name)
    print("=" * 70)

    if not folder.exists():
        print("Folder not found:", folder)
        return

    # Find NetCDF files, including nested folders
    files = [
        f for f in folder.rglob("*")
        if f.is_file() and f.suffix.lower() in EXTENSIONS
    ]

    print("Total NetCDF files:", len(files))

    if not files:
        print("No NetCDF files found.")
        return

    # Inspect first 3 files
    for file in files[:3]:
        print("\n" + "-" * 70)
        print("FILE:", file.relative_to(BASE_DIR))
        print("-" * 70)

        try:
            with xr.open_dataset(file) as ds:
                print("\nDIMENSIONS:")
                print(ds.sizes)

                print("\nCOORDINATES:")
                print(list(ds.coords))

                print("\nAVAILABLE VARIABLES:")
                print(list(ds.variables))

                print("\nDATA VARIABLES:")
                print(list(ds.data_vars))

                print("\nIMPORTANT VARIABLE DETAILS:")

                important = [
                    "TEMP", "TEMP_ADJUSTED",
                    "PSAL", "PSAL_ADJUSTED",
                    "PRES", "PRES_ADJUSTED",
                    "DOXY", "DOXY_ADJUSTED",
                    "LATITUDE", "LONGITUDE",
                    "JULD", "PLATFORM_NUMBER",
                    "CYCLE_NUMBER"
                ]

                for var in important:
                    if var in ds.variables:
                        print(f"\n{var}")
                        print("Dimensions:", ds[var].dims)
                        print("Shape:", ds[var].shape)
                        print("Units:", ds[var].attrs.get("units"))
                        print("Long name:", ds[var].attrs.get("long_name"))
                        print("QC available:", var + "_QC" in ds.variables)

                print("\nGLOBAL ATTRIBUTES:")
                for key, value in ds.attrs.items():
                    print(f"{key}: {value}")

        except Exception as e:
            print("ERROR:", e)


# Inspect both folders
for folder in DATA_FOLDERS:
    inspect_folder(folder)

print("\nINSPECTION COMPLETED!")