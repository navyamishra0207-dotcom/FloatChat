# FloatChat V11 for Navya

Extract the entire ZIP into a short private folder such as C:\FloatChat. Open that folder in PowerShell. Use Windows x64 with Python 3.14.5. Allow at least 10 GB free for extraction, dependencies and runtime files. You need internet for package installation. The prepared datasets, search databases, papers and MiniLM files are included.

## Install and check the app

~~~powershell
py -3.14 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe run.py -m unittest test_regional_language test_regional_science
~~~

## Optional Gemini setup

The app works locally without a key. To enable the owner's Gemini project, obtain the separate unlock code through a private channel. From an interactive PowerShell terminal run the command below. Paste the code into the hidden prompt. The helper creates .env next to app.py and refuses to overwrite an existing file.

~~~powershell
.\venv\Scripts\python.exe unlock_gemini.py
~~~

The key is shared. FloatChat limits requests to 12 per minute per workspace. Both computers draw on the same provider quota of 14 RPM. Coordinate live runs and use one computer at a time. Keep .env, gemini.env.enc, the unlock code, and the full ZIP out of repositories, telemetry, public drives and CI artifacts. Never paste the key into chat or source code. Do not forward this private package.

## Launch

~~~powershell
.\venv\Scripts\python.exe -m streamlit run app.py
~~~

Use Adjusted Argo. Try the following sequence.

1. Compare oxygen in both seas at 200 m.
2. Show the graph.
3. Why is there a difference?
4. Could sampling affect this contrast?
5. What about salinity?

See reports/SCIENCE_COMPARISONS.md and reports/REGIONAL_COMPARISONS.md for recent changes. The earlier V11 reports describe prior snapshots. Use PACKAGE_SHA256.json for file integrity before running the app. For MLOps, track aggregate metrics only and keep raw questions and credentials out of logs.

This bundle is for running the app and working on the pipeline. It excludes the owner's virtual environment, personal runtime databases, raw NetCDF archives, historical backups and development logs. Some older report links, ingestion utilities and original-file tests need those external files. Do not rebuild the datasets or indexes on first launch. Public redistribution of the included literature requires checking its individual licences.
