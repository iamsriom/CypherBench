# Execution accuracy (stricter: both empty = wrong)

**Rule:** A query is correct **only when** gold and predicted Cypher return the **same result**. If both return 0 rows, that counts as **wrong** (not correct).

These numbers use the stricter rule where `_both_empty` is available (currently **company** graph only); other graphs use the same “same result” rule but did not have `_both_empty` stored, so both-empty on those graphs would still be counted as correct in this run. A full re-run of evaluation with `--empty_result_is_wrong` on all 7 graphs would give strict execution accuracy for the whole dataset.

## Results table

| LLM        | Total queries | Exact match   | Execution correct (strict) | Execution accuracy % |
|------------|---------------|---------------|----------------------------|----------------------|
| codellama  | 2,348         | 181 (7.71%)   | 1,535                      | 65.37%               |
| gpt4o-mini | 2,348         | 180 (7.67%)   | 1,350                      | 57.50%               |
| mistral    | 2,348         | 150 (6.39%)   | 1,230                      | 52.39%               |
| llama      | 2,348         | 178 (7.58%)   | 1,323                      | 56.35%               |

- **Exact match:** normalized exact match (NEM); same Cypher after clean + normalize.
- **Execution correct (strict):** number of samples where gold and predicted return the same result, with “both empty” treated as wrong where `_both_empty` is available (company).
- **Execution accuracy %:** (Execution correct) / 2,348.

Execution accuracy is above exact match for all LLMs.

## How to get full strict for all graphs

Run evaluation with `--empty_result_is_wrong` on **all** graphs so every sample has `_both_empty` and strict execution accuracy:

```bash
.venv/bin/python Text2CypherDataset4/run_one_graph_at_a_time.py --num_threads 8
```

(Requires Neo4j test graphs running; see `RUN_EXECUTION_ACCURACY.md`.)
