"""
Downloads the SNAP soc-Pokec social network and takes a *connected* snowball
sample sized to land in the 100k-500k relationship range required by the
assignment, small enough to fit every platform's free tier.

Why snowball sampling and not "first N lines" or uniform random edges:
- First N lines of the raw file is biased toward low-numbered / early-indexed
  nodes and is not a methodologically defensible sample.
- Uniform random *edge* sampling shatters the graph into disconnected pieces,
  which makes multi-hop traversal benchmarks meaningless (most 2/3-hop
  queries would return nothing).
- A BFS/snowball sample from a handful of random seed nodes preserves local
  graph structure, which is what the traversal benchmarks actually need.

Source: SNAP soc-Pokec (https://snap.stanford.edu/data/soc-Pokec.html)
  - soc-pokec-relationships.txt.gz : directed edge list (~30M edges)
  - soc-pokec-profiles.txt.gz      : node profile attributes

Output:
  data/sample/nodes.csv   -> id, public, completion_percentage, gender, region
  data/sample/edges.csv   -> src, dst
"""

import csv
import gzip
import random
import sys
from collections import deque
from pathlib import Path

import requests
from tqdm import tqdm

RELATIONSHIPS_URL = "https://snap.stanford.edu/data/soc-pokec-relationships.txt.gz"
PROFILES_URL = "https://snap.stanford.edu/data/soc-pokec-profiles.txt.gz"

DATA_DIR = Path(__file__).parent
RAW_DIR = DATA_DIR / "raw"
SAMPLE_DIR = DATA_DIR / "sample"

TARGET_RELATIONSHIPS = 200_000  # inside the required 100k-500k range
SEED_COUNT = 25                 # multiple seeds -> better degree-distribution coverage
RANDOM_SEED = 42

# Profile columns we keep (see soc-Pokec profile schema: field 1=user_id,
# field 4=public, field 5=completion_percentage, field 6=gender, field 8=region)
PROFILE_KEEP_COLUMNS = {
    0: "id",
    3: "public",
    4: "completion_percentage",
    5: "gender",
    7: "region",
}


def download(url: str, dest: Path) -> None:
    if dest.exists():
        print(f"already downloaded: {dest}")
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, stream=True, timeout=60) as r:
        r.raise_for_status()
        total = int(r.headers.get("content-length", 0))
        with open(dest, "wb") as f, tqdm(total=total, unit="B", unit_scale=True, desc=dest.name) as bar:
            for chunk in r.iter_content(chunk_size=1 << 20):
                f.write(chunk)
                bar.update(len(chunk))


def build_adjacency(relationships_path: Path) -> dict[int, list[int]]:
    """Streams the edge list once and builds an outgoing-adjacency map."""
    adjacency: dict[int, list[int]] = {}
    print("building adjacency map (single streaming pass)...")
    with gzip.open(relationships_path, "rt") as f:
        for line in f:
            src_s, dst_s = line.split()
            src, dst = int(src_s), int(dst_s)
            adjacency.setdefault(src, []).append(dst)
    return adjacency


def snowball_sample(adjacency: dict[int, list[int]], target_edges: int) -> tuple[set[int], list[tuple[int, int]]]:
    rng = random.Random(RANDOM_SEED)
    all_nodes = list(adjacency.keys())
    seeds = rng.sample(all_nodes, min(SEED_COUNT, len(all_nodes)))

    visited_nodes: set[int] = set(seeds)
    edges: list[tuple[int, int]] = []
    frontier = deque(seeds)

    with tqdm(total=target_edges, desc="snowball sampling") as bar:
        while frontier and len(edges) < target_edges:
            node = frontier.popleft()
            for neighbor in adjacency.get(node, []):
                edges.append((node, neighbor))
                bar.update(1)
                if neighbor not in visited_nodes:
                    visited_nodes.add(neighbor)
                    frontier.append(neighbor)
                if len(edges) >= target_edges:
                    break
    return visited_nodes, edges


def write_edges(edges: list[tuple[int, int]], dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with open(dest, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["src", "dst"])
        w.writerows(edges)


def write_nodes(node_ids: set[int], profiles_path: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with open(dest, "w", newline="") as out_f:
        w = csv.writer(out_f)
        w.writerow(list(PROFILE_KEEP_COLUMNS.values()))
        with gzip.open(profiles_path, "rt", encoding="latin-1") as f:
            for line in f:
                fields = line.rstrip("\n").split("\t")
                try:
                    node_id = int(fields[0])
                except (ValueError, IndexError):
                    continue
                if node_id not in node_ids:
                    continue
                row = [fields[i] if i < len(fields) else "" for i in PROFILE_KEEP_COLUMNS]
                w.writerow(row)


def main():
    rel_gz = RAW_DIR / "soc-pokec-relationships.txt.gz"
    prof_gz = RAW_DIR / "soc-pokec-profiles.txt.gz"

    download(RELATIONSHIPS_URL, rel_gz)
    download(PROFILES_URL, prof_gz)

    adjacency = build_adjacency(rel_gz)
    node_ids, edges = snowball_sample(adjacency, TARGET_RELATIONSHIPS)

    write_edges(edges, SAMPLE_DIR / "edges.csv")
    write_nodes(node_ids, prof_gz, SAMPLE_DIR / "nodes.csv")

    print(f"sample written: {len(node_ids)} nodes, {len(edges)} relationships")
    print(f"-> {SAMPLE_DIR / 'nodes.csv'}")
    print(f"-> {SAMPLE_DIR / 'edges.csv'}")
    print("Record these exact counts in the README dataset section.")


if __name__ == "__main__":
    sys.exit(main())
