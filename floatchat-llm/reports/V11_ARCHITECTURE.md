# Architecture

Streamlit sends each adjusted turn through FloatChat.ask, timing_v10.track and assistant_engine.answer. Session-local responses and their revision keys are checked before typed planning. dialogue_v11 handles bounded corrections, coordinate changes and unambiguous wording. It delegates remaining cases to the existing V10 and V8 routes and planner. Plan and Task validation constrain DuckDB execution. The planner cannot provide an unverified scientific answer in a clarification.

The calculation pipeline reads prepared Parquet levels and keeps Argo screening, regional sensitivity, transformation checks and result identifiers. The response composer separates estimates and explanatory claims. Fragile regional rankings receive scoped means and a labelled chart. Original snapshot mode retains the earlier path.

For scientific questions the app combines indexed retrieval, local embeddings and attributed notes. Domain features assist coverage checks. A multi-source draft can use Gemini followed by support checks. Quotes and notes retain their provenance. Known DOI and publisher forms share a citation identity. The supplemental publisher snapshots are for audit. Only their attributed notes participate in local recovery.

The configured Gemini gateway uses a shared SQLite ticket queue. Session history and cached results are separate from that cross-process ledger. Evaluation records contain scripted questions, so protect them if a future benchmark uses private conversations.
