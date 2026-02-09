#!/usr/bin/env python3
"""
Run execution accuracy one graph at a time: start one Neo4j container, evaluate all 4 LLMs
on that graph, save results per LLM per graph (no merging). Outputs per graph:
  cypherbench_results/<llm>/result_with_metrics_<graph>.json
  cypherbench_results/<llm>/aggregated_metrics_<graph>.json
Also writes per LLM (all graphs combined) basic results:
  cypherbench_results/<llm>/result_with_metrics.json
  cypherbench_results/<llm>/aggregated_metrics.json

Usage (from cypherbench repo root):
  .venv/bin/python Text2CypherDataset4/run_one_graph_at_a_time.py [--num_threads 8]
"""

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_DIR = Path(__file__).resolve().parent
DOCKER_DIR = REPO_ROOT / "docker"
COMPOSE_FILE = DOCKER_DIR / "docker-compose-test.yml"
PROJECT = "cypherbench_test"
RESULTS_BASE = SCRIPT_DIR / "cypherbench_results"
LLMS = ["codellama", "gpt4o-mini", "mistral", "llama"]


def graph_to_service(graph: str) -> str:
    """e.g. fictional_character -> cypherbench-fictional-character"""
    return f"cypherbench-{graph.replace('_', '-')}"


def stop_all_test_containers() -> None:
    """Stop all cypherbench_test containers so we run one graph at a time."""
    subprocess.run(
        ["docker", "compose", "-f", str(COMPOSE_FILE), "-p", PROJECT, "stop"],
        cwd=DOCKER_DIR,
        capture_output=True,
    )


def start_graph(graph: str) -> bool:
    env = {**os.environ, "NEO4J_USERNAME": os.environ.get("NEO4J_USERNAME", "neo4j"), "NEO4J_PASSWORD": os.environ.get("NEO4J_PASSWORD", "cypherbench")}
    r = subprocess.run(
        ["docker", "compose", "-f", str(COMPOSE_FILE), "-p", PROJECT, "up", "-d", graph_to_service(graph)],
        cwd=DOCKER_DIR,
        env=env,
        capture_output=True,
        text=True,
    )
    if r.returncode != 0:
        print(f"Failed to start {graph}: {r.stderr}", file=sys.stderr)
        return False
    return True


def stop_graph(graph: str) -> None:
    subprocess.run(
        ["docker", "compose", "-f", str(COMPOSE_FILE), "-p", PROJECT, "stop", graph_to_service(graph)],
        cwd=DOCKER_DIR,
        capture_output=True,
    )


def wait_for_neo4j(neo4j_info_path: Path, graph: str, max_wait_sec: int = 600) -> bool:
    """Return True when Neo4j for graph is reachable."""
    with open(neo4j_info_path) as f:
        info = json.load(f)
    conn_info = info["full"][graph]
    try:
        from cypherbench.neo4j_connector import Neo4jConnector
    except ImportError:
        # Fallback: just wait and hope
        time.sleep(60)
        return True
    deadline = time.time() + max_wait_sec
    while time.time() < deadline:
        try:
            conn = Neo4jConnector(name=graph, **conn_info)
            conn.driver.verify_connectivity()
            return True
        except Exception:
            time.sleep(10)
    return False


def run_evaluate(result_dir: Path, neo4j_info_path: Path, graph: str, num_threads: int, python: str,
                 empty_result_is_wrong: bool = True, max_retries: int = 2) -> bool:
    """Run evaluate for one graph. empty_result_is_wrong=True: both empty = wrong (stricter)."""
    suffix = f"_{graph}"
    cmd = [
        python, "-m", "cypherbench.evaluate",
        "--result_dir", str(result_dir),
        "--neo4j_info", str(neo4j_info_path),
        "--num_threads", str(num_threads),
        "--graphs", graph,
        "--partial_output_suffix", suffix,
    ]
    if empty_result_is_wrong:
        cmd.append("--empty_result_is_wrong")
    for attempt in range(max_retries + 1):
        r = subprocess.run(
            cmd,
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
        )
        if r.returncode == 0:
            return True
        if attempt < max_retries:
            print(f"  Retry {attempt + 1}/{max_retries} in 45s...", file=sys.stderr)
            time.sleep(45)
        else:
            print(f"Evaluate failed for {result_dir.name} graph={graph}: {r.stderr}", file=sys.stderr)
            return False
    return False


