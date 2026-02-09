#!/bin/bash
# Run execution accuracy on a cloud VM: start Neo4j test graphs, run pipeline (one graph
# at a time, strict "both empty = wrong"), then pack results for download.
# Usage: from cypherbench repo root:  bash Text2CypherDataset4/run_on_cloud.sh

set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$REPO_ROOT"

export NEO4J_USERNAME="${NEO4J_USERNAME:-neo4j}"
export NEO4J_PASSWORD="${NEO4J_PASSWORD:-cypherbench}"

echo "=== Starting Neo4j test graphs ==="
cd docker && bash start_neo4j_test.sh && cd ..
echo "Waiting 120s for Neo4j to begin..."
sleep 120
echo "=== Neo4j status ==="
python scripts/print_db_status.py || true

echo ""
echo "=== Running execution accuracy (one graph at a time, strict: both empty = wrong) ==="
.venv/bin/python Text2CypherDataset4/run_one_graph_at_a_time.py --num_threads 4

echo ""
echo "=== Packing results ==="
ARCHIVE="cypherbench_results_$(date +%Y%m%d_%H%M).tar.gz"
tar czvf "$ARCHIVE" \
  Text2CypherDataset4/cypherbench_results \
  Text2CypherDataset4/EXECUTION_ACCURACY_STRICT_RESULTS.md \
  Text2CypherDataset4/EXECUTION_ACCURACY_SCORES.md 2>/dev/null || \
tar czvf "$ARCHIVE" Text2CypherDataset4/cypherbench_results
echo ""
echo "Done. Results in $REPO_ROOT/$ARCHIVE"
echo "Download to your Mac: scp USER@THIS_VM:$(pwd)/$ARCHIVE ."
