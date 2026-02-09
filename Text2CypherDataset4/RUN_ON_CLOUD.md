# Run execution accuracy on a cloud VM (get results fast and reliably)

Running on a cloud VM avoids local Neo4j connection drops and often gives **faster, more reliable** results. Use this guide to run the pipeline in the cloud and download the results.

---

## 1. Pick a cloud VM

- **Recommended:** **64GB RAM** so all 7 test graphs can be started one-by-one without OOM (the script runs **one graph at a time**, but the Neo4j image may need memory; 32–64GB is safe).
- **Minimum:** **16GB RAM** if you only run one graph at a time and the rest are stopped (our script does this).
- **OS:** Ubuntu 22.04 or similar (Docker + Python 3.10+).

**Example instances:**

| Provider | Example type      | RAM  | Notes                    |
|----------|-------------------|------|--------------------------|
| AWS      | `r6i.2xlarge`     | 64GB | Good balance             |
| GCP      | `n2-standard-16`  | 64GB | 16 vCPUs                 |
| Azure    | `Standard_D8s_v5` | 32GB | Or D16s for 64GB         |
| Lambda   | 64GB GPU/CPU      | 64GB | By-the-second billing    |

---

## 2. One-time setup on the VM

SSH into the VM and run:

```bash
# Install Docker
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER
# Log out and back in (or new SSH) so docker works without sudo

# Install Python 3.11+ and git
sudo apt-get update && sudo apt-get install -y python3.11 python3.11-venv python3-pip git

# Clone the repo (or upload your local cypherbench folder)
git clone https://github.com/megagonlabs/cypherbench.git
cd cypherbench
# If you have local changes / Text2CypherDataset4 results already, copy them into the clone:
# scp -r ./Text2CypherDataset4/cypherbench_results user@cloud-vm:cypherbench/Text2CypherDataset4/
# scp -r ./Text2CypherDataset4/from_* user@cloud-vm:cypherbench/Text2CypherDataset4/  # if needed

# Create venv and install
python3.11 -m venv .venv
.venv/bin/pip install -e .
```

---

## 3. Copy your data to the VM (if not already there)

You need **result.json** (and optionally **result.jsonl**) for each LLM under `Text2CypherDataset4/cypherbench_results/{codellama,gpt4o-mini,mistral,llama}/`. If you generated these locally, copy the whole `Text2CypherDataset4` folder to the VM:

```bash
# From your Mac (in cypherbench repo root):
scp -r Text2CypherDataset4 USER@YOUR_VM_IP:cypherbench/
```

Or use rsync:

```bash
rsync -avz --progress Text2CypherDataset4/ USER@YOUR_VM_IP:cypherbench/Text2CypherDataset4/
```

---

## 4. Run the pipeline on the VM

From the **cypherbench repo root** on the VM:

```bash
cd /path/to/cypherbench
source .venv/bin/activate

# Start Neo4j test graphs (script will start/stop one at a time; we need Docker)
cd docker && bash start_neo4j_test.sh && cd ..

# Wait until at least one graph is ready (e.g. company on 15062)
# Check: python scripts/print_db_status.py
python scripts/print_db_status.py

# Run execution accuracy: one graph at a time, all 4 LLMs, strict (both empty = wrong)
# Skips graphs that fail to load; saves all results at the end
python Text2CypherDataset4/run_one_graph_at_a_time.py --num_threads 4
```

- The script will **skip** any graph that doesn’t load and continue with the rest.
- When it finishes, it writes merged results and prints the table. Typical runtime: **~1–3 hours** for all 7 graphs × 4 LLMs (depends on VM and Neo4j speed).

---

## 5. Download results to your Mac

From your **local machine** (not the VM):

```bash
# Replace USER and VM_IP
scp -r USER@VM_IP:cypherbench/Text2CypherDataset4/cypherbench_results ./Text2CypherDataset4/
scp USER@VM_IP:cypherbench/Text2CypherDataset4/EXECUTION_ACCURACY_STRICT_RESULTS.md ./Text2CypherDataset4/ 2>/dev/null || true
```

Or create a tarball on the VM and download it:

```bash
# On the VM:
cd /path/to/cypherbench
tar czvf ~/cypherbench_results_$(date +%Y%m%d_%H%M).tar.gz Text2CypherDataset4/cypherbench_results Text2CypherDataset4/*.md

# From your Mac:
scp USER@VM_IP:~/cypherbench_results_*.tar.gz .
tar xzvf cypherbench_results_*.tar.gz
```

---

## 6. Optional: single “run everything” script on the VM

Save this as `Text2CypherDataset4/run_on_cloud.sh` and run it on the VM (from repo root: `bash Text2CypherDataset4/run_on_cloud.sh`):

```bash
#!/bin/bash
# Run execution accuracy on cloud: start Neo4j, run pipeline, pack results.
set -e
cd "$(dirname "$0")/.."
export NEO4J_USERNAME="${NEO4J_USERNAME:-neo4j}"
export NEO4J_PASSWORD="${NEO4J_PASSWORD:-cypherbench}"

echo "=== Starting Neo4j test graphs ==="
cd docker && bash start_neo4j_test.sh && cd ..
echo "Waiting 120s for Neo4j to begin..."
sleep 120
python scripts/print_db_status.py || true

echo "=== Running execution accuracy (one graph at a time, strict) ==="
.venv/bin/python Text2CypherDataset4/run_one_graph_at_a_time.py --num_threads 4

echo "=== Packing results ==="
tar czvf cypherbench_results_$(date +%Y%m%d_%H%M).tar.gz \
  Text2CypherDataset4/cypherbench_results \
  Text2CypherDataset4/EXECUTION_ACCURACY_STRICT_RESULTS.md \
  Text2CypherDataset4/EXECUTION_ACCURACY_SCORES.md 2>/dev/null || true
echo "Done. Download: scp USER@VM:$(pwd)/cypherbench_results_*.tar.gz ."
```

---

## Summary

| Step | Where   | Action |
|------|--------|--------|
| 1    | Cloud  | Launch VM (e.g. 64GB RAM), install Docker + Python, clone repo. |
| 2    | Local  | Copy `Text2CypherDataset4` (with `cypherbench_results/*/result.json`) to VM. |
| 3    | Cloud  | `cd docker && bash start_neo4j_test.sh`, then `python Text2CypherDataset4/run_one_graph_at_a_time.py --num_threads 4`. |
| 4    | Local  | `scp` or `tar` download `Text2CypherDataset4/cypherbench_results` and any `*.md` result files. |

Yes, you can run this on the cloud and get results faster and more reliably than on a machine where Neo4j connections are failing.
