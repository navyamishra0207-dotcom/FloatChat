# FloatChat v6 implementation and verification ledger

Checkpoint archive/before_v6_20261223_040401.zip passed CRC validation for 221 files. The archive excludes the private environment and observations. Preserve existing observational files. Stage new data in separate directories. To roll back, extract into a clean project copy, mount the original Data and models, and reuse the private local configuration.

| Phase | Plan and acceptance check | Current state |
|---|---|---|
|1 Audit|Inventory project, validate imports and dependencies, trace planning, QC and answer generation, retain checkpoint.|Verified. CRC checkpoint and dependency check passed.|
|2 Sources|Review official access and reuse terms. Fetch relevant documents and regional inputs, record checksums and provenance, quarantine failures.|Verified active inputs. 1,032 entries, zero missing URLs. Failed candidates and rights review listed below.|
|3 Retrieval|Decompose questions, diversify evidence and recover nearby context. Verify retrieval and source IDs.|Verified. All 13,188 chunks have source links and embedding records.|
|4 Explanations|Make budgets and structure depend on the requested depth. Test concise, detailed and offline answers.|Implemented. Verified detailed, brief-budget, follow-up and offline paths. Wording quality remains model dependent.|
|5 Evidence|Validate exact source excerpts and claims, coverage and contradictions. Check citation renumbering.|Verified source and page membership on 319 excerpts. Human entailment review remains pending.|
|6 Environment|Validate NOAA domain, units and time coverage. Compute regional values and display separate provenance and charts.|Verified. 27 regional assets and 56 independent checks. Coastal mask approximate.|
|7 History|Isolate historical extension from the validated modern baseline. Quantify gaps and verify original NetCDF values.|Verified. All 605 selected inputs available. Historical and modern partitions tested together.|
|8 Conversation|Preserve context while switching topics. Test unknown and unsupported requests.|Verified. Relative years, topic switching and cited chart follow-ups exercised.|
|9 Operations|Centralize pacing, bounded queue, quota state, token accounting and retries. Test concurrency and resume before any live checks.|Verified locally. Three concurrent processes tested. Daily pause simulated. No multi-host test.|
|10 QA|Check deterministic references, holdout set, offline tests, live Gemini, UI and remaining risks. Publish reproducible results.|Verified local QA. See reports/V6.md. External release review pending.|

## Audit findings
The initial snapshot has 23 source modules, 21 maintenance scripts, 83 Python test utilities, 34 PDFs and 36 text sources. Stored data are about 2.98 GB. The default Streamlit path uses planner, assistant_engine, analytics and a local retrieval index. Legacy modes use query_engine. Adjusted Argo A/D data and official QC 1 are filtered separately from local heuristics. Selection uses rectangular boxes. Unequal coverage and repeated profiles limit regional inference. The draft prompt limits claims to three, an editing pass can drop a mechanism, and missing quotes can be confused with provider failure. A 5.05 second SQLite gate spaces API calls but does not budget tokens or daily quota. Dataset selection and time validation assume 2019–2025. Existing tests include live scripts and replay scripts. Their scores must remain separate.

## Exceptions and follow-up

| Status | Work |
|---|---|
| Completed | All ten work areas implemented for the local application. [Report](../reports/V6.md) and [operations](V6_OPERATIONS.md). |
| Verified | Source checksums, indexing, adjusted and historical calculations, regional grids, chart rendering, quota queue and checkpointed evaluations. |
| Failed and recovered | One late input, lightweight theory routing, tied notes, one-sided comparisons, a single-precision discrepancy and stale evaluation references were fixed and retested. |
| Failed and excluded | 69 access denials, two timeouts and one failed DOI check. Details are in the manifest. |
| Pending | 73 missing legacy retrieval dates, redistribution review, third-party scientific review, security and performance testing for any public deployment. Exact daily Gemini quota depends on the configured project. |
