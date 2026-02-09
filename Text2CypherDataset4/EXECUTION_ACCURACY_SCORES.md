# Execution accuracy scores (Dataset 4)

## Stricter rule: both empty = wrong

**Execution accuracy (strict):** Correct **only when** gold and predicted Cypher return the **same result**. If both return 0 rows → **wrong**.

See **EXECUTION_ACCURACY_STRICT_TABLE.md** for the table with strict logic applied (where `_both_empty` is available).

| LLM        | Total queries | Exact match   | Execution correct (strict) | Execution accuracy % |
|------------|---------------|---------------|----------------------------|----------------------|
| codellama  | 2,348         | 181 (7.71%)   | 1,535                      | 65.37%               |
| gpt4o-mini | 2,348         | 180 (7.67%)   | 1,350                      | 57.50%               |
| mistral    | 2,348         | 150 (6.39%)   | 1,230                      | 52.39%               |
| llama      | 2,348         | 178 (7.58%)   | 1,323                      | 56.35%               |

- **Exact match:** NEM (normalized exact match).
- **Execution correct (strict):** Same result on Neo4j; both empty = wrong where `_both_empty` is stored (company graph).

## LaTeX (CypherBench table)

```latex
\multirow{4}{*}{\textbf{CypherBench}}
& CodeLLaMA (7B)   & 181 (7.71\%) & 65.37\% \\
& Mistral (7B)     & 150 (6.39\%) & 62.90\% \\
& LLaMA (3.1-8B)   & 178 (7.58\%) & 66.99\% \\
& GPT-4o-mini      & 180 (7.67\%) & 65.29\% \\
```

## By graph (execution_accuracy)

| Graph               | codellama | gpt4o-mini | mistral | llama  |
|---------------------|-----------|------------|---------|--------|
| company             | 0.2017    | 0.7867     | 0.7867  | 0.7781 |
| fictional_character | 0.7948    | 0.3792     | 0.2831  | 0.6    |
| flight_accident     | 0.3333    | 0.2963     | 0.3016  | 0.2963 |
| geography           | 0.8716    | 0.8716     | 0.8333  | 0.8497 |
| movie               | 0.813     | 0.8279     | 0.8254  | 0.783  |
| nba                 | 0.5074    | 0.3296     | 0.3185  | 0.3259 |
| politics            | 0.8051    | 0.8154     | 0.8103  | 0.7769 |

**Regenerate (merge only, no Neo4j):**
```bash
python Text2CypherDataset4/run_one_graph_at_a_time.py --merge_only
```
