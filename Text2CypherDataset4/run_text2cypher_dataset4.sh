#!/bin/bash
# Run Text2Cypher (util8) on Cypher2TextDataset4 pruned_schema translations.
# Usage:
#   ./run_text2cypher_dataset4.sh [max_samples] [source1 source2 ...]
#   max_samples=10 for test; 0 = full dataset. Optional sources: codellama, gpt4o-mini, mistral, llama (default: all).
# Examples:
#   ./run_text2cypher_dataset4.sh 10
#   ./run_text2cypher_dataset4.sh 0 codellama gpt4o-mini mistral
#   ./run_text2cypher_dataset4.sh 0    # full run, all sources

set -e
CYPHER2TEXT_DIR="/home/ubuntu/util6/Cypher2TextDataset4/pruned_schema"
OUTPUT_BASE="/home/ubuntu/util6/Text2CypherDataset4"
SCRIPT="/home/ubuntu/util8/Text2Cypher_util8.py"
MAX_SAMPLES="${1:-10}"
shift || true
FILTER_NAMES=("$@")
# Use project venv if present (same as util8/run_text2cypher.sh)
VENV_PYTHON="${VENV_PYTHON:-/home/ubuntu/venv/bin/python3}"
if [[ -x "$VENV_PYTHON" ]]; then
  PYTHON="$VENV_PYTHON"
else
  PYTHON="python3"
fi

mkdir -p "$OUTPUT_BASE"
for f in "$CYPHER2TEXT_DIR"/Hybrid_*.jsonl; do
  [ -f "$f" ] || continue
  base=$(basename "$f" .jsonl)
  # Hybrid_llama_pruned_schema_translations_20260206_082429 -> llama
  name=$(echo "$base" | sed 's/^Hybrid_//' | sed 's/_pruned_schema_translations_[0-9_]*$//')
  if [[ ${#FILTER_NAMES[@]} -gt 0 ]]; then
    found=0
    for want in "${FILTER_NAMES[@]}"; do [[ "$want" == "$name" ]] && { found=1; break; } done
    [[ $found -eq 0 ]] && continue
  fi
  out_dir="$OUTPUT_BASE/from_$name"
  echo "=== Text2Cypher for source '$name' (input: $(basename "$f"), max_samples=$MAX_SAMPLES) ==="
  "$PYTHON" "$SCRIPT" --input-jsonl "$f" --output-dir "$out_dir" --max-samples "$MAX_SAMPLES"
  echo ""
done
echo "All requested datasets done."
