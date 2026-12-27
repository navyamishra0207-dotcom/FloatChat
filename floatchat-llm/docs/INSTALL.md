# FloatChat with local hybrid retrieval

Activate venv and keep Data/processed, models/MiniLM and knowledge_base in the project. Set GEMINI_API_KEY in .env. Launch from PowerShell with the following command.

    .\venv\Scripts\python.exe -m streamlit run app.py

See [the assistant upgrade guide](../docs/UPGRADE.md) for the 19 fields, feedback, derived data rebuild and 200-question evaluation.

## Default data and checks

The app selects **Adjusted Argo** when the prepared files are present. The sidebar can restore **Original snapshot** for older reports. Read [ADJUSTED.md](../docs/ADJUSTED.md) before comparing counts, rebuilding the database or interpreting coverage. The prepared files are already in this workspace.

Run the local checks with the project environment.

    python run.py verify_adjusted.py
    python run.py test_adjusted_ui.py

The following checks make potentially billable Gemini requests. Inspect the printed plans and answers as model responses vary.

    python run.py verify_context_live.py
    python run.py adjusted_ui_live.py

## Rebuild or restore

    python -m pip install scipy duckdb==2.0.1 netCDF4 gsw google-genai python-dotenv "pydantic>=2,<3" pymupdf pandas numpy pyarrow streamlit plotly requests beautifulsoup4 onnxruntime tokenizers==0.22.2
    python run.py build_knowledge_base.py

The bundled model files are tokenizer.json and onnx/model_quantized.onnx from https://huggingface.co/Xenova/all-MiniLM-L6-v2 (Apache 2.0), stored side by side in models/MiniLM. Rebuild after adding searchable PDF, TXT or Markdown files. Back up and move the old search.db before changing embedding models because the builder reuses vectors for unchanged text. Check knowledge_index/ingestion_report.json after rebuilding.

## Evaluation

    python run.py -m unittest test_llm test_rag
    python run.py test_regression.py
    python run.py benchmark.py
    python run.py smoke_ui.py
    python run.py smoke_rag.py
    python run.py benchmark_live.py

The first four commands run locally. The benchmark measures expected-document matches and mean reciprocal rank in the top five for 100 questions across 25 topics. Multiple papers may be relevant. The labels are curated for this collection and do not measure answer correctness. The last two commands make potentially billable Gemini requests. They exercise three integration examples and six numerical questions with frozen expected results.

## Scope and privacy

Search combines SQLite BM25 with local 384-dimensional MiniLM vectors by reciprocal rank fusion. Gemini receives questions, relevant previous plans and answer summaries and selected excerpts for scientific answers. Only index material appropriate for sharing. A separate Gemini call checks proposed claims against matched source quotes. This can miss errors or withhold valid explanations. Numerical summaries are computed locally. Multi-variable summaries share filters and use independent observations for each variable. They do not imply paired measurements. Adjusted mode supports up to six validated analyses per request. Correlations use co-located complete levels. Original snapshot mode uses the older query engine.
