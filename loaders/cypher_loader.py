"""
Batch-loading logic shared by every Cypher-speaking platform: CognoDB,
Neo4j AuraDB, Memgraph (all Bolt), and FalkorDB (Redis protocol, but still
Cypher as a query language). Each platform-specific loader script supplies
a `run_query(cypher, params)` callable; this module does the actual batching,
timing, and throughput reporting so that logic is identical everywhere.

ArangoDB is NOT included here -- it uses AQL, not Cypher, and has its own
loader (load_arangodb.py) with equivalent logic re-implemented in AQL.
"""

import csv
import json
import time
from pathlib import Path
from typing import Callable

BATCH_SIZE = 500
MAX_RETRIES = 5
RETRY_BACKOFF_SECONDS = 3
SAMPLE_DIR = Path(__file__).parent.parent / "data" / "sample"
RESULTS_DIR = Path(__file__).parent.parent / "results"
CHECKPOINT_DIR = Path(__file__).parent.parent / "results" / "checkpoints"


def _checkpoint_path(platform):
    return CHECKPOINT_DIR / f"{platform}.json"


def _load_checkpoint(platform):
    path = _checkpoint_path(platform)
    if path.exists():
        return json.loads(path.read_text())
    return {"nodes_done": 0, "edges_done": 0}


def _save_checkpoint(platform, nodes_done, edges_done):
    CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
    _checkpoint_path(platform).write_text(json.dumps({"nodes_done": nodes_done, "edges_done": edges_done}))


def _clear_checkpoint(platform):
    path = _checkpoint_path(platform)
    if path.exists():
        path.unlink()


def _run_with_retry(run_query, cypher, params):
    last_error = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            run_query(cypher, params)
            return
        except Exception as e:
            last_error = e
            wait = RETRY_BACKOFF_SECONDS * (2 ** (attempt - 1))
            print(f"  [warn] query failed (attempt {attempt}/{MAX_RETRIES}): {e}. Retrying in {wait}s...")
            time.sleep(wait)
    raise last_error

CREATE_NODE_INDEX = "CREATE INDEX FOR (n:Person) ON (n.id)"
CREATE_NODES_BATCH = """
UNWIND $batch AS row
MERGE (p:Person {id: row.id})
SET p.public = row.public,
    p.completion_percentage = row.completion_percentage,
    p.gender = row.gender,
    p.region = row.region
"""
CREATE_EDGES_BATCH = """
UNWIND $batch AS row
MATCH (a:Person {id: row.src}), (b:Person {id: row.dst})
MERGE (a)-[:FRIEND]->(b)
"""


def _read_csv_batches(path, batch_size, skip_rows=0):
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        for _ in range(skip_rows):
            next(reader, None)
        batch = []
        for row in reader:
            batch.append(row)
            if len(batch) >= batch_size:
                yield batch
                batch = []
        if batch:
            yield batch


def _coerce_node_row(row):
    return {
        "id": int(row["id"]),
        "public": row.get("public", ""),
        "completion_percentage": row.get("completion_percentage", ""),
        "gender": row.get("gender", ""),
        "region": row.get("region", ""),
    }


def _coerce_edge_row(row):
    return {"src": int(row["src"]), "dst": int(row["dst"])}


def load_platform(platform, run_query, create_index=True):
    stats = {"platform": platform}

    if create_index:
        try:
            run_query(CREATE_NODE_INDEX, {})
        except Exception as e:
            print(f"  [warn] index creation failed/unsupported on {platform}: {e}")

    checkpoint = _load_checkpoint(platform)
    nodes_done = checkpoint["nodes_done"]
    edges_done = checkpoint["edges_done"]
    if nodes_done or edges_done:
        print(f"  resuming {platform} from checkpoint: {nodes_done} nodes, {edges_done} edges already done")

    node_count = nodes_done
    t0 = time.perf_counter()
    for batch in _read_csv_batches(SAMPLE_DIR / "nodes.csv", BATCH_SIZE, skip_rows=nodes_done):
        rows = [_coerce_node_row(r) for r in batch]
        _run_with_retry(run_query, CREATE_NODES_BATCH, {"batch": rows})
        node_count += len(rows)
        _save_checkpoint(platform, node_count, edges_done)
        print(f"  ...{node_count} nodes loaded", end="\r")
    print()
    node_load_seconds = time.perf_counter() - t0

    edge_count = edges_done
    t0 = time.perf_counter()
    for batch in _read_csv_batches(SAMPLE_DIR / "edges.csv", BATCH_SIZE, skip_rows=edges_done):
        rows = [_coerce_edge_row(r) for r in batch]
        _run_with_retry(run_query, CREATE_EDGES_BATCH, {"batch": rows})
        edge_count += len(rows)
        _save_checkpoint(platform, node_count, edge_count)
        print(f"  ...{edge_count} edges loaded", end="\r")
    print()
    edge_load_seconds = time.perf_counter() - t0

    _clear_checkpoint(platform)

    stats.update({
        "node_count": node_count,
        "edge_count": edge_count,
        "node_load_seconds": round(node_load_seconds, 3),
        "edge_load_seconds": round(edge_load_seconds, 3),
        "nodes_per_second": round(node_count / node_load_seconds, 1) if node_load_seconds > 0 else None,
        "relationships_per_second": round(edge_count / edge_load_seconds, 1) if edge_load_seconds > 0 else None,
        "total_wall_clock_seconds": round(node_load_seconds + edge_load_seconds, 3),
    })

    RESULTS_DIR.mkdir(exist_ok=True)
    out_path = RESULTS_DIR / "load_results.json"
    existing = json.loads(out_path.read_text()) if out_path.exists() else []
    existing = [s for s in existing if s["platform"] != platform]
    existing.append(stats)
    out_path.write_text(json.dumps(existing, indent=2))

    print(f"loaded {platform}: {node_count} nodes ({stats['nodes_per_second']}/s), "
          f"{edge_count} edges ({stats['relationships_per_second']}/s), "
          f"{stats['total_wall_clock_seconds']}s total")
    return stats
