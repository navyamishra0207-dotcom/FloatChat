# FloatChat regional science review

The adjusted chat workflow now selects evidence using the requested parameter, process and relevant measurement context. The original baseline returned the same summer heat-budget opening on 19 of 26 first turns. The new local path uses the shared parameter registry and 49 reusable evidence notes linked to 33 sources. Each note has a shorter formulation. The library links seven mechanisms to checked paragraphs in the existing Indian Ocean review. Other references are marked as paraphrases.

## What changed

- A regional explanation can follow a calculation, a graph, an earlier explanation or a request for simpler language. The last numerical result is kept per session for subsequent explanations, weighting checks and graphs. A new chat or revision clears this snapshot.
- Near-surface oxygen questions prioritize photosynthesis, gas solubility and mixing. At intermediate depths, respiration and ventilation matter. Choosing a different level breaks the link to previous numbers. Numerical levels steer retrieval and do not define oceanographic layer boundaries.
- For a pooled regional comparison, reading and float weighting can reverse the ranking. When that happens the sampling explanation can show the two sets of means. Non-overlapping calendars and missing basins are flagged before treating a local difference as a measured effect.
- Graph identity, time and depth continuity are checked in the UI. Surface products are treated as gridded estimates. Pressure and observation depth describe sampling, not bathymetry.
- The regional module checks original passage identifiers, hashes and the associated publication where available. Publication identity is used for evidence diversity. If a passage cannot be matched, its source remains a labelled summary. Duplicate evidence and passage text are suppressed in the source panel.

## Evidence and reproduction

| Check | Scope |
| --- | --- |
| [Before](logs/science_before.jsonl) | 26 initial science questions |
| [Recorded answers](SCIENCE_COMPARISON_ANSWERS.md) | 130 initial questions using 5 formulations for each of 26 fields, plus 78 contextual follow-ups |
| [Machine-readable evidence](logs/science_publish.jsonl) | 208 turns with 133 distinct question strings. Every response linked at least two distinct publications or technical resources |
| [UI follow-ups](SCIENCE_COMPARISON_FOLLOWUPS.md) | 27 turns in 4 Streamlit conversations, including real calculations, graph reuse and scientific explanations |
| [Regression suite](logs/science_publish_suite.log) | 139 passed in 70.968 seconds |
| [Streamlit log](logs/science_publish_ui.log) | Actual adjusted app in Streamlit AppTest |
| [Mechanism catalog](../knowledge_base/regional_mechanisms.json) | Titles, URLs, process notes, source locators and parameter associations |

Of the 208 responses, 124 included an excerpt matched against an indexed source and 84 used only linked summaries. There were 141 matched passage occurrences and 424 summary occurrences, including repeated evidence. The audit checks citation numbering, URL or DOI, source matching, note identity, and excerpt presence. It does not independently establish that every source supports every inference. This is a developer-authored evaluation, with repeated prompts in different contexts. No live model requests were made for these tests. Gemini remains available for the existing general research workflow.

In the project root, the following commands reproduce the evaluation. They refresh the saved transcripts and logs.

~~~powershell
.\venv\Scripts\python.exe run.py science_matrix.py science_publish
.\venv\Scripts\python.exe run.py science_regional_ui.py
.\venv\Scripts\python.exe run.py science_audit.py
.\venv\Scripts\python.exe run.py -m unittest discover -s tests
~~~

## Limits

Regional mechanisms describe plausible processes. They cannot attribute a particular measured difference to those processes. The app's local selector has finite coverage. Unfamiliar language, unusual combinations of mechanisms, and place-specific or event-specific questions may require broader retrieval or additional measurements. A local pH sample and a cruise study may have very different calendars and vertical coverage. The evidence must be read in that context. No observational data were replaced.

The new runtime files are src/regional_science.py and knowledge_base/regional_mechanisms.json. Include both with app.py, src/assistant_engine.py, src/adjusted_ui.py and src/qc_policy.py in partner builds. Earlier release manifests predate this update.

