#!/usr/bin/env python3
"""
Convert Text2CypherDataset4 JSONL into CypherBench's result.json format so you can run:
  python -m cypherbench.evaluate --result_dir <output_dir> --num_threads 8

Supports two metadata sources:
  1. --benchmark-path: CypherBench benchmark/test.json (from HuggingFace dataset)
  2. --cypher2text-dir: Cypher2TextDataset4/pruned_schema directory

Requires: CypherBench Neo4j test graphs deployed (see EXECUTION_ACCURACY_README.md).
"""

import argparse
import json
from pathlib import Path


def load_metadata_from_benchmark(benchmark_path: Path) -> dict:
    """Build qid -> Nl2CypherSample metadata from CypherBench benchmark/test.json."""
    with open(benchmark_path, "r", encoding="utf-8") as f:
        benchmark = json.load(f)
    meta = {}
    for item in benchmark:
        qid = item.get("qid")
        if qid and item.get("graph") and item.get("from_template"):
            meta[qid] = item
    return meta


def load_metadata_by_id(cypher2text_dir: Path) -> dict:
    """Build test_instance_id -> test_metadata from Cypher2Text pruned_schema JSONL."""
    meta = {}
    for p in sorted(cypher2text_dir.glob("*.jsonl")):
        with open(p, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                    iid = entry.get("test_instance_id")
                    tm = entry.get("test_metadata") or {}
                    if iid and tm.get("graph"):
                        meta[iid] = tm
                except json.JSONDecodeError:
                    continue
    return meta


def parse_from_template(ft) -> dict | None:
    """Return dict with match_category, match_cypher, return_pattern_id, return_cypher for CypherBench TemplateInfo."""
    if ft is None:
        return None
    if isinstance(ft, dict):
        d = ft
    else:
        try:
            d = json.loads(ft) if isinstance(ft, str) else None
        except json.JSONDecodeError:
            return None
    if not d:
        return None
    return {
        "match_category": d.get("match_category", ""),
        "match_cypher": d.get("match_cypher", ""),
        "return_pattern_id": d.get("return_pattern_id", ""),
        "return_cypher": d.get("return_cypher", ""),
    }


def main():
    ap = argparse.ArgumentParser(description="Convert Text2CypherDataset4 JSONL to CypherBench result.json")
    ap.add_argument("--text2cypher-jsonl", type=Path, required=True, help="Text2Cypher output JSONL file")
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--benchmark-path", type=Path, help="CypherBench benchmark/test.json (from HuggingFace dataset)")
    group.add_argument("--cypher2text-dir", type=Path, help="Cypher2TextDataset4/pruned_schema directory")
    ap.add_argument("--output-dir", type=Path, required=True, help="Output directory (result.json and optional result.jsonl)")
    args = ap.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)

    if args.benchmark_path:
        metadata_by_id = load_metadata_from_benchmark(args.benchmark_path)
        print(f"Loaded {len(metadata_by_id)} metadata entries from benchmark {args.benchmark_path}")
    else:
        metadata_by_id = load_metadata_by_id(args.cypher2text_dir)
        print(f"Loaded {len(metadata_by_id)} metadata entries with graph from {args.cypher2text_dir}")

    result = []
    skipped = 0
    with open(args.text2cypher_jsonl, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                skipped += 1
                continue
            iid = row.get("test_instance_id")
            meta = metadata_by_id.get(iid) if iid else None
            if not meta:
                skipped += 1
                continue
            graph = (meta.get("graph") or "").strip()
            if not graph:
                skipped += 1
                continue
            from_template = parse_from_template(meta.get("from_template"))
            if not from_template:
                skipped += 1
                continue

            pred_cypher = (row.get("generated_cypher") or "").strip()
            gold_cypher = (row.get("original_cypher") or meta.get("gold_cypher") or "").strip()

            item = {
                "qid": iid,
                "graph": graph,
                "gold_cypher": gold_cypher,
                "nl_question": meta.get("nl_question"),
                "answer_json": meta.get("answer_json"),
                "from_template": from_template,
                "pred_cypher": pred_cypher,
            }
            result.append(item)

    print(f"Converted {len(result)} samples, skipped {skipped}")

    result_path = args.output_dir / "result.json"
    with open(result_path, "w", encoding="utf-8") as out:
        json.dump(result, out, indent=2)
    print(f"Wrote {result_path}")

    jsonl_path = args.output_dir / "result.jsonl"
    with open(jsonl_path, "w", encoding="utf-8") as out:
        for item in result:
            out.write(json.dumps(item) + "\n")
    print(f"Wrote {jsonl_path}")

    print("\nNext: from the cypherbench repo run:")
    print(f"  python -m cypherbench.evaluate --result_dir {args.output_dir.resolve()} --num_threads 8")


if __name__ == "__main__":
    main()
