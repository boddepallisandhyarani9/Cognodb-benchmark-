"""
Single entrypoint a reviewer needs to reproduce this benchmark:

    python orchestrate.py --sample-data        # one-time: download + sample soc-Pokec
    python orchestrate.py --load --platform cognodb
    python orchestrate.py --load --all         # load every platform
    python orchestrate.py --benchmark --all    # run every workload against every platform
    python orchestrate.py --all-steps --all    # sample data, load, and benchmark everything

Platform names: cognodb, auradb, memgraph, falkordb, arangodb
"""

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent
LOADERS = {
    "cognodb": ROOT / "loaders" / "load_cognodb.py",
    "auradb": ROOT / "loaders" / "load_aura.py",
    "memgraph": ROOT / "loaders" / "load_memgraph.py",
    "falkordb": ROOT / "loaders" / "load_falkordb.py",
    "arangodb": ROOT / "loaders" / "load_arangodb.py",
}
ALL_PLATFORMS = list(LOADERS.keys())


def run(cmd: list[str], cwd: Path | None = None) -> None:
    print(f"\n$ {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=cwd)
    if result.returncode != 0:
        print(f"[error] command failed with exit code {result.returncode}: {' '.join(cmd)}")


def sample_data() -> None:
    run([sys.executable, str(ROOT / "data" / "download_and_sample.py")])


def load(platforms: list[str]) -> None:
    for p in platforms:
        script = LOADERS.get(p)
        if not script:
            print(f"[warn] unknown platform: {p}")
            continue
        run([sys.executable, str(script)], cwd=script.parent)


def benchmark(platforms: list[str]) -> None:
    bench_dir = ROOT / "benchmarks"
    for script in ["run_traversals.py", "run_lookups.py", "run_aggregations.py", "run_mixed_workload.py"]:
        run([sys.executable, str(bench_dir / script), *platforms], cwd=bench_dir)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample-data", action="store_true", help="download + sample the soc-Pokec dataset")
    parser.add_argument("--load", action="store_true", help="load data into the selected platform(s)")
    parser.add_argument("--benchmark", action="store_true", help="run the full workload suite")
    parser.add_argument("--all-steps", action="store_true", help="sample-data + load + benchmark")
    parser.add_argument("--platform", action="append", help="platform name, repeatable")
    parser.add_argument("--all", action="store_true", help="apply to all 5 platforms")
    args = parser.parse_args()

    platforms = ALL_PLATFORMS if args.all else (args.platform or [])
    if (args.load or args.benchmark or args.all_steps) and not platforms:
        parser.error("specify --platform <name> (repeatable) or --all")

    if args.sample_data or args.all_steps:
        sample_data()
    if args.load or args.all_steps:
        load(platforms)
    if args.benchmark or args.all_steps:
        benchmark(platforms)


if __name__ == "__main__":
    main()
