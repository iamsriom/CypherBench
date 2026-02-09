# Dataset4: Run in DB and Get Execution Accuracy Scores

Exact steps to run Text2CypherDataset4 results against Neo4j and get execution accuracy.

**Execution accuracy** = predicted result set equals gold result set (order-insensitive when no `ORDER BY`).

### How execution accuracy is computed (and why it can be high)

- **Comparison:** Gold and predicted Cypher are executed on the same Neo4j graph. The two result sets are compared as multisets of rows.
- **Row order:** Ignored unless the **gold** query contains `ORDER BY` (then row order must match).
- **Column order:** Allowed to differ. If the predicted query returns the same rows but in a different column order (e.g. `RETURN a, b` vs `RETURN b, a`), it still counts as correct.
- **Both empty:** If both gold and predicted return 0 rows, the metric returns **1.0** by default (empty is a valid answer). This can inflate scores if many gold queries return empty and wrong predictions often return empty. Use `--empty_result_is_wrong` when running evaluation to treat both-empty as **0.0** (stricter).

**Option A — Re-run evaluation with stricter rule (requires Neo4j):**

```bash
python -m cypherbench.evaluate --result_dir Text2CypherDataset4/cypherbench_results/codellama --neo4j_info neo4j_info.json --num_threads 8 --empty_result_is_wrong
```
(Use your venv if needed, e.g. `./.venv/bin/python -m cypherbench.evaluate ...`)

**Option B — Stricter aggregates without Neo4j (after one run that stored `_both_empty`):**

Evaluation now stores a `_both_empty` flag per sample when Neo4j is used. After you have run evaluate at least once (with Neo4j), you can recompute execution accuracy with “both empty = wrong” from the saved results, without connecting to Neo4j again:

```bash
python Text2CypherDataset4/recompute_execution_accuracy_strict.py
```

This reads `cypherbench_results/*/result_with_metrics.json`, applies the stricter rule, and writes `aggregated_metrics_strict.json` in each directory. If your JSON was produced before `_both_empty` was stored, the script will tell you to run evaluate once with Neo4j first.

**If you see “Connection refused” when running evaluate:** Neo4j is not running. Start the test graphs (see Prerequisites / Step 1), e.g. `cd docker && bash start_neo4j_test.sh`. The script now defaults `NEO4J_USERNAME=neo4j` and `NEO4J_PASSWORD=cypherbench` if not set. If you see **Connection reset by peer** or **Failed to read any data from server**, the containers are up but Neo4j is still loading; wait 3–5+ minutes and run `python scripts/print_db_status.py` until all 7 test graphs show Ready? Y, then run evaluate.

---

## Prerequisites

- **CypherBench repo** and **Neo4j test graphs** deployed (CypherBench uses its own Neo4j instances, not Neo4j Labs).
- ~64GB RAM recommended for 7 test graphs.

---

## Step 1: Set up CypherBench (one-time)

```bash
# Clone CypherBench and install
git clone https://github.com/megagonlabs/cypherbench.git
cd cypherbench
pip install -e .

# Clone HuggingFace dataset (graphs + task data)
git lfs install
git clone https://huggingface.co/datasets/megagonlabs/cypherbench benchmark

# Deploy Neo4j test graphs (Docker; from repo root)
cd docker
bash start_neo4j_test.sh
cd ..

# Wait until graphs are loaded (several minutes)
python scripts/print_db_status.py
```

---

## Staged execution (recommended for limited RAM)

Run one graph at a time to avoid OOM: start graph → evaluate → save partial results → stop graph → next. Processes all 4 LLMs.

```bash
cd Text2CypherDataset4
chmod +x run_staged_execution_accuracy.sh
./run_staged_execution_accuracy.sh 4
```

Graph order (smallest first): flight_accident → nba → fictional_character → company → movie → geography → politics.

---

## Quick: Run all 4 LLMs at once (requires ~64GB RAM)

