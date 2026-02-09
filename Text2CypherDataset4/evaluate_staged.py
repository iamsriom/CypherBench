#!/usr/bin/env python3
"""
Staged execution accuracy: run evaluation one graph at a time to reduce memory.
Load graph -> run eval -> save partial results -> stop container -> repeat for next graph.
Then merge partial results into final aggregated_metrics.json.

Usage:
  python evaluate_staged.py [--num_threads 4]
  (run from cypherbench repo root; expects Text2CypherDataset4/cypherbench_results/<llm>/)

Live progress: run in a terminal (not redirected). You'll see [LLM/graph] progress and a
tqdm bar for each graph's sample evaluation.
"""

import argparse
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

# Order: smallest graphs first to minimize memory (based on simplekg file sizes)
GRAPH_ORDER = [
    'flight_accident',   # ~1.2MB
    'nba',              # ~6.5MB
    'fictional_character',  # ~18MB
    'company',          # ~219MB
    'movie',            # ~530MB
    'geography',        # ~349MB
    'politics',         # ~694MB
]

RETURN_PATTERN_MAPPING = {
    "n_name": "n_name",
    "n_prop": "n_prop_combined",
    "n_name_prop": "n_prop_combined",
    "n_prop_distinct": "n_prop_combined",
    "n_prop_array_distinct": "n_prop_combined",
    "n_order_by": "n_order_by",
    "n_argmax": "n_argmax",
    "n_where": "n_where",
    "n_agg": "n_agg",
    "n_group_by": "n_group_by",
}


def wait_for_neo4j(graph: str, neo4j_info: dict, timeout_sec: int = 600, poll_interval: int = 15) -> bool:
    """Poll until Neo4j for graph is reachable."""
    info = neo4j_info['full'][graph]
    host, port = info['host'], info['port']
    uri = f"bolt://{host}:{port}"
    start = time.time()
    while time.time() - start < timeout_sec:
        try:
            import neo4j
            driver = neo4j.GraphDatabase.driver(uri, auth=(info['username'], info['password']))
            driver.verify_connectivity()
            driver.close()
            return True
        except Exception:
            time.sleep(poll_interval)
    return False


