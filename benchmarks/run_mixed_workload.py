"""
Concurrent read/write mixed workload, swept across 1/10/40 clients, an 80/20
read/write mix. Reports sustained queries/sec, not just latency -- this is
the metric that shows how each platform's free-tier resource cap (0.5 vCPU)
actually behaves under contention, which single-threaded latency numbers
don't reveal.
"""

import itertools
import json
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from adapters import get_adapters
from common import RESULTS_DIR, get_fixed_start_nodes
from queries import params_for, query_for

CONCURRENCY_LEVELS = [1, 10, 40]
DURATION_SECONDS = 20   # sustained window per concurrency level
READ_WRITE_SPLIT = 0.8  # 80% reads, 20% writes


def worker_loop(adapter, stop_at: float, node_cycle, rng: random.Random) -> tuple[int, int]:
    """Fires queries against `adapter` until stop_at; returns (successes, failures)."""
    successes, failures = 0, 0
    read_q = query_for(adapter.kind, "mixed_read")
    write_q = query_for(adapter.kind, "mixed_write")
    while time.perf_counter() < stop_at:
        node_id = next(node_cycle)
        is_read = rng.random() < READ_WRITE_SPLIT
        try:
            if is_read:
                adapter.query(read_q, params_for(adapter.kind, "mixed_read", node_id))
            else:
                adapter.query(write_q, params_for(adapter.kind, "mixed_write", node_id, val=str(rng.randint(0, 100))))
            successes += 1
        except Exception:
            failures += 1
    return successes, failures


def run_sweep_for_platform(adapter) -> list[dict]:
    start_nodes = get_fixed_start_nodes(n=500)
    results = []
    for concurrency in CONCURRENCY_LEVELS:
        stop_at = time.perf_counter() + DURATION_SECONDS
        total_success, total_failure = 0, 0

        with ThreadPoolExecutor(max_workers=concurrency) as pool:
            futures = []
            for i in range(concurrency):
                rng = random.Random(1000 + i)
                node_cycle = itertools.cycle(start_nodes[i::concurrency] or start_nodes)
                futures.append(pool.submit(worker_loop, adapter, stop_at, node_cycle, rng))
            for f in as_completed(futures):
                s, fl = f.result()
                total_success += s
                total_failure += fl

        qps = total_success / DURATION_SECONDS
        print(f"  {adapter.name:10s} concurrency={concurrency:3d}  {qps:8.1f} qps  "
              f"({total_success} ok / {total_failure} failed)")
        results.append({
            "platform": adapter.name,
            "concurrency": concurrency,
            "duration_seconds": DURATION_SECONDS,
            "read_write_split": READ_WRITE_SPLIT,
            "successes": total_success,
            "failures": total_failure,
            "queries_per_second": round(qps, 1),
        })
    return results


def main(platforms: list[str] | None = None):
    all_results = []
    for adapter in get_adapters(platforms):
        print(f"\n=== {adapter.name} : mixed workload sweep ===")
        all_results.extend(run_sweep_for_platform(adapter))
        adapter.close()

    RESULTS_DIR.mkdir(exist_ok=True)
    out_path = RESULTS_DIR / "mixed_workload_results.json"
    existing = json.loads(out_path.read_text()) if out_path.exists() else []
    tested_platforms = {r["platform"] for r in all_results}
    existing = [r for r in existing if r["platform"] not in tested_platforms]
    existing.extend(all_results)
    out_path.write_text(json.dumps(existing, indent=2))


if __name__ == "__main__":
    platforms = sys.argv[1:] or None
    main(platforms)
