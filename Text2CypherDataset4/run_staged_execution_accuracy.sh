#!/bin/bash
# Run execution accuracy in staged mode: one graph at a time.
# Start graph -> evaluate -> save partial results -> stop graph -> next.
# Processes all 4 LLMs (codellama, gpt4o-mini, mistral, llama).
#
# Prerequisites: benchmark cloned, graph data pulled (git lfs pull), cypherbench installed.
#
# Usage: ./run_staged_execution_accuracy.sh [num_threads]
#   Default num_threads=4

set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
NUM_THREADS="${1:-4}"

# Stop any running CypherBench containers so we start fresh
echo "Stopping any running CypherBench containers..."
cd "$REPO_ROOT/docker"
docker compose -f docker-compose-test.yml -p cypherbench_test down 2>/dev/null || true

cd "$REPO_ROOT"
if [[ -d .venv ]]; then
  source .venv/bin/activate
else
  echo "Warning: .venv not found, using system python"
fi

echo "Running staged evaluation (one graph at a time) for all LLMs..."
echo "Num threads: $NUM_THREADS"
echo ""

python "$SCRIPT_DIR/evaluate_staged.py" --num_threads "$NUM_THREADS"

echo ""
echo "Execution accuracy scores:"
for dir in "$SCRIPT_DIR/cypherbench_results"/*/; do
  agg="${dir}aggregated_metrics.json"
  if [[ -f "$agg" ]]; then
    name=$(basename "$dir")
    acc=$(python3 -c "import json; d=json.load(open('$agg')); print(d.get('overall',{}).get('execution_accuracy','N/A'))" 2>/dev/null || echo "N/A")
    echo "  $name: $acc"
  fi
done
