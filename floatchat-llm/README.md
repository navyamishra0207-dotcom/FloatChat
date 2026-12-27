# FloatChat V11

[Launch and testing](reports/V11_RELEASE.md) · [30 demo pairs](reports/V11_DEMO_GUIDE.md) · [Recorded answers](reports/V11_ACTUAL_RESPONSES.md) · [Known limits](reports/V11_REMAINING_LIMITATIONS.md) · [Partner handoff](reports/V11_MLOPS_HANDOFF.md)

Use adjusted Argo mode. Keep knowledge_base/v11_glossary.json with the project. Never share .env. The original V10 partner archive predates V11. Use the V11 source and glossary for integration.

## V10 background

[Release review](reports/V10_RELEASE.md) · [Real responses](reports/V10_ACTUAL_RESPONSES.md) · [20 demonstration conversations](reports/V10_DEMO_GUIDE.md) · [Tracker](docs/V10_TRACKER.md) · [Limitations](reports/V10_REMAINING_LIMITATIONS.md)

Run from PowerShell in the repository root.

~~~powershell
venv\Scripts\python.exe -m streamlit run app.py
~~~

Keep adjusted mode enabled for the V10 workflow. Gemini uses the existing environment settings and shared local queue. There is no need to download a new language model. The separate supplemental library can be refreshed with the project utility v10_library.py. It reuses cached source files. The original search database is unchanged.

## V9 background

The [V9 release review](reports/V9_RELEASE.md) and [verification tracker](docs/V9_TRACKER.md) describe the current build. Undated questions still use 2019–2025. Ask for 2026 alone to use the separate core or biogeochemical extract. The 2026 releases have incomplete coverage and cannot be joined for paired core and BGC estimates. The adjusted workflow retains QC-1 nitrate estimates below zero and reports their effect.

## V8 background

See the [V8 release review](reports/V8_RELEASE.md), [actual conversations](reports/V8_RESPONSES.md), [ten-phase tracker](docs/V8_TRACKER.md) and [operating guide](docs/V8_OPERATIONS.md). The default remains 2019–2025. The separate 2026 biogeochemical snapshot is available for explicit 2026 queries. For a sampling sensitivity check, compare oxygen at 200 m in both seas and then ask for equal weight per profile.

## V7 background

See the [V7 review](reports/V7_FINAL_REVIEW.md), [demo questions](reports/V7_DEMO_QUESTIONS.md), [actual replies](reports/V7_ACTUAL_RESPONSES.md) and [operations guide](docs/V7_OPERATIONS.md).

FloatChat lets you ask questions about observations from the Arabian Sea and the Bay of Bengal. The default view uses adjusted Argo data with QC flag 1 and additional local checks. Explicit dates can access 2005–2025. Undated queries retain the 2019–2025 default. Sensor coverage varies by region and year. NOAA products add daily and monthly sea surface temperature, monthly precipitation, wind components, wind vector magnitude, and latent and sensible heat flux.

See the [v6 report](reports/V6.md), [phase tracker](docs/V6_TRACKER.md), [source manifest](reports/v6_manifest.json) and [operations and recovery guide](docs/V6_OPERATIONS.md).

## Run the prepared project on Windows

From this folder, run the following command in PowerShell.

    .\venv\Scripts\python.exe -m streamlit run app.py

On a new machine, use Python 3.14 (tested with 3.14.5), create a virtual environment with `py -3.14 -m venv venv` and install dependencies with `.\venv\Scripts\python.exe -m pip install -r requirements.txt`. The dependency versions come from the working environment. Keep the prepared Data, models, knowledge_index and knowledge_base directories. Set GEMINI_API_KEY in a private .env file. Never distribute that file, local feedback, or the virtual environment. Check any old archives before sharing them.

## Five-minute demonstration

Start in Adjusted Argo mode with extra local checks enabled.

1. Compare the temperatures of Bay of Bengal and Arabian Sea at 25 metres depth.
2. Give me the graph for that.
3. Which one is warmer and by how much?
4. What is the yearly temperature at dbar 100?
5. Why does the Arabian Sea have an oxygen minimum zone, and how do microbial respiration and ocean circulation contribute to it? Provide scientific citations.

Open the calculation details to see filters, or expand a citation to inspect the supporting passage. Use a fresh chat when starting a separate demonstration. Repeating a graph uses the previous computed result.

## How to interpret the answers

Python computes statistics from prepared measurements. Supported requests run locally. Gemini helps interpret other requests and checks scientific explanations against a local document index. The request limiter is shared across local sessions. Internet access and available Gemini quota are needed for live model calls.

Depth in metres and pressure in dbar are separate filters. A single level usually includes a window of ±5 in its unit. Regional Argo averages weight sampled levels equally. A float with more observations can have more influence. Uneven coverage limits comparisons. A missing result does not imply zero concentration. Inverse queries summarize sampled readings within a tolerance and do not interpolate an isotherm per profile.

## Verification

Run the following checks from this directory using the project environment.

    .\venv\Scripts\python.exe run.py -m unittest test_final_review test_v5 test_audit test_llm test_inverse test_rag test_mechanisms
    .\venv\Scripts\python.exe run.py review_conversation.py
    .\venv\Scripts\python.exe run.py verify_final.py

The live audit in final_checks.py can use Gemini quota and updates saved results. See [installation](docs/INSTALL.md), [adjusted data](docs/ADJUSTED.md), [quality control](docs/ARGO_QC.md) and [the previous evaluation](reports/AUDIT_50.md).

## Folder guide

| Folder | Contents |
| --- | --- |
| src | Application modules |
| assets | Streamlit styling and artwork |
| scripts | Data preparation and library maintenance |
| tests | Tests, evaluation utilities and fixtures |
| reports | Evaluation results, charts, exports and logs |
| docs | Setup, quality control and upgrade guides |
| archive | Earlier project versions and the move manifest |
| Data, knowledge_base, knowledge_index, models | Local data and research resources |

Launch Streamlit as above. Run maintenance and test scripts from this folder with `python run.py filename.py` in the activated environment. The launcher resolves local imports and keeps paths relative to the project root.