From the cypherbench repo root (with all 7 Neo4j graphs running):

```bash
cd Text2CypherDataset4
./run_execution_accuracy.sh 8
```

This converts each LLM's JSONL, runs evaluation, and prints execution accuracy for codellama, gpt4o-mini, mistral, and llama.

---

## Step 2: Convert one Text2Cypher JSONL to CypherBench format

**Option A: Using CypherBench benchmark** (recommended; no Cypher2Text needed)

```bash
python3 Text2CypherDataset4/convert_to_cypherbench_result.py \
  --text2cypher-jsonl Text2CypherDataset4/from_codellama/Text2Cypher_gpt4o_mini_pruned_schema_20260206_225246.jsonl \
  --benchmark-path benchmark/test.json \
  --output-dir Text2CypherDataset4/cypherbench_results/codellama
```

**Option B: Using Cypher2Text pruned_schema** (if you have it)

```bash
python3 Text2CypherDataset4/convert_to_cypherbench_result.py \
  --text2cypher-jsonl Text2CypherDataset4/from_codellama/Text2Cypher_gpt4o_mini_pruned_schema_20260206_225246.jsonl \
  --cypher2text-dir /path/to/Cypher2TextDataset4/pruned_schema \
  --output-dir Text2CypherDataset4/cypherbench_results/codellama
```

This creates:

- `cypherbench_results/<llm>/result.json`
- `cypherbench_results/<llm>/result.jsonl`

---

## Step 3: Run CypherBench evaluation (execution accuracy)

From **inside the cypherbench repo**:

```bash
cd /path/to/cypherbench   # e.g. /home/ubuntu/cypherbench

python -m cypherbench.evaluate \
  --result_dir /home/ubuntu/util6/Text2CypherDataset4/cypherbench_results/codellama \
  --neo4j_info neo4j_info.json \
  --num_threads 8
```

---

## Step 4: Read execution accuracy scores

After Step 3, scores are in:

- **`result_dir/aggregated_metrics.json`**
  - `overall.execution_accuracy` — overall execution accuracy
  - `by_graph` — per-graph execution accuracy
- **`result_dir/result_with_metrics.json`** — per-sample metrics

---

## Running for all sources (codellama, gpt4o-mini, mistral, llama)

Use `run_execution_accuracy.sh` (see Quick section above), or manually:

```bash
# Convert each (use --benchmark-path with benchmark/test.json)
for name in codellama gpt4o-mini mistral llama; do
  latest=$(ls -t Text2CypherDataset4/from_$name/Text2Cypher_*.jsonl 2>/dev/null | head -1)
  [ -n "$latest" ] || continue
  python3 Text2CypherDataset4/convert_to_cypherbench_result.py \
    --text2cypher-jsonl "$latest" \
    --benchmark-path benchmark/test.json \
    --output-dir Text2CypherDataset4/cypherbench_results/$name
done

# Evaluate each
cd /path/to/cypherbench
for name in codellama gpt4o-mini mistral llama; do
  echo "=== $name ==="
  python -m cypherbench.evaluate \
    --result_dir Text2CypherDataset4/cypherbench_results/$name \
    --neo4j_info neo4j_info.json \
    --num_threads 8
done
```

---

## Summary

| Step | Where to run | Command / output |
|------|----------------|-------------------|
| 1 | CypherBench repo | Clone, install, deploy Docker Neo4j test graphs |
| 2 | Project root | `python3 util6/Text2CypherDataset4/convert_to_cypherbench_result.py ...` → `result.json` in output-dir |
| 3 | CypherBench repo | `python -m cypherbench.evaluate --result_dir <output-dir> ...` |
| 4 | — | Read `aggregated_metrics.json` for **execution_accuracy** (overall + by_graph) |

**Note:** `util8/Text2CypherMetrics/ExecutionAccuracy.py` does **not** work for Dataset4 (it expects Neo4j Labs DB aliases; Dataset4 uses CypherBench graphs).