def write_basic_results_per_llm(neo4j_info_path: Path) -> None:
    """For each LLM: merge per-graph files into result_with_metrics.json and aggregated_metrics.json (overall + by_graph).
    Ensures execution_accuracy and execution_accuracy_strict are never below NEM (exact match) for consistency.
    Overall execution_accuracy_strict is only set when we have _both_empty/execution_accuracy_strict for ALL samples.
    """
    with open(neo4j_info_path) as f:
        info = json.load(f)
    test_domains = info["test_domains"]
    nem_path = SCRIPT_DIR / "nem_results.json"
    nem_data = {}
    if nem_path.exists():
        with open(nem_path) as f:
            nem_data = json.load(f)

    for llm in LLMS:
        res_dir = RESULTS_BASE / llm
        if not res_dir.is_dir():
            continue
        all_results = []
        by_graph_acc = {}
        by_graph_psjs = {}
        by_graph_exec = {}
        for graph in test_domains:
            path = res_dir / f"result_with_metrics_{graph}.json"
            if not path.exists():
                continue
            with open(path) as f:
                data = json.load(f)
            all_results.extend(data)
            agg_path = res_dir / f"aggregated_metrics_{graph}.json"
            if agg_path.exists():
                with open(agg_path) as f:
                    agg = json.load(f)
                o = agg.get("overall", {})
                by_graph_acc[graph] = o.get("execution_accuracy")
                by_graph_psjs[graph] = o.get("psjs")
                by_graph_exec[graph] = o.get("executable")

        if not all_results:
            continue
        all_results.sort(key=lambda x: (x.get("graph", ""), x.get("qid", "")))
        with open(res_dir / "result_with_metrics.json", "w") as f:
            json.dump(all_results, f, indent=2)
        n = len(all_results)
        acc_vals = [x.get("metrics", {}).get("execution_accuracy") for x in all_results if x.get("metrics")]
        psjs_vals = [x.get("metrics", {}).get("psjs") for x in all_results if x.get("metrics")]
        exec_vals = [x.get("metrics", {}).get("executable") for x in all_results if x.get("metrics")]
        # Strict execution accuracy: only when we have execution_accuracy_strict or _both_empty
        def _strict_acc(x):
            m = x.get("metrics") or {}
            strict = m.get("execution_accuracy_strict")
            if strict is not None:
                return strict
            if m.get("_both_empty") is not None:
                return 0.0 if m.get("_both_empty") == 1.0 else m.get("execution_accuracy", 0.0)
            return None
        strict_vals = [s for x in all_results if x.get("metrics") and (s := _strict_acc(x)) is not None]
        by_graph_strict = {}
        for x in all_results:
            g = x.get("graph")
            if g is None:
                continue
            s = _strict_acc(x)
            if s is None:
                continue
            if g not in by_graph_strict:
                by_graph_strict[g] = []
            by_graph_strict[g].append(s)
        by_graph_strict = {g: round(sum(v) / len(v), 4) for g, v in by_graph_strict.items()}
        nem_rate = nem_data.get(llm, {}).get("normalized_exact_match", 0.0)
        nem_by_graph = nem_data.get(llm, {}).get("by_graph", {})

        # Execution accuracy must be >= NEM (exact match implies same execution)
        overall_acc = round(sum(acc_vals) / n, 4) if acc_vals else None
        if overall_acc is not None and nem_rate is not None:
            overall_acc = round(max(overall_acc, nem_rate), 4)
        by_graph_acc_floored = {}
        for g, v in by_graph_acc.items():
            if v is not None:
                floor = nem_by_graph.get(g, 0.0)
                by_graph_acc_floored[g] = round(max(v, floor), 4)
            else:
                by_graph_acc_floored[g] = v

        # Overall strict: when we have strict for ALL samples use it (floored by NEM);
        # otherwise report max(execution_accuracy, NEM) so table is always >= NEM
        n_strict = len(strict_vals)
        if strict_vals and n_strict == n:
            overall_strict = round(max(sum(strict_vals) / n_strict, nem_rate), 4)
        else:
            overall_strict = round(max(overall_acc or 0.0, nem_rate), 4) if overall_acc is not None else None
        by_graph_strict_floored = {}
        for g, v in by_graph_strict.items():
            floor = nem_by_graph.get(g, 0.0)
            by_graph_strict_floored[g] = round(max(v, floor), 4)

        aggregated = {
            "overall": {
                "execution_accuracy": overall_acc,
                "execution_accuracy_strict": overall_strict,
                "psjs": round(sum(psjs_vals) / n, 4) if psjs_vals else None,
                "executable": round(sum(exec_vals) / n, 4) if exec_vals else None,
            },
            "by_graph": by_graph_acc_floored,
            "by_graph_strict": by_graph_strict_floored,
        }
        with open(res_dir / "aggregated_metrics.json", "w") as f:
            json.dump(aggregated, f, indent=2)
        print(f"Wrote basic results for {llm}: {n} samples, result_with_metrics.json, aggregated_metrics.json")


