# CognoDB Cloud Benchmark

A reproducible benchmark comparing **CognoDB Cloud** against **Neo4j AuraDB Free**,
**Memgraph**, and **ArangoDB** on the same dataset, same queries, and (as closely
as free tiers allow) matched resource limits. FalkorDB Cloud was attempted but
excluded — see Caveats.

## Fairness: resource specs used

| Platform | vCPU | RAM | Disk | How enforced |
|---|---|---|---|---|
| CognoDB Cloud | 0.5 (burstable) | 256 MB | 1 GB | Platform's free (c0) tier |
| Neo4j AuraDB Free | Platform-managed free tier | Platform-managed | Platform-managed | Platform's free tier — spec not independently disclosed by Neo4j beyond "Free"; likely larger than CognoDB's 0.5vCPU/256MB, see Caveats |
| Memgraph | Cloud free-trial instance (2GB RAM project) | 2 GB | Platform-managed | Memgraph Cloud 14-day free trial — larger than CognoDB's tier, see Caveats |
| ArangoDB | ArangoDB Oasis free trial | Platform-managed | Platform-managed | Managed free trial deployment |

**Note:** Docker-based self-hosting (originally planned to exactly match CognoDB's
0.5vCPU/256MB spec) was not possible in this environment — the test machine's
virtualization support was disabled at the hardware/BIOS level, which Docker
Desktop requires on Windows. All four "other" platforms were therefore run on
their own managed free/trial tiers rather than a self-hosted, resource-capped
setup. This is a real fairness limitation, disclosed here rather than hidden;
see Caveats for what this means for interpreting the results.

## Dataset

