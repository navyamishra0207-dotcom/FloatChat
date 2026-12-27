import os
import ssl
import urllib.request
import urllib.parse

SCRIPT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_DIR = os.path.join(SCRIPT_DIR, "doxy_data")
os.makedirs(OUTPUT_DIR, exist_ok=True)

ssl_context = ssl._create_unverified_context()

basins = {
    "bay_of_bengal": (78.0, 96.0, 5.0, 23.0),
    "arabian_sea":   (50.0, 78.0, 5.0, 25.0),
}

YEARS = [2019, 2020, 2021, 2022, 2023, 2024, 2025]

# Global Argo BGC ERDDAP (hosts INCOIS & global BGC-Argo floats with DOXY)
BGC_ERDDAP_URL = "https://erddap.ifremer.fr/erddap/tabledap/ArgoFloats-synthetic-BGC.nc"

# Only coordinates/keys + Dissolved Oxygen (doxy)
VARS = "platform_number,cycle_number,time,latitude,longitude,pres,doxy"

def download_doxy_only():
    total = len(basins) * len(YEARS)
    count = 0

    for basin_name, (lon_min, lon_max, lat_min, lat_max) in basins.items():
        for year in YEARS:
            count += 1
            filename = f"{count:02d}_doxy_{basin_name}_{year}.nc"
            filepath = os.path.join(OUTPUT_DIR, filename)

            constraints = (
                f"{VARS}"
                f"&time>={year}-01-01T00:00:00Z&time<={year}-12-31T23:59:59Z"
                f"&latitude>={lat_min}&latitude<={lat_max}"
                f"&longitude>={lon_min}&longitude<={lon_max}"
                f"&pres>=0&pres<=2000"
                f"&doxy!=NaN"
            )
            url = f"{BGC_ERDDAP_URL}?{urllib.parse.quote(constraints, safe='&=:,!')}"

            print(f"[{count}/{total}] Downloading {filename}...")
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=240, context=ssl_context) as response, open(filepath, "wb") as out_file:
                    out_file.write(response.read())
                size_mb = os.path.getsize(filepath) / (1024 * 1024)
                print(f"      Saved: {filename} ({size_mb:.2f} MB)\n")
            except urllib.error.HTTPError as e:
                print(f"      HTTP {e.code} for {filename}: {e.read().decode('utf-8', errors='ignore')}\n")
            except Exception as e:
                print(f"      Failed for {filename}: {e}\n")

    print("All Dissolved Oxygen files saved in:", OUTPUT_DIR)

if __name__ == "__main__":
    download_doxy_only()