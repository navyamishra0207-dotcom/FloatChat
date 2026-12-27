# Release

**FloatChat V11 is a supervised demonstration and exploratory research candidate.** Independent scientific review, data representativeness checks and deployment testing remain open. Use the adjusted Argo workflow.

See the [final offline retest](V11_FINAL_RETEST.md) for the changes after the full benchmark, including the corrected definition lookup.

## Launch on Windows

From the project root in PowerShell, using the existing Python 3.14 environment, run

~~~powershell
.\venv\Scripts\python.exe -m streamlit run app.py
~~~

Start a fresh conversation for each demo. For a quick comparison, ask for dissolved oxygen at 200 m in both seas, switch to equal weight per float and then ask for the graph. Explain the change in ranking using the [statistical review](V11_STATISTICAL_RELIABILITY.md). Also try the [30 recorded pairs](V11_DEMO_GUIDE.md).

## Evidence and scope

- [Audit](V11_CODEBASE_AUDIT.md), [architecture](V11_ARCHITECTURE.md), [plan](V11_IMPLEMENTATION_PLAN.md), [phase tracker](V11_TRACKER.md), [issue register](V11_ISSUE_REGISTER.json)
- [Baseline transcripts](V11_BASELINE_RESPONSES.md), [raw baseline](V11_BASELINE_RESULTS.jsonl), [diagnosis](V11_RESPONSE_DIAGNOSIS.md), [62 comparisons](V11_BEFORE_AND_AFTER.md), [actual Gemini-enabled transcripts](V11_ACTUAL_RESPONSES.md)
- [Knowledge coverage](V11_KNOWLEDGE_AUDIT.md), [document manifest](V11_DOCUMENT_MANIFEST.json), [retrieval](V11_RAG_EVALUATION.md), [dataset audit](V11_DATASET_VALIDATION.md), [numerical validation](V11_NUMERICAL_VALIDATION.md)
- [Scientific coverage](V11_SCIENTIFIC_VALIDATION.md), [citations](V11_CITATION_VALIDATION.md), [conversation](V11_CONVERSATION_EVALUATION.md), [answer review](V11_RESPONSE_QUALITY.md)
- [Regression](V11_REGRESSION_RESULTS.md), [holdout](V11_HOLDOUT_RESULTS.md), [API usage](V11_API_USAGE.md), [performance](V11_PERFORMANCE_REPORT.md), [limitations](V11_REMAINING_LIMITATIONS.md), [MLOps handoff](V11_MLOPS_HANDOFF.md)
- [Candidate development JSONL](V11_candidate_dev.jsonl), [candidate holdout JSONL](V11_candidate_holdout.jsonl), [candidate live retests](V11_confirm_dev.jsonl), [workspace usage snapshot](V11_ledger.json)

## Implementation

The main new modules are src/dialogue_v11.py and src/synthesis_v11.py. Integrated changes affect assistant_engine, planner, rag, evidence_v10, response_writer, sampling_v8, adjusted_ui and qc_policy. The new knowledge_base/v11_glossary.json and publisher snapshots supplement the V10 library. No base model training, billing changes or other provider. Do not distribute the private environment, archives, runtime records or unreviewed documents.

## Reproduce tests

Use a fresh label for a changed revision. The frozen input files are already present. Do not run the fixture creation script again. The V11 offline benchmark uses no Gemini calls.

~~~powershell
.\venv\Scripts\python.exe run.py -m unittest discover -s tests
.\venv\Scripts\python.exe run.py v9_ui.py
.\venv\Scripts\python.exe run.py v11_run.py dev review02
.\venv\Scripts\python.exe run.py v11_run.py holdout review02
.\venv\Scripts\python.exe run.py v11_verify.py review02
~~~

The independent reference is already present. Add --compute before the label to rebuild it. v11_source.py, v11_search.py and v11_fields.py refresh their fixed output files. Preserve the release evidence before regenerating them. The two report scripts read the original cohort names. They are snapshot authors, not rolling dashboards.

## Optional live evaluation and resume

The planned V11 subset completed across development revisions. For a new Gemini-enabled pass use the configured private environment on one machine. Live testing consumes quota.

~~~powershell
.\venv\Scripts\python.exe run.py v11_run.py dev live02 --live
~~~

If paused, wait for availability or quota reset and repeat the identical command with the same label, model, fixtures and code revision. The last saved ID is in reports/V11_live02_dev.jsonl. Changed revisions require a new label. The --continue-live flag is specific to the original interrupted V11_live_dev snapshot. The --confirm option selects eleven candidate cases. Never combine offline and live results under the same label.
