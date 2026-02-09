#!/usr/bin/env python3
"""Print final execution accuracy results as tables from cypherbench_results/*/aggregated_metrics.json and result_with_metrics.json."""
import json
from pathlib import Path

def main():
    base = Path(__file__).parent / "cypherbench_results"
    if not base.exists():
        print(f"Not found: {base}")
        return

    # Collect overall + counts per LLM
    llms = []
    for d in sorted(base.iterdir()):
        if not d.is_dir():
            continue
        agg_path = d / "aggregated_metrics.json"
        res_path = d / "result_with_metrics.json"
        if not agg_path.exists():
            continue
        with open(agg_path) as f:
            agg = json.load(f)
        total = 0
        correct = 0
        if res_path.exists():
            with open(res_path) as f:
                data = json.load(f)
            total = len(data)
            correct = sum(1 for x in data if x.get("metrics", {}).get("execution_accuracy") == 1.0)
        overall = agg.get("overall", {})
        llms.append({
            "name": d.name,
            "exec_acc": overall.get("execution_accuracy"),
            "psjs": overall.get("psjs"),
            "executable": overall.get("executable"),
            "total": total,
            "correct": correct,
            "wrong": total - correct,
            "by_graph": agg.get("by_graph", {}),
        })

    # Overall table
    print("=" * 80)
    print("OVERALL METRICS")
    print("=" * 80)
    print(f"{'LLM':<14} {'Execution accuracy':<20} {'PSJS':<10} {'Executable':<12} {'Total':<8} {'Correct':<10} {'Not correct':<12}")
    print("-" * 80)
    for m in llms:
        ea = m["exec_acc"] if m["exec_acc"] is not None else "N/A"
        psjs = m["psjs"] if m["psjs"] is not None else "N/A"
        ex = m["executable"] if m["executable"] is not None else "N/A"
        if isinstance(ea, float):
            ea = f"{ea:.4f}"
        if isinstance(psjs, float):
            psjs = f"{psjs:.4f}"
        if isinstance(ex, float):
            ex = f"{ex:.4f}"
        print(f"{m['name']:<14} {ea:<20} {psjs:<10} {ex:<12} {m['total']:<8} {m['correct']:<10} {m['wrong']:<12}")
    print()

    # By-graph table (execution accuracy)
    graphs = set()
    for m in llms:
        graphs.update(m["by_graph"].keys())
    graphs = sorted(graphs)

    print("=" * 80)
    print("EXECUTION ACCURACY BY GRAPH")
    print("=" * 80)
    header = f"{'Graph':<22} " + " ".join(f"{m['name']:<12}" for m in llms)
    print(header)
    print("-" * len(header))
    for g in graphs:
        row = f"{g:<22} "
        for m in llms:
            v = m["by_graph"].get(g)
            s = "-" if v is None else f"{v:.4f}"
            row += f"{s:<12} "
        print(row)
    print()
    print("(Blank = graph not in merged results for that LLM)")


if __name__ == "__main__":
    main()
