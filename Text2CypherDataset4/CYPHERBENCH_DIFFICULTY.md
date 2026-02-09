# Is CypherBench an easy dataset? Are high scores common?

**Short answer: No.** CypherBench is designed to be **challenging**. High execution accuracy (e.g. 60%+) is **not** typical for the standard setup; your Dataset 4 numbers are likely higher due to a **different pipeline** (Text2Cypher outputs + conversion), not because the benchmark is easy.

## What the paper reports

From the CypherBench paper (ACL 2025, [arXiv:2412.18702](https://arxiv.org/pdf/2412.18702)):

- **“The benchmark presents significant challenges.”**
- **gpt-4o** (full): **60.18%** execution accuracy.
- **No LLM with &lt;10B parameters surpasses 20%** execution accuracy.

So in the **official** setup (their baseline, their test set), small models stay around or below 20%, and the best reported is ~60% with gpt-4o.

## What the repo README reports

Reference performance for **gpt-4o-mini** in the repo:

- **Execution accuracy: 31.43%**
- PSJS: 45.91%
- Executable: 87.39%

So the **intended** range for the standard CypherBench evaluation is roughly **~20–60%** execution accuracy depending on model, not 60–70%.

## Why Dataset 4 shows ~62–67%

Your Dataset 4 runs (codellama, gpt4o-mini, mistral, llama) get **62–67%** execution accuracy. That is **above** both the paper’s &lt;10B ceiling (20%) and the README gpt-4o-mini (31%). Likely reasons:

1. **Different model outputs**  
   Dataset 4 uses **Text2Cypher**-generated Cypher (your pipeline), not the repo’s zero-shot baseline. Different prompts, schema, or training can yield better Cypher on the same questions.

2. **Same test graphs, possibly different test set**  
   You use the same 7 test graphs and very likely the same or similar test instances (e.g. from `benchmark/test.json`), but filters or conversion (e.g. `convert_to_cypherbench_result.py`) might yield a slightly different subset (e.g. 2,348 vs 2,488 in the paper).

3. **Per-graph difficulty**  
   Even on the same benchmark, execution accuracy varies a lot by graph (e.g. ~20% on company vs ~87% on geography). So **overall** accuracy is sensitive to which graphs/instances are in your evaluation set.

So: **CypherBench itself is not “easy,” and high scores are not common in the paper’s or README’s setup.** Your higher scores are consistent with using a **different (and apparently stronger) text-to-Cypher pipeline** on the same or a similar test setup, not with the benchmark being trivial.

## Reference

- Paper: *CypherBench: Towards Precise Retrieval over Full-scale Modern Knowledge Graphs in the LLM Era* (Feng et al., ACL 2025).
- Dataset: https://huggingface.co/datasets/megagonlabs/cypherbench  
- Repo README “Reference performance” and “Quickstart”: execution accuracy ~31% (gpt-4o-mini), paper gpt-4o 60.18%, &lt;10B models ≤20%.
