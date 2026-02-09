#!/bin/bash
# Run execution accuracy for all 4 LLMs (codellama, gpt4o-mini, mistral, llama).
#
# Prerequisites:
#   1. Clone CypherBench benchmark: git clone https://huggingface.co/datasets/megagonlabs/cypherbench benchmark
#   2. Deploy Neo4j test graphs: cd docker && bash start_neo4j_test.sh
#   3. pip install -e .
#
# Usage:
#   ./run_execution_accuracy.sh [num_threads]
#   Default num_threads=8

set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
BENCHMARK_PATH="${BENCHMARK_PATH:-$REPO_ROOT/benchmark/test.json}"
OUT_BASE="${OUT_BASE:-$SCRIPT_DIR/cypherbench_results}"
NUM_THREADS="${1:-8}"
PYTHON="${PYTHON:-python3}"

if [[ ! -f "$BENCHMARK_PATH" ]]; then
  echo "Error: CypherBench benchmark/test.json not found at $BENCHMARK_PATH"
  echo "Clone it with: git clone https://huggingface.co/datasets/megagonlabs/cypherbench benchmark"
  exit 1
fi

mkdir -p "$OUT_BASE"

# Convert each LLM's JSONL to CypherBench result format
for dir in "$SCRIPT_DIR"/from_*/; do
  [[ -d "$dir" ]] || continue
  name=$(basename "$dir" | sed 's/^from_//')
  latest=$(ls -t "$dir"/Text2Cypher_*.jsonl 2>/dev/null | head -1)
  if [[ -z "$latest" ]]; then
    echo "Skipping $name: no Text2Cypher_*.jsonl found"
    continue
  fi
  out_dir="$OUT_BASE/$name"
  echo "Converting $name -> $out_dir"
  "$PYTHON" "$SCRIPT_DIR/convert_to_cypherbench_result.py" \
    --text2cypher-jsonl "$latest" \
    --benchmark-path "$BENCHMARK_PATH" \
    --output-dir "$out_dir"
  echo ""
done

# Run cypherbench.evaluate for each result dir
cd "$REPO_ROOT"
for dir in "$OUT_BASE"/*/; do
  [[ -d "$dir" ]] || continue
  [[ -f "${dir}/result.json" ]] || continue
  name=$(basename "$dir")
  echo "=== Evaluating $name ==="
  python -m cypherbench.evaluate \
    --result_dir "$(realpath "$dir")" \
    --neo4j_info neo4j_info.json \
    --num_threads "$NUM_THREADS" || true
  echo ""
done

echo "---"
echo "Execution accuracy scores:"
for dir in "$OUT_BASE"/*/; do
  [[ -d "$dir" ]] || continue
  agg="${dir}/aggregated_metrics.json"
  if [[ -f "$agg" ]]; then
    name=$(basename "$dir")
    acc=$(python3 -c "import json; d=json.load(open('$agg')); print(d.get('overall',{}).get('execution_accuracy','N/A'))" 2>/dev/null || echo "N/A")
    echo "  $name: $acc"
  fi
done