Source: [SNAP soc-Pokec](https://snap.stanford.edu/data/soc-Pokec.html), directed social network.
Sampling method: snowball/BFS sample from 25 random seed nodes (see
`data/download_and_sample.py` for why this method was chosen over uniform
random sampling — it preserves local graph structure needed for meaningful
multi-hop traversal queries, unlike naive first-N-lines or uniform-random-edge
sampling).

- Nodes: 117,076
- Relationships: 200,000
- Random seed: 42 (reproducible)

## Reproducing this benchmark

Requires: Python 3.11+, free-tier accounts for CognoDB, AuraDB, Memgraph Cloud,
and ArangoDB Oasis.

```bash
git clone <this-repo>
cd cognodb-benchmark
python -m venv .venv
.venv\Scripts\activate          # Windows; use source .venv/bin/activate on Mac/Linux
pip install -r requirements.txt

cp .env.example .env
# fill in COGNODB_*, AURA_*, MEMGRAPH_*, ARANGODB_* credentials in .env

python data\download_and_sample.py            # downloads + samples soc-Pokec
python loaders\load_cognodb.py
python loaders\load_aura.py
python loaders\load_memgraph.py
python loaders\load_arangodb.py

python benchmarks\run_traversals.py
python benchmarks\run_lookups.py
python benchmarks\run_aggregations.py
python benchmarks\run_mixed_workload.py
```

Loaders are safe to re-run after an interrupted connection — they use `MERGE`
(not `CREATE`) and a checkpoint file per platform under `results/checkpoints/`,
so a dropped connection resumes from where it left off rather than duplicating
data or restarting from scratch.

## Results

### Data loading

| Platform | Nodes/sec | Rels/sec | Total load time (last successful run) |
|---|---|---|---|
| CognoDB | 1216.2 | 1260.1 | 254.98s |
| AuraDB | 128.0 | 126.9 | 2490.33s |
| Memgraph | 21.7 | 19.7 | 15579.04s |
| ArangoDB | 1935.2 | 2627.8 | 136.61s |

**Important:** these times reflect only each platform's *final successful run*.
Actual wall-clock time to load CognoDB and Memgraph was substantially longer —
see Caveats.

### Traversals (p50 / p95 ms)

| Platform | 1-hop | 2-hop | 3-hop |
|---|---|---|---|
| CognoDB | 392.7 / 512.0 | 354.5 / 507.7 | 385.4 / 452.7 |
| AuraDB | 144.3 / 169.2 | 144.0 / 175.4 | 146.6 / 178.5 |
| Memgraph | 196.8 / 414.9 | 316.9 / 443.7 | 318.6 / 433.5 |
| ArangoDB | 368.9 / 507.7 | 373.8 / 518.9 | 367.6 / 515.8 |

### Lookups (p50 / p95 ms)

| Platform | Point lookup | Filtered/indexed lookup | Indexed on |
|---|---|---|---|
| CognoDB | 409.2 / 521.9 | 470.4 / 615.1 | `id` |
| AuraDB | 145.0 / 178.8 | 186.7 / 205.5 | `id` |
| Memgraph | 211.7 / 595.1 | 244.5 / 592.1 | `id` |
| ArangoDB | 358.1 / 805.5 | 470.1 / 833.7 | `ext_id` (persistent index) |

### Aggregation (p50 / p95 ms)

| Platform | Group-by gender count | Failures |
|---|---|---|
| CognoDB | 25360.4 / 27724.9 | 0/30 |
| AuraDB | 5813.7 / 6363.6 | 0/30 |
| Memgraph | 17073.2 / 19078.0 | 10/30 |
| ArangoDB | 17838.0 / 24244.2 | 0/30 |

### Mixed workload (queries/sec, 80% read / 20% write)

| Platform | 1 client | 10 clients | 40 clients |
|---|---|---|---|
| CognoDB | 2.6 | 27.2 | 95.3 |
| AuraDB | 5.9 | 11.2 | 12.0 |
| Memgraph | 3.3 | 32.8 | 208.7 |
| ArangoDB | 2.9 | 29.1 | 105.2 |

All platforms recorded 0 failures across the concurrency sweep except where noted.

### Footprint

Not independently observable through any platform's free-tier console/API
within the assignment window — noted here rather than fabricated.

## Caveats and honest limitations

- **FalkorDB Cloud was attempted but excluded.** Connection consistently hung
  indefinitely at the TLS/SSL handshake step, reproduced across multiple fresh
  instances, fresh terminal sessions, and after isolating it as the only
  variable. This points to a network-level block (firewall/ISP) on that
  specific port/connection type rather than a FalkorDB service issue, but it
  could not be resolved within the assignment window. CognoDB + AuraDB +
  Memgraph + ArangoDB still satisfies the "at least four other databases"
  requirement.
- **Docker-based self-hosting was not possible** — the test machine's
  virtualization support is disabled at the BIOS level, which Docker Desktop
  requires on Windows. This is the reason the fairness setup fell back to each
  platform's own managed free/trial tier rather than a uniformly resource-capped
  self-hosted deployment. CognoDB's 0.5vCPU/256MB is almost certainly smaller
  than AuraDB's, Memgraph Cloud's, and ArangoDB Oasis's free-tier allocations —
  this means CognoDB's slower results may partly reflect a genuinely smaller
  resource envelope, not purely software/architecture differences. This is the
  single biggest methodology caveat in this benchmark.
- **CognoDB and Memgraph load times in the results table understate real
  elapsed time.** Both platforms' free-tier connections dropped repeatedly
  during loading (DNS resolution failures, TLS resets, one "unreachable host"
  network interruption). The loader was made idempotent (`MERGE`) and
  checkpointed specifically to survive this, and each reported number is only
  the final successful (resumed) run. Real wall-clock time including all
  retries was on the order of several hours for CognoDB and Memgraph combined,
  versus a few minutes for AuraDB and ArangoDB. This asymmetry is itself a
  meaningful, honestly-reported result about free-tier reliability, not just a
  process footnote.
- **Memgraph's aggregation benchmark recorded 10/30 failures** due to a local
  network interruption during that specific test window (same connection
  instability noted above). The reported p50/p95 are computed only over the
  20 successful queries.
- **Index creation warnings** ("equivalent index already exists") appeared
  harmlessly on repeated runs across platforms — these are logged but do not
  indicate a real problem; they're a side effect of the loader being safely
  re-run multiple times after connection drops.
- **Aggregation used 30 iterations instead of the 100 used for other read
  workloads** — a deliberate, documented deviation, since full-dataset
  group-by queries are substantially heavier per-call than point/traversal
  queries.

## Analysis

**AuraDB was the fastest platform on every single-client metric** (traversals,
lookups, and single-client mixed workload) by a wide margin, but its
throughput barely improved from 10 to 40 concurrent clients (11.2 → 12.0
qps) — consistent with a managed free tier enforcing a low connection-pool
or concurrency cap rather than genuine hardware saturation.

**Memgraph showed the opposite pattern**: middling single-client latency, but
by far the best scaling under concurrency (208.7 qps at 40 clients, roughly
17x its single-client rate). This is architecturally sensible — Memgraph is
an in-memory graph engine designed for high query throughput, and it visibly
benefits from concurrent request pipelining in a way the other platforms did
not.

**CognoDB's standout result was aggregation performance**: 25.4s p50 versus
5.8-17.8s for the other three platforms — roughly 3-4x slower than the next
worst competitor. Given CognoDB is explicitly the smallest free tier
(0.5vCPU/256MB) and the others' specs are unknown but likely larger (see
Caveats), this is consistent with CognoDB simply having less memory/CPU
headroom for a full-dataset group-by scan, rather than a Cypher-engine
architectural weakness — CognoDB's traversal and lookup numbers, while
consistently the slowest across categories, are much closer to the pack
(1.1-2.7x AuraDB) than its aggregation number (4.4x AuraDB), suggesting a
disproportionate weakness specifically under heavier, memory-intensive
queries.

**ArangoDB's load throughput was dramatically higher than every Cypher-based
platform** (1935 nodes/s, 2628 edges/s vs. the next-best CognoDB at 1216/1260,
and vs. Memgraph's 22/20) — its `insert_many` bulk document API is simply a
different, more batch-optimized write path than issuing one Cypher `UNWIND...
MERGE` statement per batch over a driver session, and this shows up as close
to an order-of-magnitude advantage at load time specifically.

**The biggest single caveat for interpreting any of this**: because
Docker-based resource-capping wasn't possible (see Caveats), these results
compare CognoDB's genuinely small 0.5vCPU/256MB free tier against three other
platforms' free/trial tiers whose exact specs weren't disclosed and are
plausibly larger. Some -- though likely not all -- of CognoDB's across-the-board
slower results may reflect that resource gap rather than a purely
software/architectural difference. A fairer follow-up would rerun all four
platforms self-hosted under an identical Docker resource cap.