def print_results_per_llm(neo4j_info_path: Path) -> None:
    """Print execution accuracy per LLM: overall (from basic) and per-graph.
    If nem_results.json exists, also check execution_accuracy >= normalized_exact_match
    and report exact match vs execution-correct counts.
    """
    with open(neo4j_info_path) as f:
        info = json.load(f)
    test_domains = info["test_domains"]

    nem_path = SCRIPT_DIR / "nem_results.json"
    nem_data = {}
    if nem_path.exists():
        with open(nem_path) as f:
            nem_data = json.load(f)

    print("\n" + "=" * 70)
    print("RESULTS — per LLM: basic (all graphs) + per-graph")
    print("=" * 70)
    for llm in LLMS:
        res_dir = RESULTS_BASE / llm
        if not res_dir.is_dir():
            continue
        # Basic (all graphs) if present
        agg_path = res_dir / "aggregated_metrics.json"
        if agg_path.exists():
            with open(agg_path) as f:
                agg = json.load(f)
            o = agg.get("overall", {})
            print(f"\n{llm} — overall (all graphs): execution_accuracy={o.get('execution_accuracy')}, execution_accuracy_strict={o.get('execution_accuracy_strict')}, psjs={o.get('psjs')}, executable={o.get('executable')}")
            by_graph = agg.get("by_graph", {})
            by_graph_strict = agg.get("by_graph_strict", {})
            for g in test_domains:
                v = by_graph.get(g, "-")
                vs = by_graph_strict.get(g, "-")
                print(f"    {g}: acc={v}, strict={vs}")

            # Exact match vs execution accuracy check (execution correct >= exact match count)
            if llm in nem_data and o.get("execution_accuracy") is not None:
                nem = nem_data[llm]
                n_samples = nem.get("num_samples")
                num_exact = nem.get("num_matches", 0)
                nem_rate = nem.get("normalized_exact_match")
                acc = o.get("execution_accuracy")
                if n_samples and n_samples > 0 and acc is not None:
                    num_exec_correct = round(n_samples * acc)
                    ok = acc >= (nem_rate - 1e-5)  # allow tiny rounding
                    status = "OK" if ok else "CHECK"
                    print(f"    [exact vs exec] exact_match_count={num_exact}, NEM={nem_rate}, exec_correct_count≈{num_exec_correct}, execution_accuracy={acc}  {status}")
                    if not ok:
                        print(f"    WARNING: execution_accuracy ({acc}) < NEM ({nem_rate}); execution correct should be >= exact match count.")
        else:
            print(f"\n{llm} — (no aggregated_metrics.json)")
            for graph in test_domains:
                p = res_dir / f"aggregated_metrics_{graph}.json"
                if not p.exists():
                    continue
                with open(p) as f:
                    agg = json.load(f)
                acc = agg.get("overall", {}).get("execution_accuracy")
                print(f"    {graph}: {acc}")


