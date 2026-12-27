# Running and recovering FloatChat V7

Use the prepared Windows project and the existing private environment. Start from the project root.

    .\venv\Scripts\python.exe -m streamlit run app.py

Use adjusted mode. Keep the Gemini key private. Preserve the current local data, knowledge base, index and models. No new dependency is required.

## Repeat verification

    .\venv\Scripts\python.exe -m pip check
    .\venv\Scripts\python.exe run.py -m unittest discover -s tests
    .\venv\Scripts\python.exe run.py v7_eval.py
    .\venv\Scripts\python.exe run.py v7_holdout.py
    .\venv\Scripts\python.exe run.py v7_ui.py

Copy the reports directory before repeating tests if you need an immutable snapshot. The offline tests do not require live generation. For live checks run one of these commands.

    .\venv\Scripts\python.exe run.py v7_live.py
    .\venv\Scripts\python.exe run.py v7_live.py --review
    .\venv\Scripts\python.exe run.py v7_live.py --focus
    .\venv\Scripts\python.exe run.py v7_live.py --seasonal
    .\venv\Scripts\python.exe run.py v7_live.py --transport
    .\venv\Scripts\python.exe run.py v7_report.py

The live runner appends each completed question, reply and context to its corresponding V7 JSONL file under reports. Repeat the identical selection after a pause. The runner validates question order, restores the last saved context and skips finished turns. For an intentional new pass, add --fresh once to archive the previous log. Omit --fresh when resuming. Regenerate reports after completion. The before and after comparison uses saved snapshots.

## Limits and recovery

src/gemini_pacing.py uses a shared SQLite ledger for processes on this installation. The target is 12 attempts per rolling minute. Leave its ledger intact. GEMINI_TPM and GEMINI_MAX_INPUT_BUDGET bound token reservations. Set GEMINI_RPD to the real daily allowance when known. Zero leaves daily enforcement to provider signals. GEMINI_QUEUE_SECONDS limits local waiting. Provider quotas may also include traffic outside this project. Avoid simultaneous independent installations using this key.

Temporary errors use bounded retries and backoff. A provider pause can leave the application in local mode. Restart once service recovers or quota resets. Local calculations and indexed evidence remain useful. Never substitute another provider or credential.

## Restore

Extract archive/pre_v7_20261223_235336.zip into a separate working copy. Pair it with the preserved data, models, index and private configuration. The archive is a verified pre-edit source snapshot, not a standalone dataset backup. Use the [V6 procedures](V6_OPERATIONS.md) for data recovery.
