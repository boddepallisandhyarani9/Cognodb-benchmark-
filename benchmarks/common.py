"""
Shared benchmarking utilities. Every workload script (run_traversals.py,
run_lookups.py, etc.) imports from here so timing methodology is identical
across all 5 platforms -- that consistency is what makes the comparison fair.
"""

import csv
import json
import os
import random
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable

import numpy as np

RESULTS_DIR = Path(__file__).parent.parent / "results"
SAMPLE_DIR = Path(__file__).parent.parent / "data" / "sample"

BENCH_ITERATIONS = int(os.environ.get("BENCH_ITERATIONS", 100))
BENCH_WARMUP = int(os.environ.get("BENCH_WARMUP", 10))
RANDOM_SEED = int(os.environ.get("BENCH_RANDOM_SEED", 42))


@dataclass
class LatencyResult:
    platform: str
    workload: str
    iterations: int
    warmup: int
    p50_ms: float
    p95_ms: float
    mean_ms: float
    stddev_ms: float
    failures: int


def timed_run(fn: Callable[[], None], iterations: int = BENCH_ITERATIONS, warmup: int = BENCH_WARMUP) -> tuple[list[float], int]:
    """
    Runs fn() `warmup` times (discarded) then `iterations` times, timing each
    call in milliseconds. Returns (latencies_ms, failure_count). A failing
    call is recorded as a failure and excluded from latency stats, not
    silently retried -- failures must be reported honestly per the assignment.
    """
    for _ in range(warmup):
        try:
            fn()
        except Exception:
            pass  # warm-up failures don't count; the platform may still be provisioning

    latencies_ms: list[float] = []
    failures = 0
    for _ in range(iterations):
        start = time.perf_counter()
        try:
            fn()
        except Exception as e:
            failures += 1
            print(f"  [warn] query failed during measured run: {e}")
            continue
        latencies_ms.append((time.perf_counter() - start) * 1000)
    return latencies_ms, failures


def summarize(platform: str, workload: str, latencies_ms: list[float], failures: int) -> LatencyResult:
    arr = np.array(latencies_ms) if latencies_ms else np.array([float("nan")])
    return LatencyResult(
        platform=platform,
        workload=workload,
        iterations=len(latencies_ms),
        warmup=BENCH_WARMUP,
        p50_ms=round(float(np.percentile(arr, 50)), 3),
        p95_ms=round(float(np.percentile(arr, 95)), 3),
        mean_ms=round(float(np.mean(arr)), 3),
        stddev_ms=round(float(np.std(arr)), 3),
        failures=failures,
    )


def append_result(result: LatencyResult) -> None:
    """Appends one result to results/results.json (creates it if missing)."""
    RESULTS_DIR.mkdir(exist_ok=True)
    path = RESULTS_DIR / "results.json"
    existing = []
    if path.exists():
        existing = json.loads(path.read_text())
    existing.append(asdict(result))
    path.write_text(json.dumps(existing, indent=2))
    print(f"  {result.platform:10s} {result.workload:20s} p50={result.p50_ms}ms p95={result.p95_ms}ms "
          f"failures={result.failures}/{result.iterations + result.failures}")


_start_node_cache: list[int] | None = None


def get_fixed_start_nodes(n: int = 200) -> list[int]:
    """
    Returns the SAME n node IDs every time, for every platform, drawn from
    the sample dataset actually loaded. This is what makes cross-platform
    latency numbers comparable -- without a fixed set, differences in which
    nodes get queried could swamp real performance differences.
    """
    global _start_node_cache
    if _start_node_cache is not None:
        return _start_node_cache[:n]

    nodes_path = SAMPLE_DIR / "nodes.csv"
    with open(nodes_path) as f:
        reader = csv.DictReader(f)
        ids = [int(row["id"]) for row in reader]

    rng = random.Random(RANDOM_SEED)
    rng.shuffle(ids)
    _start_node_cache = ids
    return ids[:n]
