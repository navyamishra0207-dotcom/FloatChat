# V8 implementation tracker

The pre-edit archive is archive/pre_v8.zip. Its 168 entries passed CRC verification. SHA-256 is 8fdc203bfb55075dcc6316dd093cd65865bd6c9ff2e25e1ebaa265f058ad4084. This preserves the source, tests, assets and documentation. Data, private settings, the original knowledge index and older reports remain in place.

|Phase|Implemented and exercised|Open gate or limitation|
|---|---|---|
|1. Evaluation|[120 frozen prompts](../tests/v8_benchmark.txt) in 40 conversations. [V7 baseline](../reports/V8_baseline.jsonl) and [V8 release](../reports/V8_release.jsonl).|Repeated after fixes, so this set is no longer blind. Independent expert review remains open.|
|2. Sampling and QC|[73-pair reproduction](../reports/logs/v8_pairs3.log), 12 reversals, nine nonoverlap warnings. Per-profile, float, month and reading weights, delayed selection and minimum float count in [analytics](../src/analytics.py).|No spatial representativeness guarantee. Negative errors require data-centre interpretation.|
|3. Profile science|[Crossing calculation](../src/sampling_v8.py), exact hits, gaps, inversions, missing levels, no extrapolation. Pandas checked actual median depths.|One selected temperature crossing per profile, not a continuous ocean field.|
|4. Conversation|[Typed amendments](../src/dialogue_v8.py) and [app routing](../src/assistant_engine.py). Tested unit clarification, rejected scope corrections, earlier results and false premises.|One compatible anchor for advanced follow-ups, bounded history.|
|5. Integrated explanations|[Ten live mixed conversations](../reports/V8_mixed.jsonl). Automatic data checks for qualifying regional questions and explicit mixed tasks.|Open-ended scientific hypotheses still require careful choice of evidence and filters.|
|6. Retrieval|[Window integrity](../reports/V8_window_check.json), [retrieval comparison](../reports/V8_search.json). Parallel index built.|Promotion gate failed. V7 hybrid search remains default.|
|7. Verification|Scope and causal validation, citation filtering, source labels, concept coverage and excerpt checks in [quality report](../reports/V8_QUALITY.json).|Automated traceability cannot certify entailment.|
|8. Presentation|[Streamlit checks](../reports/logs/v8_ui_final.log), coverage display, per-result IDs and exports. The archived 50-response display passed separately and in the final suite.|Manual browser and accessibility testing on additional devices remains open.|
|9. Targeted expansion|[37 GDAC source files](../Data/v8_inventory/manifest.json), frozen index and separate QC-filtered 2026 BGC support. Five fields checked against pandas.|No qualifying 2026 Arabian Sea pH. No pooled 2025–2026 series.|
|10. Reliability|[99 tests](../reports/logs/v8_suite3.log), [500 regression cases](../reports/logs/v8_regression2.log), shared 12 RPM peak, live 503 recovery and checkpoint replay.|Single workspace limiter. No production-scale deployment, cloud load test or deliberate live daily exhaustion.|

The [release review](../reports/V8_RELEASE.md) explains which test counts overlap. See [operations](V8_OPERATIONS.md) for reproduction and rollback.