def merge_partial_results(result_dir: Path, graph_order: list) -> tuple[list, dict]:
    """Merge result_with_metrics_<graph>.json files into one, recompute aggregated metrics."""
    qid2item = {}
    for graph in graph_order:
        path = result_dir / f'result_with_metrics_{graph}.json'
        if not path.exists():
            continue
        with open(path) as f:
            items = json.load(f)
        for item in items:
            qid = item.get('qid')
            if qid:
                qid2item[qid] = item

    merged = list(qid2item.values())
    if not merged:
        return merged, {}

    def avg_and_round(nums, n=4):
        return round(sum(nums) / len(nums), n) if nums else math.nan

    def aggregate(results):
        res = {}
        for key, value in results:
            if key not in res:
                res[key] = []
            res[key].append(value)
        for key, values in res.items():
            res[key] = avg_and_round(values)
        return res

    metric_for_agg = 'execution_accuracy'
    metrics = ['execution_accuracy', 'psjs', 'executable']

    aggregated = {}
    aggregated['overall'] = {}
    for m in metrics:
        vals = [item.get('metrics', {}).get(m) for item in merged if item.get('metrics', {}).get(m) is not None]
        aggregated['overall'][m] = avg_and_round(vals) if vals else math.nan

    aggregated['by_graph'] = aggregate([
        (item['graph'], item.get('metrics', {}).get(metric_for_agg))
        for item in merged if item.get('metrics', {}).get(metric_for_agg) is not None
    ])
    aggregated['by_match'] = aggregate([
        (item.get('from_template', {}).get('match_category', ''), item.get('metrics', {}).get(metric_for_agg))
        for item in merged if item.get('metrics', {}).get(metric_for_agg) is not None
    ])
    aggregated['by_return'] = aggregate([
        (RETURN_PATTERN_MAPPING.get(item.get('from_template', {}).get('return_pattern_id', ''), ''), item.get('metrics', {}).get(metric_for_agg))
        for item in merged
        if item.get('from_template', {}).get('return_pattern_id') in RETURN_PATTERN_MAPPING
        and item.get('metrics', {}).get(metric_for_agg) is not None
    ])

    return merged, aggregated


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--result_dirs', nargs='+', default=None,
                    help='Result dirs to evaluate (default: all in Text2CypherDataset4/cypherbench_results/)')
    ap.add_argument('--num_threads', type=int, default=4)
    ap.add_argument('--graphs', nargs='+', default=None,
                    help='Graphs to evaluate (default: all 7 test graphs in order)')
    ap.add_argument('--skip_docker', action='store_true', help='Skip docker start/stop; assume graphs already running')
    ap.add_argument('--wait_timeout', type=int, default=600, help='Seconds to wait for Neo4j to become ready')
    args = ap.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    docker_dir = repo_root / 'docker'
    results_base = repo_root / 'Text2CypherDataset4' / 'cypherbench_results'
    neo4j_info_path = repo_root / 'neo4j_info.json'

    if args.result_dirs:
        result_dirs = [Path(d) for d in args.result_dirs]
    else:
        result_dirs = [d for d in results_base.iterdir() if d.is_dir() and (d / 'result.json').exists()]
    if not result_dirs:
        print('No result dirs found')
        sys.exit(1)

    graphs = args.graphs or GRAPH_ORDER
    with open(neo4j_info_path) as f:
        neo4j_info = json.load(f)

    total_llms = len(result_dirs)
    total_graphs = len(graphs)

    for llm_idx, result_dir in enumerate(sorted(result_dirs), 1):
        llm_name = result_dir.name
        print(f'\n{"="*60}\n[{llm_idx}/{total_llms}] Evaluating {llm_name}\n{"="*60}')

        for graph_idx, graph in enumerate(graphs, 1):
            partial_path = result_dir / f'result_with_metrics_{graph}.json'
            if partial_path.exists():
                print(f'  [{graph_idx}/{total_graphs}] [{graph}] Skipping (already exists)')
                continue

            print(f'  [{graph_idx}/{total_graphs}] [{graph}] ', end='', flush=True)
            service_name = f"cypherbench-{graph.replace('_', '-')}"
            if not args.skip_docker:
                print('Starting container...', flush=True)
                subprocess.run(
                    ['docker', 'compose', '-f', 'docker-compose-test.yml', '-p', 'cypherbench_test', 'up', '-d', service_name],
                    cwd=docker_dir, env={**os.environ, 'NEO4J_USERNAME': 'neo4j', 'NEO4J_PASSWORD': 'cypherbench'},
                    check=True
                )
                print(f'  [{graph_idx}/{total_graphs}] [{graph}] Waiting for Neo4j (up to {args.wait_timeout}s)...')
                if not wait_for_neo4j(graph, neo4j_info, timeout_sec=args.wait_timeout):
                    print(f'  [{graph_idx}/{total_graphs}] [{graph}] WARNING: Neo4j did not become ready, skipping')
                    subprocess.run(
                        ['docker', 'compose', '-f', 'docker-compose-test.yml', '-p', 'cypherbench_test', 'stop', service_name],
                        cwd=docker_dir, capture_output=True
                    )
                    continue

            print(f'  [{graph_idx}/{total_graphs}] [{graph}] Running evaluation...', flush=True)
            subprocess_env = {**os.environ, 'PYTHONUNBUFFERED': '1'}
            r = subprocess.run([
                sys.executable, '-u', '-m', 'cypherbench.evaluate',
                '--result_dir', str(result_dir),
                '--neo4j_info', str(neo4j_info_path),
                '--num_threads', str(args.num_threads),
                '--graphs', graph,
                '--partial_output_suffix', f'_{graph}',
            ], cwd=repo_root, env=subprocess_env)
            if r.returncode != 0:
                print(f'  [{graph_idx}/{total_graphs}] [{graph}] Evaluation failed')
                if not args.skip_docker:
                    subprocess.run(
                        ['docker', 'compose', '-f', 'docker-compose-test.yml', '-p', 'cypherbench_test', 'stop', service_name],
                        cwd=docker_dir, capture_output=True
                    )
                continue

            if not args.skip_docker:
                print(f'  [{graph_idx}/{total_graphs}] [{graph}] Stopping container...')
                subprocess.run(
                    ['docker', 'compose', '-f', 'docker-compose-test.yml', '-p', 'cypherbench_test', 'stop', service_name],
                    cwd=docker_dir, check=True
                )

        # Merge partial results
        merged, aggregated = merge_partial_results(result_dir, graphs)
        if merged:
            with open(result_dir / 'result_with_metrics.json', 'w') as f:
                json.dump(merged, f, indent=2)
            with open(result_dir / 'aggregated_metrics.json', 'w') as f:
                json.dump(aggregated, f, indent=2)
            print(f'\n{llm_name} final execution_accuracy: {aggregated.get("overall", {}).get("execution_accuracy", "N/A")}')
        else:
            print(f'\n{llm_name} No results to merge')

    print('\nDone.')


if __name__ == '__main__':
    main()
