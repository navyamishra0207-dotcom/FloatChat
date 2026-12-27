# Mlops Handoff

Use a separate feature branch. Do not merge an old copy over the working V11 repository. Preserve the private .env on the project owner's machine only. Do not upload runtime databases or console dumps. Treat large source collections as separately versioned assets.

The new application modules are dialogue_v11.py and synthesis_v11.py. Include knowledge_base/v11_glossary.json with the prepared V10 assets. Reviewer snapshots under knowledge_base/v11_originals are optional at runtime. The V10 handoff ZIP predates these changes.

Use the [Python inventory](V11_code_inventory.json), [document manifest](V11_DOCUMENT_MANIFEST.json) and frozen fixtures for versioning. Run offline contracts first. Benchmark JSONL rows include id, category, revision, live, q, expect, context, seconds and reply. Store only aggregate timings, issue counts and hashes outside a trusted machine. Never log API credentials. Scoring a source marker as factual correctness would be misleading. Keep live checks opt-in. See [release commands](V11_RELEASE.md).
