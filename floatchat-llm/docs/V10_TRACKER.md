# V10 assessment

Verified the CRC of 1,017 entries in archive/pre_v10.zip. Checked 60 V9 manifest hashes before editing. The archive covers project files. Keep the original binary data and indexes for restoration. The 225 development turns and 50 holdout turns were frozen before editing.

| Phase | Implemented and tested | Remaining work |
| --- | --- | --- |
| 1 Library | 219 local sources, 269 entries, URL and indexing checks | Review incomplete DOI metadata manually |
| 2 Expansion | 14 supplementary public sources, 36 concept notes and 6 paper findings | Broader regional and topic coverage |
| 3 Retrieval | 727 supplemental passages, lexical and vector retrieval, nearby context and concept coverage, 28 probes | Equal-size top-k evaluation and figure extraction |
| 4 Intent | Local scope, clarification and mixed routing tested | Unseen phrasing and ambiguous references |
| 5 Synthesis | Joint evidence, quote validation and verified recovery exercised with Gemini | Review conflicts and causal sufficiency with domain experts |
| 6 Observations | 80 numerical comparisons and 19 field checks passed | Reproduce derivations from raw files independently |
| 7 Dialogue | 25 development conversations with multiple turns, including two 11-turn sequences | Longer conversations and session load |
| 8 Presentation | Lead answers, comparisons, short replies and expandable evidence, 20 demo pairs | Repetitions and uneven depth remain |
| 9 Verification | 21 source-bearing selected responses passed mechanical checks | Independent claim assessment |
| 10 Evaluation | Full offline benchmark, targeted retests, live subset and regression suite | Fresh external holdout and deployment profiling |

See [release](../reports/V10_RELEASE.md) for reproduction and [limitations](../reports/V10_REMAINING_LIMITATIONS.md) for open risks.
