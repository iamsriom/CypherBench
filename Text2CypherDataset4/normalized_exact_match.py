#!/usr/bin/env python3
"""
Normalized Exact Match (NEM).

Base: util6/util8 style clean (prefix removal + whitespace).
Extra normalizations so gold vs pred can match when they differ only by:
- variable names (canonicalize to n, m0, m1, r0, r1),
- redundant "WITH DISTINCT var" before RETURN/WHERE,
- named vs anonymous relationships [var:Type] -> [:Type],
- case (compare with .lower()).
"""

import argparse
import json
import re
from pathlib import Path
from collections import defaultdict

# Prefixes for clean_cypher_prefix (first match wins; order matters for overlaps)
_CYPHER_PREFIXES = [
    "The Cypher Query is:",
    "The Cypher Query is",
    "The cypher query is:",
    "The cypher query is",
    "Cypher Query is:",
    "Cypher Query is",
    "Cypher query:",
    "Cypher:",
    "Query:",
]

# Not treated as variable names when they appear in (var:Label) / [var:Type]
_KEYWORDS = frozenset(
    {"true", "false", "null", "count", "collect", "sum", "avg", "min", "max",
     "distinct", "as", "where", "with", "return", "match", "optional", "call",
     "union", "order", "by", "asc", "desc", "limit", "skip", "case", "when",
     "then", "else", "end", "and", "or", "not", "in", "is", "starts", "ends",
     "contains", "exists", "all", "none", "single"}
)


def clean_cypher_prefix(cypher: str) -> str:
    """Prefix removal. If cypher is empty/whitespace → return ''. Else strip, remove one prefix, strip leading ':' if present."""
    if not cypher:
        return ""
    cypher = cypher.strip()
    for prefix in _CYPHER_PREFIXES:
        if cypher.startswith(prefix):
            cypher = cypher[len(prefix) :].strip()
            if cypher.startswith(":"):
                cypher = cypher[1:].strip()
            break
    return cypher


def clean_cypher_query(query: str) -> str:
    """Full clean: prefix removal + normalize line breaks and spaces."""
    if not query or not query.strip():
        return ""
    query = clean_cypher_prefix(query)
    query = query.replace("\n", " ").replace("\r", " ").replace("\\n", " ")
    query = " ".join(query.split())
    return query.strip()


def _node_vars(cypher: str) -> list[str]:
    """Node variable names in order of first occurrence: (var:Label), (var), (var {..."""
    seen = set()
    out = []
    for m in re.finditer(r"\(([a-zA-Z_][a-zA-Z0-9_]*)(?:\s*:|\s*\)|\s*\{)", cypher):
        v = m.group(1)
        k = v.lower()
        if k in _KEYWORDS or k in seen:
            continue
        seen.add(k)
        out.append(v)
    return out


def _rel_vars(cypher: str) -> list[str]:
    """Relationship variable names in order of first occurrence: [var:Type], [var]."""
    seen = []
    for m in re.finditer(r"\[([a-zA-Z_][a-zA-Z0-9_]*)(?:\s*:|\s*\])", cypher):
        v = m.group(1)
        if v not in seen:
            seen.append(v)
    return seen


def _canonicalize_vars(cypher: str) -> str:
    """Replace variable names with n, m0, m1, ..., r0, r1 by first occurrence (longest first)."""
    nodes = _node_vars(cypher)
    rels = _rel_vars(cypher)
    mapping = {}
    for i, v in enumerate(nodes):
        mapping[v] = "n" if i == 0 else f"m{i - 1}"
    for i, v in enumerate(rels):
        mapping[v] = f"r{i}"
    for old in sorted(mapping.keys(), key=lambda x: -len(x)):
        new = mapping[old]
        if old != new:
            cypher = re.sub(r"\b" + re.escape(old) + r"\b", new, cypher)
    return cypher


def _normalize_rel_syntax(cypher: str) -> str:
    """Make [var:Type] and [:Type] the same: use [:Type]."""
    return re.sub(r"\[[a-zA-Z_][a-zA-Z0-9_]*\s*:", "[:", cypher)


