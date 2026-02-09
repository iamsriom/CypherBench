# Run execution accuracy (one graph at a time)

Execution accuracy is **correct only when gold and predicted Cypher return the same result** on the same Neo4j graph. The pipeline runs one graph at a time, evaluates all 4 LLMs on that graph, saves results, then moves to the next graph.

## Stricter rule

The script uses **`--empty_result_is_wrong`**: if both gold and predicted queries return 0 rows, that counts as **wrong** (not correct). So execution accuracy is not inflated by “both empty” matches.

## How to run

1. **Start Neo4j for one graph** (or let the script start/stop them):
   ```bash
   cd /path/to/cypherbench/docker
   bash start_neo4j_test.sh
   ```
   Wait until graphs are ready (e.g. `python scripts/print_db_status.py` shows Ready? Y). For one-graph-at-a-time, the script will stop all, then start each graph in turn (wait up to 10 min per graph).

2. **Run the pipeline** (from cypherbench repo root):
   ```bash
   .venv/bin/python Text2CypherDataset4/run_one_graph_at_a_time.py --num_threads 8
   ```
   This will:
   - Stop any running test containers
   - For each graph: start it → wait for Neo4j (up to 600 s) → run `cypherbench.evaluate` for codellama, gpt4o-mini, mistral, llama → save `result_with_metrics_<graph>.json` and `aggregated_metrics_<graph>.json` → stop the graph
   - Merge per-graph results into `result_with_metrics.json` and `aggregated_metrics.json` per LLM
   - Print the execution accuracy table

3. **If one graph is already up** (e.g. you started it manually and waited):
   ```bash
   .venv/bin/python Text2CypherDataset4/run_one_graph_at_a_time.py --num_threads 8 --skip_start
   ```
   (You must start each graph yourself before running, or run without `--skip_start` and let the script cycle through graphs.)

4. **Merge only** (no Neo4j; use existing per-graph files and print table):
   ```bash
   .venv/bin/python Text2CypherDataset4/run_one_graph_at_a_time.py --merge_only
   ```

## Output table

The script prints a table like:

| LLM        | Total queries | Exact match   | Execution correct | Execution accuracy % |
|------------|---------------|---------------|-------------------|----------------------|
| codellama  | 2,348         | 181 (7.71%)   | …                 | …%                   |
| gpt4o-mini | 2,348         | 180 (7.67%)   | …                 | …%                   |
| mistral    | 2,348         | 150 (6.39%)   | …                 | …%                   |
| llama      | 2,348         | 178 (7.58%)   | …                 | …%                   |

Execution accuracy should be **≥ exact match %** (every exact match is also execution correct). With `--empty_result_is_wrong`, overall accuracy may be lower than before and more in line with “correct only when same result.”
