# Text2Cypher Dataset4 — Results Summary (whole dataset)

**Total samples:** 2,348 per LLM (7 graphs: company, fictional_character, flight_accident, geography, movie, nba, politics)

---

## Overall metrics

| LLM        | Execution accuracy | PSJS   | Executable | Correct | Not correct | NEM (normalized exact match) |
|------------|--------------------|--------|------------|---------|-------------|------------------------------|
| codellama  | **0.7406**         | 0.0871 | 0.8275     | 1,739   | 609         | **0.0771** (181 matches)      |
| gpt4o-mini | **0.6529**         | 0.1818 | 0.8288     | 1,533   | 815         | **0.0767** (180 matches)      |
| llama      | **0.6699**         | 0.1346 | 0.8037     | 1,573   | 775         | **0.0758** (178 matches)      |
| mistral    | **0.6290**         | 0.1815 | 0.8309     | 1,477   | 871         | **0.0639** (150 matches)      |

---

## Execution accuracy by graph

| Graph                | codellama | gpt4o-mini | llama   | mistral |
|----------------------|-----------|------------|---------|---------|
| company              | 0.7896    | 0.7867     | 0.7781  | 0.7867  |
| fictional_character  | 0.7948    | 0.3792     | 0.6000  | 0.2831  |
| flight_accident      | 0.3333    | 0.2963     | 0.2963  | 0.3016  |
| geography            | 0.8716    | 0.8716     | 0.8497  | 0.8333  |
| movie                | 0.8130    | 0.8279     | 0.7830  | 0.8254  |
| nba                  | 0.5074    | 0.3296     | 0.3259  | 0.3185  |
| politics             | 0.8051    | 0.8154     | 0.7769  | 0.8103  |

---

## Normalized exact match (NEM) by graph

| Graph                | codellama | gpt4o-mini | llama   | mistral |
|----------------------|-----------|------------|---------|---------|
| company              | 0.0576    | 0.0548     | 0.0576  | 0.0432  |
| fictional_character  | 0.0753    | 0.0675     | 0.0571  | 0.0468  |
| flight_accident      | 0.1323    | 0.1270     | 0.1217  | 0.0952  |
| geography            | 0.0984    | 0.0929     | 0.0820  | 0.0902  |
| movie                | 0.0748    | 0.0773     | 0.0848  | 0.0574  |
| nba                  | 0.0889    | 0.1000     | 0.0963  | 0.0889  |
| politics             | 0.0436    | 0.0487     | 0.0590  | 0.0487  |

---

*Execution accuracy and PSJS/executable come from existing `cypherbench_results/*/aggregated_metrics.json` (from a previous run with Neo4j). NEM was computed from `result.json` with `normalized_exact_match.py` (no Neo4j). To re-run execution accuracy, start Neo4j test graphs then run `python -m cypherbench.evaluate` for each result dir.*
