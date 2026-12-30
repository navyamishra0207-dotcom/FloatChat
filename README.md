# FloatChat

Ask about Argo float observations in the Arabian Sea and Bay of Bengal.

| Folder | Contents |
| --- | --- |
| `floatchat-ml/` | Live Argo ingest, anomaly detection and the tool API. No language model. |
| `floatchat-llm/` | Query engine, Gemini explanations and the research index. |
| `web/` | The Next.js chat page served by AWS Amplify. Answers come from the JSON in `web/data/`. |
| `docs/` | GitHub and AWS Amplify setup. |

The Streamlit screen has been removed. The web app that replaces it is served by AWS Amplify; see [docs/SETUP.md](docs/SETUP.md).
