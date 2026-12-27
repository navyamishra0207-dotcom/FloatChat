# FloatChat V7 response architecture

The adjusted mode is the main path. The historical and legacy modes retain their original scope. This update changes application behavior using the existing Gemini model, observations, local embeddings and document index. It does not train model weights.

## From question to answer

1. The Streamlit app calls FloatChat.ask. The adjusted path in src/assistant_engine.py coordinates conversation state, validated numerical plans, literature and rendering. src/qc_policy.py includes response code and data revisions in cache invalidation.
2. src/response_plan.py determines response style, explicit detail preferences and follow-up changes separately from numerical execution. Related turns can keep a region, depth and period while changing a variable or season. A new topic should start a fresh scope. A graph request reuses the computed rows.
3. The planner and analytics modules own numerical filters, weighting, units and QC. src/response_writer.py derives display comparisons from the results. Short tables use the same values as the plotted series. Exports retain source precision. Depth and pressure remain separate quantities.
4. src/evidence_plan.py and src/evidence_coverage.py split scientific needs into facets, rank passages and seek context for missing mechanisms. Research uses the existing hybrid index and bounded additional retrieval. Adjacent context helps interpret scope. A retrieved article alone does not prove a claim.
5. src/rag.py asks Gemini for findings paired with excerpts. Local checks validate excerpt membership, numbers and obvious causal reversals. A batched second pass checks support, scope and conflicts. src/mechanism_check.py checks requested oxygen mechanisms. Missing evidence can trigger limited recovery using indexed passages or labelled notes. If support remains thin the response can identify the gap.
6. src/response_writer.py groups supported statements, resolves source numbers and links, and separates literature from measured results. src/interpret.py keeps the computed answer under local control. The automatic observational supplement is intentionally limited to compatible two-basin surface thermal explanations. It uses overlapping NOAA SST observations. A specified subsurface depth requires the appropriate profile query.

## Boundaries

The shared pacing ledger is local to the installation. A verified response can be cached. New generations, verification, retries and live evaluation all use the existing Gemini client. No separate editorial call is required on every turn. See [operations](V7_OPERATIONS.md) and [remaining limitations](../reports/V7_LIMITATIONS.md).