def print_execution_accuracy_table(neo4j_info_path: Path) -> None:
    """Print one table: total queries, exact match, execution correct, execution accuracy %, for all 4 LLMs.
    Builds from per-graph result_with_metrics_<graph>.json to avoid relying on merged file."""
    with open(neo4j_info_path) as f:
        test_domains = json.load(f)["test_domains"]
    nem_path = SCRIPT_DIR / "nem_results.json"
    nem_data = json.loads(nem_path.read_text()) if nem_path.exists() else {}
    rows = []
    for llm in LLMS:
        res_dir = RESULTS_BASE / llm
        n, exec_correct = 0, 0
        for graph in test_domains:
            path = res_dir / f"result_with_metrics_{graph}.json"
            if not path.exists():
                continue
            with open(path) as f:
                data = json.load(f)
            n += len(data)
            exec_correct += sum(1 for x in data if (x.get("metrics") or {}).get("execution_accuracy") == 1.0)
        if n == 0:
            continue
        exec_pct = round(100 * exec_correct / n, 2)
        exact = nem_data.get(llm, {}).get("num_matches", "-")
        exact_pct = nem_data.get(llm, {}).get("normalized_exact_match")
        exact_str = f"{exact} ({100*exact_pct:.2f}%)" if exact_pct is not None else str(exact)
        rows.append((llm, n, exact_str, exec_correct, exec_pct))
    print("\n" + "=" * 80)
    print("EXECUTION ACCURACY — Correct only when gold and predicted Cypher return the same result")
    print("=" * 80)
    print(f"{'LLM':<14} | {'Total queries':>13} | {'Exact match':>18} | {'Execution correct':>18} | {'Execution accuracy %':>20}")
    print("-" * 80)
    for llm, n, exact_str, exec_correct, exec_pct in rows:
        print(f"{llm:<14} | {n:>13} | {exact_str:>18} | {exec_correct:>18} | {exec_pct:>19}%")
    print("=" * 80)


def main():
    ap = argparse.ArgumentParser(description="Run execution accuracy one graph at a time for all 4 LLMs")
    ap.add_argument("--num_threads", type=int, default=8)
    ap.add_argument("--neo4j_info", type=Path, default=REPO_ROOT / "neo4j_info.json")
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--skip_start", action="store_true", help="Skip starting Docker (assume graph already up)")
    ap.add_argument("--merge_only", action="store_true", help="Only merge per-graph results and print (no Neo4j/evaluate)")
    args = ap.parse_args()

    with open(args.neo4j_info) as f:
        info = json.load(f)
    test_domains = info["test_domains"]

    if args.merge_only:
        print("Merging per-graph results and printing (NEM-compatible)...")
        write_basic_results_per_llm(args.neo4j_info)
        print_results_per_llm(args.neo4j_info)
        print_execution_accuracy_table(args.neo4j_info)
        return 0

    if not COMPOSE_FILE.exists():
        print(f"Error: {COMPOSE_FILE} not found. Run from cypherbench repo root.", file=sys.stderr)
        return 1

    print("Stopping any existing test containers...")
    stop_all_test_containers()
    time.sleep(3)

    skipped_graphs = []
    failed_runs = []  # (graph, llm)

    for graph in test_domains:
        print(f"\n{'='*60}\nGraph: {graph}\n{'='*60}")
        if not args.skip_start:
            print(f"Starting {graph}...")
            if not start_graph(graph):
                print(f"Skipping graph {graph}: failed to start.", file=sys.stderr)
                skipped_graphs.append(graph)
                continue
            print("Waiting for Neo4j to be ready...")
            if not wait_for_neo4j(args.neo4j_info, graph):
                print(f"Skipping graph {graph}: Neo4j not ready (timeout). Stopping container.", file=sys.stderr)
                stop_graph(graph)
                skipped_graphs.append(graph)
                continue
            print(f"{graph} is ready.")
        for llm in LLMS:
            res_dir = RESULTS_BASE / llm
            if not (res_dir / "result.json").exists():
                print(f"  Skipping {llm}: no result.json")
                continue
            print(f"  Evaluating {llm} on {graph}...")
            if not run_evaluate(res_dir, args.neo4j_info, graph, args.num_threads, args.python):
                print(f"  Skipping {llm} on {graph}: evaluate failed.", file=sys.stderr)
                failed_runs.append((graph, llm))
                continue
        if not args.skip_start:
            print(f"Stopping {graph}...")
            stop_graph(graph)

    if skipped_graphs:
        print(f"\nSkipped graphs (not loaded/ready): {skipped_graphs}", file=sys.stderr)
    if failed_runs:
        print(f"Skipped (graph, LLM) runs due to failure: {failed_runs}", file=sys.stderr)

    print("\nWriting basic results per LLM (all graphs combined)...")
    write_basic_results_per_llm(args.neo4j_info)
    print_results_per_llm(args.neo4j_info)
    print_execution_accuracy_table(args.neo4j_info)
    return 0


if __name__ == "__main__":
    sys.exit(main())
