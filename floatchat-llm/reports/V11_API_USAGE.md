# Api Usage

V10 pilot 61 turns, 45 distinct question strings. Median 1.83 s, maximum 22.36 s. 57 recorded Gemini attempts.

V11 selected Gemini-enabled workflows 202 turns, 175 distinct question strings. Median 7.18 s, maximum 30.54 s. 269 recorded Gemini attempts. 191 distinct fixture turns, 74 local or cached, 6 maximum recorded attempts per turn. These totals exclude interrupted attempts. No other external LLM. Cross-process pacing is local to the same workspace. No global budget exists across laptops. Check the ledger for attempts and provider metadata. Do not sum overlapping cohorts as unique prompts.

## Workspace ledger

The [ledger snapshot](V11_ledger.json) records 329 attempts since the backup, including pilot runs and three attempts outside completed turn accounting. Peak rolling minute was 12 against the user's maximum of 14. Reported token totals were available on 308 entries, adding to 968,668 tokens. These are partial provider metadata, not a billing statement. The first V11 live batch paused before 84.0. The resumed run covered all remaining selected IDs. Of the 202 completed V11 Gemini-enabled turns, 128 made a provider request. Eleven turns are candidate retests before the last offline relationship and definition refinements. Earlier runs used earlier V11 revisions.
