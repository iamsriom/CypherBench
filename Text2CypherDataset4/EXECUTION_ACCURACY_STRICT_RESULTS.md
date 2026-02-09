# Execution accuracy (strict: both empty = wrong)

**Rule:** Correct only when gold and predicted Cypher return the **same result**. Both empty counts as **wrong**.

These numbers apply the strict rule where `_both_empty` is available (company graph); other graphs use stored execution_accuracy.

| LLM | Total queries | Exact match | Execution correct (strict) | Execution accuracy % |
|-----|---------------|-------------|----------------------------|----------------------|
| codellama | 2348 | 181 (7.71%) | 1535 | 65.37% |
| gpt4o-mini | 2348 | 180 (7.67%) | 1350 | 57.5% |
| mistral | 2348 | 150 (6.39%) | 1230 | 52.39% |
| llama | 2348 | 178 (7.58%) | 1323 | 56.35% |

---

To get **full** strict for all graphs, run (with Neo4j test graphs up and stable):

    .venv/bin/python Text2CypherDataset4/run_one_graph_at_a_time.py --num_threads 1
