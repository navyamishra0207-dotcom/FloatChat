"""Engineering observations for the V11 snapshot. Re-run only for these checkpoints."""
from v11_reports import *
def review():
    issues=[
        ('HIGH','dialogue_v11.route','Scope lost when coordinates precede the statistic','Bay of Bengal, 1145 dbar — median oxygen','Parse complete reordered clauses with explicit units','test_order_and_pressure','fixed'),
        ('HIGH','dialogue_v11.route','Contrast was routed to unavailable planning and broke later graph requests','Contrast temperature between the two seas at 110 metres','Normalize comparison language with full-scope matching','test_wording and holdout 50–59','fixed'),
        ('HIGH','dialogue_v11.route','Where and approximate pressure searches lost inverse intent','At which pressure is nitrate about 8 in the Arabian Sea?','Type the inverse output and bounds separately','test_range and 35 range turns','fixed'),
        ('HIGH','dialogue_v11.route','A second measurement constraint failed to resolve','Mean oxygen in Arabian Sea at 130 m where salinity is between 32 and 35','Validate both constraints on the same measurement level','test_filters','fixed'),
        ('MEDIUM','dialogue_v11.recall','Undo did not restore the prior task','Compare two basins, switch depth then undo','Reconstruct distinct tasks within bounded session history','test_undo','fixed'),
        ('HIGH','synthesis_v11.comparison_scope','Ordering reversed under weighting but the headline asserted a winner','Compare oxygen at 200 m in both seas','Show the sampled estimates under an explicit method, preserve caution and chart labels','test_undo and raw checks','fixed'),
        ('LOW','sampling_v8.warning','Incorrect singular shared month','Filter a comparison to March 2021','Inflect the month label','long dialogue transcripts','fixed'),
        ('HIGH','planner.make_plan','Planner clarification could leak unverified scientific prose','Ask whether satellites can observe subsurface temperature','Discard generated clarification prose and route theory through verification','test_no_freeform_science and live 323','fixed'),
        ('MEDIUM','response_writer.bibliography','Article PDF and HTML counted as separate sources','Use HTML and DOI formats for one Copernicus article','Canonicalize known publisher URLs and DOI','test_publication_identity','partial'),
        ('HIGH','synthesis_v11.retrieval_question','A writing instruction about where a relationship might break down retrieved unrelated decomposition evidence','Ask about buffering and request one reason the relationship might break down','Separate generic instructions and check subject coverage','test_no_freeform_science and holdout','partial'),
        ('HIGH','synthesis_v11.improve','Some cited replies answer only one aspect or a nearby concept','Investigate mesoscale or seasonal processes','Rerank by subject overlap and use scoped recovery or abstention','science transcripts','partial'),
        ('MEDIUM','evidence_v10.notes','Definitions gave associated effects instead of the term itself','In plain English, what is a nitracline?','Direct verified glossary lookups before expensive generation','test_plain_terms','fixed'),
        ('MEDIUM','synthesis_v11.diversify','Initial reranker displaced strong first results','Replay V10 named positives','Preserve a relevant leading candidate before diversification','v11_search.py','fixed'),
        ('HIGH','evidence_v10.grounded_extract','Intermediate edit placed glossary lookup in the wrong scope and raised NameError','Inspect V11_acceptance_holdout timings','Move lookup to notes and rerun the affected benchmark','test_relevance and final checks','fixed'),
        ('MEDIUM','llm_engine.FloatChat.generate','Temporary provider unavailability interrupted a live run','See logs/v11_live.log','Checkpoint and resume incomplete conversations through shared limiter','resumed_dev','mitigated'),
        ('HIGH','scripts/build_adjusted.py','Longitude cutoff assigns operational region labels rather than full basin polygons','Inspect longitude split and bounds in the data preparation script','Preserve the published sample for reproducibility. Validate region polygons before stronger attribution','NetCDF checks verify stored values only','open'),
        ('MEDIUM','assistant_engine.answer','History has a finite horizon and repeated undo cannot infer discarded state','Refer to an earlier result outside retained turns','Explicit clarification for unavailable histories. Longer term references need stable identifiers','test_distinct_sessions','partial'),
    ]
    save('ISSUE_REGISTER',[dict(id=f'FC11-{i:02}',severity=sev,component=area,root_cause_and_impact=problem,reproduce=q,expected_and_action=change,verification=test,status=status) for i,(sev,area,problem,q,change,test,status) in enumerate(issues,1)])
    print(Counter(i[0] for i in issues),Counter(i[-1] for i in issues))
    write('CODEBASE_AUDIT',"""The V10 release checksums matched before work. The new archive passed CRC verification on 1,026 entries. It preserves source, evaluation evidence and configuration without the environment or data binaries. Keep the original large assets.

The [Python inventory](V11_code_inventory.json) records source hashes, functions, classes and broad exception sites for the root, source, scripts and tests. Static parsing and workflow probes do not establish line-by-line correctness. V6–V10 documentation and historical routes remain available. Work focused on adjusted mode.

The main risks were overlapping routing layers, an untrusted clarification channel, sampling-dependent comparisons, incidental lexical matches, incomplete scientific qualifications and a verification path that could hide internal exceptions. The [issue register](V11_ISSUE_REGISTER.json) records findings and status. No claim of exhaustive security or scientific certification is made.""")
    write('ARCHITECTURE',"""Streamlit sends each adjusted turn through FloatChat.ask, timing_v10.track and assistant_engine.answer. Session-local responses and their revision keys are checked before typed planning. dialogue_v11 handles bounded corrections, coordinate changes and unambiguous wording. It delegates remaining cases to the existing V10 and V8 routes and planner. Plan and Task validation constrain DuckDB execution. The planner cannot provide an unverified scientific answer in a clarification.

The calculation pipeline reads prepared Parquet levels and keeps Argo screening, regional sensitivity, transformation checks and result identifiers. The response composer separates estimates and explanatory claims. Fragile regional rankings receive scoped means and a labelled chart. Original snapshot mode retains the earlier path.

For scientific questions the app combines indexed retrieval, local embeddings and attributed notes. Domain features assist coverage checks. A multi-source draft can use Gemini followed by support checks. Quotes and notes retain their provenance. Known DOI and publisher forms share a citation identity. The supplemental publisher snapshots are for audit. Only their attributed notes participate in local recovery.

The configured Gemini gateway uses a shared SQLite ticket queue. Session history and cached results are separate from that cross-process ledger. Evaluation records contain scripted questions, so protect them if a future benchmark uses private conversations.""")
    write('RESPONSE_DIAGNOSIS',"""V10 could mistake a definition for an estimate, use an associated fact as a definition and retain an unstable headline. In the offline sample, a reordered 542 m request and a nitrate calculation with a second condition fell through. Undo lost the prior plan. The live baseline gave a consequence of a shallow nitracline rather than a definition.

Even the first V11 scientific run retrieved decomposition text for an unrelated request involving the phrase “break down”. This showed why citation presence cannot serve as the success criterion. More conservative subject checks can abstain more often. See [paired responses](V11_BEFORE_AND_AFTER.md) and the [initial holdout](V11_first_holdout.jsonl).""")
    write('STATISTICAL_RELIABILITY',"""## Dissolved oxygen at 200 ± 5 m

| Mean in µmol/kg | Arabian Sea | Bay of Bengal |
|---|---:|---:|
| Before local exclusion of negative QC-1 estimates | 9.476 | 7.145 |
| Reading weighted after screening | 9.508 | 7.531 |
| Equal weight per profile | 7.368 | 8.487 |
| Equal weight per float | 9.144 | 9.193 |

The Arabian Sea lost 13 of 3,925 QC-1 readings and the Bay lost 99 of 1,963. The reading-weighted gap shrinks from about 2.331 to 1.977 µmol/kg. The sign reverses under equal profile or float weighting. This is a descriptive sensitivity analysis of the prepared sample. No basin-wide ranking or formal significance follows. The scope labels preserve the selected method. See [independent reference](V11_reference.json).

Operational region masks, seasonal gaps, repeated profiles and limited co-located sensors remain important. A 1° occupied-cell sensitivity estimate does not represent unsampled cells. Resampling floats does not remove spatial bias. No confidence interval is inferred from an assumption that every level is independent.""")
    write('DATASET_VALIDATION',"""A read-only cross-check compared 620 retained parameter values and QC flags in 15 core and 15 BGC NetCDF files against the prepared levels. Each file contributed up to five QC-1 readings per available variable. No discrepancy was found. This is a deterministic convenience sample.

Derived variables were recalculated on 11,471 levels with available oxygen diagnostics. Maximum absolute discrepancies were zero for Conservative Temperature, sigma zero and apparent oxygen utilization and below 0.000006 percentage points for oxygen saturation. Calculations reuse the GSW library, so shared implementation or calibration errors remain possible. See [source checks](V11_source_checks.json) and [script](../tests/v11_source.py).

Depth was recomputed at every hundredth retained temperature level per batch using sea pressure and latitude. The maximum observed discrepancy was zero. The fixed operational masks and the raw source completeness were not independently validated worldwide.""")
    checks=rows('fields')
    numbers=json.loads(path('numbers_candidate','json').read_text())['cases']
    write('NUMERICAL_VALIDATION',f"""Of {len(numbers)} independently specified questions, {sum(x.get('pass',False) for x in numbers)} matched counts and mean or median at ±5 m or ±5 dbar. {sum(x['z']>1000 for x in numbers)} requested a coordinate exceeding 1,000. {sum(not x['n'] for x in numbers)} had no eligible data. This covers temperature, salinity, dissolved oxygen, chlorophyll, pH, nitrate and backscatter. See [target and returned values](V11_numbers_candidate.json).

{sum(x['passed'] for x in checks)} of {len(checks)} additional field checks agreed with the prepared products. {sum(not x['expected_n'] for x in checks)} confirm absence rather than validating a numerical mean. [Detailed checks](V11_fields.jsonl). Independent statistics for all possible joins, transformations, seasons and derived profile boundaries remain outstanding.""")
    write('REMAINING_LIMITATIONS',"""- Several causal questions still get an incomplete answer, a loosely related study or an abstention. Concept overlap, the Gemini verifier and exact excerpts are imperfect proxies for evidence support. Source summaries need independent scientific assessment.
- The original and current benchmarks were authored in development. Inspecting the holdout before correcting issues makes subsequent results retests. Similar language recurs across contexts. Independent expert scoring is absent.
- Regional filters approximate basin boundaries. Distribution of samples, incomplete dates, variable sensor coverage and quality choices can change interpretation. The raw and derived checks were sampled.
- No full validation of figures, equations, every downloaded file, export contents, browser accessibility, operating systems, concurrent hosts or production memory limits. The original snapshot route did not receive the same coverage.
- A request may need multiple Gemini attempts. Provider interruptions are possible. Local limits apply only to clients sharing the same ledger. Daily limits need provider or configured budget information.
- Sixteen recent turns can be retained by the existing conversation path. References beyond that window and complex cross-topic changes may require clarification.
- No public deployment, new model training or MLOps infrastructure was introduced. Review licensing and privacy before sharing assets. Use for supervised exploration.""")
    write('MLOPS_HANDOFF',"""Use a separate feature branch. Do not merge an old copy over the working V11 repository. Preserve the private .env on the project owner's machine only. Do not upload runtime databases or console dumps. Treat large source collections as separately versioned assets.

The new application modules are dialogue_v11.py and synthesis_v11.py. Include knowledge_base/v11_glossary.json with the prepared V10 assets. Reviewer snapshots under knowledge_base/v11_originals are optional at runtime. The V10 handoff ZIP predates these changes.

Use the [Python inventory](V11_code_inventory.json), [document manifest](V11_DOCUMENT_MANIFEST.json) and frozen fixtures for versioning. Run offline contracts first. Benchmark JSONL rows include id, category, revision, live, q, expect, context, seconds and reply. Store only aggregate timings, issue counts and hashes outside a trusted machine. Never log API credentials. Scoring a source marker as factual correctness would be misleading. Keep live checks opt-in. See [release commands](V11_RELEASE.md).""")
if __name__=='__main__':review()
