# Regression Results

[125 unittest cases passed](logs/v11_candidate_suite.log) in 106.579 s, including twelve new V11 tests. The suite also printed zero failures on 2,940 point checks. [Thirteen Streamlit AppTest steps](logs/v11_candidate_ui.log) exercised numerical, graph, weighting, missing-coverage, 2026, correlation and isotherm requests. The tests check plot and download controls, and one comparison test inspects Plotly values directly. They do not verify every exported cell or every browser.

| Offline cohort | Initial flags | Cleared on retest | Retained | Newly flagged | Final flags |
|---|---:|---:|---:|---:|---:|
| Development | 56 | 50 | 6 | 2 | 8 |
| Holdout | 42 | 42 | 0 | 6 | 6 |

Counts represent turns with at least one mechanical finding. A single routing miss cascaded into subsequent turns in ten holdout chats. More conservative support checks can flag abstentions where earlier output had an unrelated citation. A clear flag does not certify a complete answer.

The two final files cover 629 offline turns across 531 distinct question strings. All 40 designated graph turns reused the previous result identifiers without Gemini. No exceptions, unexpected computations on designated unsupported or ambiguous questions, or missing calculations were flagged. The 14 remaining flags were absent scientific evidence. The generic challenge category was checked separately because it includes deliberate unsupported requests.

Intermediate failures included a misplaced glossary lookup raising NameError and a UI run during a code revision change losing the prior graph. Both were followed by clean retests. The first Gemini-enabled V11 run stopped before 84.0. The subsequent run covered the remaining fixture turns, then eleven targeted checks ran on the candidate. Earlier pilots and failed checkpoint files are retained for inspection.

[Development](V11_checks_development.json) · [Holdout](V11_checks_holdout.json) · [Gemini-enabled](V11_checks_live.json) · [Independent numerical checks](V11_numbers_candidate.json)

[Final offline checks](V11_FINAL_RETEST.md) covered 226 repeated turns and 126 passing tests after the last definition and relationship changes.
