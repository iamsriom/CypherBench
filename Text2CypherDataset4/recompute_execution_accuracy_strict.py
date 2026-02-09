#!/usr/bin/env python3
"""
Recompute execution accuracy with the stricter rule (both empty = wrong) from existing
result_with_metrics.json — no Neo4j needed.

Use this after you have run evaluate at least once (with Neo4j); that run stores
_both_empty per sample. Then you can get stricter aggregates anytime by running:
  python Text2CypherDataset4/recompute_execution_accuracy_strict.py

If your result_with_metrics.json was produced before _both_empty was stored, this
script will tell you. Run evaluate once with Neo4j to populate it, then re-run this.
"""

import json
import argparse
from pathlib import Path
from collections import defaultdict


def avg_and_round(nums, n=4):
    return round(sum(nums) / len(nums), n) if nums else 0.0


def aggregate(pairs):
    by_key = defaultdict(list)
    for k, v in pairs:
        by_key[k].append(v)
    return {k: avg_and_round(v) for k, v in by_key.items()}


def main():
    ap = argparse.ArgumentParser(description="Recompute execution accuracy with both_empty=wrong from result_with_metrics (no Neo4j)")
    ap.add_argument("--result_dir", type=Path, action="append", default=None,
                    help="Directory containing result_with_metrics.json (default: all cypherbench_results/*)")
    ap.add_argument("-o", "--output_suffix", default="_strict",
                    help="Write aggregated_metrics<SUFFIX>.json (default: _strict)")
    args = ap.parse_args()

    if args.result_dir:
        dirs = [d for d in args.result_dir if (d / "result_with_metrics.json").exists()]
    else:
        base = Path(__file__).resolve().parent / "cypherbench_results"
        dirs = sorted([d for d in base.iterdir() if d.is_dir() and (d / "result_with_metrics.json").exists()])

    if not dirs:
        print("No result_with_metrics.json found.")
        return 1

    for res_dir in dirs:
        path = res_dir / "result_with_metrics.json"
        with open(path) as f:
            data = json.load(f)

        def get_strict_acc(x):
            m = x.get("metrics") or {}
            strict = m.get("execution_accuracy_strict")
            if strict is not None:
                return strict
            both_empty = m.get("_both_empty")
            if both_empty is not None:
                return 0.0 if both_empty == 1.0 else m.get("execution_accuracy", 0.0)
            return None

        strict_acc = []
        by_graph = defaultdict(list)
        for x in data:
            s = get_strict_acc(x)
            if s is None:
                break
            strict_acc.append(s)
            g = x.get("graph")
            if g is not None:
                by_graph[g].append(s)
        if len(strict_acc) != len(data):
            print(f"[{res_dir.name}] No _both_empty or execution_accuracy_strict in {path.name}. Run evaluate once with Neo4j to populate it, then re-run this script.")
            continue

        n = len(strict_acc)
        overall_strict = avg_and_round(strict_acc)
        by_graph_strict = {k: avg_and_round(v) for k, v in sorted(by_graph.items())}
        n_both_empty = sum(1 for x in data if x.get("metrics", {}).get("_both_empty") == 1.0)
        n_downgraded = sum(1 for x in data if x.get("metrics", {}).get("execution_accuracy") == 1.0 and x.get("metrics", {}).get("_both_empty") == 1.0)

        out = {
            "overall": {"execution_accuracy": avg_and_round([x.get("metrics", {}).get("execution_accuracy", 0) for x in data]), "execution_accuracy_strict": overall_strict},
            "by_graph": by_graph_strict,
            "_note": "execution_accuracy_strict: both_empty treated as wrong (no Neo4j re-run)",
            "_num_samples": n,
            "_num_both_empty": n_both_empty,
            "_num_downgraded_to_zero": n_downgraded,
        }

        out_path = res_dir / f"aggregated_metrics{args.output_suffix}.json"
        with open(out_path, "w") as f:
            json.dump(out, f, indent=2)
        print(f"[{res_dir.name}] Wrote {out_path}")
        print(f"  execution_accuracy (stricter): {overall_strict:.4f}  (downgraded {n_downgraded} both-empty samples)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
