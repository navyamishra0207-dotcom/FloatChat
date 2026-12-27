# V10 architecture

Streamlit passes a question to FloatChat.ask. The adjusted route uses session-local conversation state and the existing bounded answer cache. The revision covers the supplementary corpus, dialogues, analytics, prompts and index. A new session starts with its own references and numerical scope.

## Interpreting the request

The local router resolves compact follow-ups, catches unavailable regions and measurements and separates mixed questions before the existing constrained planner. A validated Task drives DuckDB. The model never writes the calculation query. Regional examples use labelled scope. The default historical window and the explicit 2026 release separation are unchanged.

## Finding evidence

The original FTS and MiniLM index stays active. A read-only secondary collection stores overlapping paragraph windows, neighbouring text, source URLs and file hashes. Query clauses and the whole question share a local embedding batch. A lexical threshold, vector similarity and a preference for previously uncovered terms select passages. Supplemental documents are treated as untrusted text. Local summary notes are attributed separately.

## Producing the answer

More involved questions can use a joint evidence pool. A single draft returns candidate claims with quote anchors. The existing batch verifier checks support and conflicts. Local guards check spans, numerical fidelity, source links and causal direction. Concept summaries and grounded findings can recover missing coverage. A catalogue of individual study findings requires an exact anchor in the indexed paper. Recovered text is identified by matching source and document hash, without implying independent review of its interpretation.

For a short answer the writer preserves complete cited claims. For longer explanations the writer prioritizes self-contained relevant findings and groups related statements. The UI exposes methods and timing. Source notes may be useful for definitions but do not count as original papers.

## Operations

Gemini calls share the existing paced SQLite queue. Exponential delays have jitter before retry. The test runner stores questions, replies and state for evaluation prompts only. Keep these files local if adapting the runner for user data. Normal metrics contain time and count information without prompt text. No embeddings are sent to a separate provider.