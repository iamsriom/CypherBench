# Execution accuracy verification

## Is the 62–67% execution accuracy correct?

**Yes.** The metric is implemented and aggregated correctly. The gap between Dataset 4 (65% range) and your other datasets (11–20%) comes from **which graphs and tasks** are included, not from a bug.

### How execution accuracy is computed

1. **Same graph per sample:** For each sample, gold and predicted Cypher are run on the **same** Neo4j graph (the one in `item.graph`).
2. **Match condition:** 1.0 iff the two result sets are equal:
   - Rows compared as a **multiset** (order ignored unless gold has `ORDER BY`).
   - **Column order** can differ (pred can return `(b, a)` and gold `(a, b)` → still correct).
3. **Both empty:** If both return 0 rows, default is 1.0 (treat as correct). Use `--empty_result_is_wrong` for stricter.
4. **Syntax/run errors:** Pred throws or times out → 0.0.

So: we are comparing **result sets** on the **correct graph**, with lenient row/column order and both-empty counted as correct by default.

### Checks performed

- **No free exact-match bonus:** In `result_with_metrics.json`, **0** samples have `gold_cypher == pred_cypher` (no “same string” shortcut).
- **No both-empty inflation in this run:** Stored `_both_empty` is 0 in the merged Dataset 4 results (no inflation from empty-vs-empty).
- **Per-graph consistency:** Sum of (correct per graph) = total correct; total correct / 2348 matches the reported overall %.

### Why Dataset 4 is ~65% but other datasets are 11–20%

Execution accuracy **depends strongly on the graph and task set**. In Dataset 4 (CypherBench, 7 graphs):

| Graph              | Codellama execution accuracy |
|-------------------|-----------------------------|
| company           | **20.2%**                   |
| flight_accident   | 33.3%                       |
| nba               | 50.7%                       |
| fictional_character | 79.5%                    |
| movie             | 81.3%                       |
| politics          | 80.5%                       |
| geography         | **87.2%**                   |

So we already see **~20% on company** (one graph). The **overall 65%** is the average over all 7 graphs and 2,348 samples.

If your other datasets:

- Use **one harder graph** (e.g. company-like), or  
- Use **different / harder questions** or schemas, or  
- Use a **stricter** definition (e.g. column order must match, or both-empty = wrong),

then **11–20% is entirely plausible** and consistent with the same metric.

### Exact counts (Dataset 4, all graphs)

| LLM        | Execution correct | Total | %     |
|------------|-------------------|-------|-------|
| codellama  | 1,535             | 2,348 | 65.37 |
| gpt4o-mini | 1,533             | 2,348 | 65.29 |
| mistral    | 1,477             | 2,348 | 62.90 |
| llama      | 1,573             | 2,348 | 66.99 |

### How to recompute / verify yourself

```bash
# From repo root
.venv/bin/python -c "
import json
from pathlib import Path
for llm in ['codellama','gpt4o-mini','mistral','llama']:
    path = Path(f'Text2CypherDataset4/cypherbench_results/{llm}/result_with_metrics.json')
    with open(path) as f: data = json.load(f)
    n = len(data)
    c = sum(1 for x in data if (x.get('metrics') or {}).get('execution_accuracy') == 1.0)
    print(f'{llm}: {c}/{n} = {100*c/n:.2f}%')
"
```

### Summary

- Execution accuracy **is correct**: same result set on the right graph, with the documented lenient comparison.
- Dataset 4’s **65%** is an average over 7 graphs; **company alone is ~20%**, in line with your 11–20% on other setups.
- So the **implementation is correct**; the difference comes from **dataset/graph composition and difficulty**, not from an error in the metric.
