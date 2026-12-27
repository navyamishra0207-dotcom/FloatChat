# Rag Evaluation

| Stage | R@1 | R@5 | R@10 | P@10 | MRR | Mean within-list duplicate fraction |
|---|---:|---:|---:|---:|---:|---:|
| before | 10/28 | 16/28 | 19/28 | 0.068 | 0.462 | 0.418 |
| after | 10/28 | 17/28 | 24/28 | 0.086 | 0.489 | 0.245 |

One named target per question, so precision treats all other papers as unlabelled negatives. This is a fixed cutoff component test of base retrieval versus supplementation and reranking, not a human assessment of all relevant evidence. Twenty legacy and eight supplemental queries come from V10. Preserving the strongest initial candidate recovered first-position recall after a pilot regression. See [ranks](V11_retrieval_release.json).
