#!/bin/bash
# Convert all Text2CypherDataset4 JSONL files to CypherBench result format.
# Then print exact commands to run cypherbench.evaluate for execution accuracy.
#
# Usage:
#   ./run_convert_and_eval.sh [cypherbench_repo_path]
#   If cypherbench_repo_path is omitted, only conversion is run and commands are printed.
#
# Prerequisites:
#   - CypherBench repo cloned and Neo4j test graphs deployed (see EXECUTION_ACCURACY_README.md)
#   - Cypher2Text pruned_schema at util6/Cypher2TextDataset4/pruned_schema

set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# Repo root (parent of util6)
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"
CYPHER2TEXT_DIR="${CYPHER2TEXT_DIR:-$PROJECT_ROOT/util6/Cypher2TextDataset4/pruned_schema}"
OUT_BASE="${OUT_BASE:-$SCRIPT_DIR/cypherbench_results}"
CYPHERBENCH_REPO="${1:-}"

if [[ ! -d "$CYPHER2TEXT_DIR" ]]; then
  echo "Error: Cypher2Text pruned_schema not found at $CYPHER2TEXT_DIR"
  exit 1
fi

mkdir -p "$OUT_BASE"
PYTHON="${PYTHON:-python3}"

# Find latest JSONL per source (from_codellama, from_gpt4o-mini, etc.)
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
    --cypher2text-dir "$CYPHER2TEXT_DIR" \
    --output-dir "$out_dir"
  echo ""
done

echo "---"
echo "To get execution accuracy, run from the CypherBench repo:"
echo ""
for dir in "$OUT_BASE"/*/; do
  [[ -d "$dir" ]] || continue
  if [[ -f "${dir}result.json" ]]; then
    name=$(basename "$dir")
    echo "  # $name"
    echo "  python -m cypherbench.evaluate --result_dir $(realpath "$dir") --neo4j_info neo4j_info.json --num_threads 8"
    echo ""
  fi
done

if [[ -n "$CYPHERBENCH_REPO" && -d "$CYPHERBENCH_REPO" ]]; then
  echo "Running cypherbench.evaluate for each result dir..."
  cd "$CYPHERBENCH_REPO"
  for dir in "$OUT_BASE"/*/; do
    [[ -d "$dir" ]] || continue
    [[ -f "${dir}result.json" ]] || continue
    name=$(basename "$dir")
    echo "=== $name ==="
    python -m cypherbench.evaluate --result_dir "$(realpath "$dir")" --neo4j_info neo4j_info.json --num_threads 8 || true
  done
else
  echo "To run evaluation, pass the CypherBench repo path: ./run_convert_and_eval.sh /path/to/cypherbench"
fi