def _remove_redundant_with_distinct(cypher: str) -> str:
    """Remove one 'WITH DISTINCT var ' when followed by WHERE or RETURN (redundant after single MATCH)."""
    return re.sub(
        r"\bWITH\s+DISTINCT\s+[a-zA-Z_][a-zA-Z0-9_]*\s+(?=WHERE\b|\bRETURN\b)",
        "",
        cypher,
        count=1,
    )


def normalize_for_compare(query: str) -> str:
    """After clean_cypher_query: canonical vars, rel syntax, redundant WITH DISTINCT; then lower for comparison."""
    if not query:
        return ""
    query = _canonicalize_vars(query)
    query = _normalize_rel_syntax(query)
    query = _remove_redundant_with_distinct(query)
    query = " ".join(query.split()).strip()
    return query.lower()


def compare_query_strings(gold_query: str, generated_query: str) -> bool:
    """Exact match: same after clean + normalize (vars, rels, WITH DISTINCT, case)."""
    gold_cleaned = clean_cypher_query(gold_query)
    generated_cleaned = clean_cypher_query(generated_query)
    return normalize_for_compare(gold_cleaned) == normalize_for_compare(generated_cleaned)


def load_pairs_from_result_json(path: Path) -> list[tuple[str, str, str | None]]:
    """Load (gold_cypher, pred_cypher, graph) from CypherBench result.json."""
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return [
        (
            (item.get("gold_cypher") or "").strip(),
            (item.get("pred_cypher") or "").strip(),
            item.get("graph"),
        )
        for item in data
    ]


def load_pairs_from_jsonl(path: Path) -> list[tuple[str, str, str | None]]:
    """Load (gold, pred, graph) from Text2Cypher JSONL."""
    pairs = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            gold = (row.get("original_cypher") or "").strip()
            pred = (row.get("generated_cypher") or "").strip()
            pairs.append((gold, pred, row.get("graph")))
    return pairs


def compute_nem(pairs: list[tuple[str, str, str | None]]) -> dict:
    """Exact match = clean(gold) == clean(generated); both empty counts as match."""
    matches_overall = 0
    by_graph: dict[str, list[bool]] = defaultdict(list)
    for gold, pred, graph in pairs:
        match = compare_query_strings(gold, pred)
        if match:
            matches_overall += 1
        if graph is not None:
            by_graph[graph].append(match)
    n = len(pairs)
    overall_nem = (matches_overall / n) if n else 0.0
    by_graph_nem = {
        g: (sum(v) / len(v) if v else 0.0) for g, v in sorted(by_graph.items())
    }
    return {
        "num_samples": n,
        "num_matches": matches_overall,
        "normalized_exact_match": round(overall_nem, 4),
        "by_graph": {k: round(v, 4) for k, v in by_graph_nem.items()},
    }


def main():
    ap = argparse.ArgumentParser(description="Exact match: clean(gold)==clean(generated), util6/util8 style (prefix + whitespace)")
    ap.add_argument("input", nargs="*", type=Path, help="result.json or .jsonl paths; default: cypherbench_results/*/result.json")
    ap.add_argument("--jsonl", action="store_true", help="Input is Text2Cypher JSONL")
    ap.add_argument("-o", "--output", type=Path, default=None, help="Write summary JSON here")
    args = ap.parse_args()

    if args.input:
        paths = [p for p in args.input if p.exists()]
    else:
        base = Path(__file__).resolve().parent / "cypherbench_results"
        paths = sorted(base.glob("*/result.json")) if base.exists() else []
    if not paths:
        raise SystemExit("No input paths.")

    results = {}
    for path in paths:
        pairs = load_pairs_from_jsonl(path) if (args.jsonl or path.suffix.lower() == ".jsonl") else load_pairs_from_result_json(path)
        name = path.parent.name if path.name == "result.json" else path.stem
        results[name] = compute_nem(pairs)
        print(f"\n=== {name} ===")
        print(json.dumps(results[name], indent=2))

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2)
        print(f"\nWrote {args.output}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
