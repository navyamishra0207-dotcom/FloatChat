# FloatChat
 
**AI-powered conversational interface for Argo ocean data discovery and visualization**
 
Ask questions in plain English about temperature, salinity, dissolved oxygen, pressure and depth in the **Arabian Sea** and **Bay of Bengal** (2019–2025). Gemini interprets the question, and Python computes the answer from local data.
 
> FloatChat is an educational exploration tool, not a certified oceanographic product.
 
## Features
 
- Natural-language queries with follow-ups such as *“What about 2023?”*
- Statistics, regional comparisons and monthly or yearly time series
- Threshold, inverse, extreme-value and ranking queries
- Vertical profiles, float location maps and correlation heatmaps
- Data-quality warnings, visible query plans and CSV, JSON and HTML exports
 
**Planned:** retrieval-augmented generation (RAG) for cited explanations from scientific literature. It is designed but not yet part of the application.
 
## How it works
 
```text
Question → Gemini (structured query plan) → Pydantic validation
        → Python query engine (Parquet data) → Formatted answer and Plotly chart
```
 
The language model does not execute code or generate the reported numbers. A valid plan can still misread your intent, so check the structured query shown with each answer.
 
## Tech stack
 
Python 3.10+, Xarray, netCDF4, Pandas, NumPy, PyArrow, GSW, Pydantic 2, Google GenAI, python-dotenv, Streamlit and Plotly.
 
## Project structure
 
```text
├── app.py                      # Streamlit interface and exports
├── conversation_engine.py      # Session context
├── llm_engine.py               # Query schema, parsing, dispatch, formatting
├── query_engine.py             # Numerical retrieval and computation
├── visualization.py            # Plotly charts
├── build_master_dataset.py     # Cleaning, matching and storage
├── validate_master_dataset.py  # Structural checks
├── .env                        # API key (do not commit)
└── Data/processed/
    ├── incois_clean.parquet
    ├── doxy_clean.parquet
    ├── master_argo.parquet
    └── cleaning_report.csv
```
 
## Getting started
 
### 1. Install
 
```bash
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS/Linux
 
python -m pip install xarray netCDF4 numpy pandas pyarrow gsw
python -m pip install streamlit plotly google-genai python-dotenv "pydantic>=2,<3"
```
 
### 2. Configure
 
Create a `.env` file in the project root:
 
```env
GEMINI_API_KEY=your_api_key_here
# GEMINI_MODEL=your_preferred_model   (optional)
```
 
### 3. Prepare the data
 
The app needs the four files in `Data/processed/`. They are built from 28 NetCDF files (one per source, region and year):
 
- **Temperature and salinity:** INCOIS
- **Dissolved oxygen:** synthetic BGC-Argo profiles from Ifremer ERDDAP
 
```bash
python build_master_dataset.py
python validate_master_dataset.py
```
 
### 4. Run
 
Run from the project root so that relative data paths resolve:
 
```bash
python -m streamlit run app.py
```
 
An internet connection is required for Gemini.
 
## Example questions
 
- What was the mean temperature at 500 dbar in the Arabian Sea in 2022?
- Compare salinity at 100 dbar between the two regions in 2022.
- Show oxygen observations below 20 µmol/kg in 2022.
- Which float recorded the highest temperature in 2022?
 
## Dataset
 
| Item | Count |
| --- | ---: |
| Master dataset rows | 3,527,397 |
| Matched (physical and oxygen) | 266,041 |
| Physical only | 2,650,725 |
| Oxygen only | 610,631 |
 
Observations are matched one-to-one on platform and cycle, within 1 dbar, 24 hours and 0.01° of latitude and longitude.
 
## Quality screening
 
Screening is applied at query time, leaves source files unchanged and can be disabled.
 
| Depth (m) | Accepted temperature (°C) |
| --- | --- |
| 0–50 | 10 to 35 |
| >50–200 | 5 to 35 |
| >200–500 | 3 to 35 |
| >500 | 1 to 35 |
 
Salinity is screened to 20–42 PSU. Dissolved oxygen has no additional query-time screening.
 
These are empirical project rules, **not** official Argo quality control. They can change conclusions: at 100 ±5 dbar in 2022, screening reverses which region has the higher mean salinity.
 
## Testing
 
The recorded V3.2 numerical regression suite passed 14 of 14 checks. Conversational follow-ups were tested with the earlier V4 language layer; V4.1 has had isolated schema and formatting checks.
 
## Limitations
 
- Physical (INCOIS) data for 2025 is partial: up to 27 March (Bay of Bengal) and 1 April (Arabian Sea).
- Statistics are weighted by observation, so frequently sampled floats and areas have more influence.
- Official Argo quality flags were not available in the extracted files.
- Some screened-in values remain scientifically suspicious.
- No forecasting, causal inference or live float tracking.
- Profile and location tables show at most 100 records, and maps at most 20,000 locations.
 
## Roadmap
 
- [ ] Collect and verify a scientific document corpus
- [ ] Build the vector index (all-MiniLM-L6-v2 and ChromaDB)
- [ ] Add cited answers and hybrid routing to the app
- [ ] Evaluate retrieval and citation accuracy
- [ ] Add official quality flags and weighted statistics
 
## Team
 
Developed by **Mohammed Abdul Razack** and **Navya Mishra** under the guidance of **Ms Thanu Deepu George**, Department of Artificial Intelligence & Machine Learning, New Horizon College of Engineering, Bengaluru. Mini Project-I (24AIM57), 2026–27.
 
