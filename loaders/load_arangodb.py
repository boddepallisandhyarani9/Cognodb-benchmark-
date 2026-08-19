"""
ArangoDB loader. Deliberately NOT using cypher_loader.py -- ArangoDB speaks
AQL, not Cypher, so this re-implements the same batching/timing approach
using ArangoDB's document + edge collection model instead of Cypher's
CREATE clauses. Keeping this separate (rather than forcing ArangoDB through
a Cypher-shaped abstraction) is intentional: it's the one platform in this
benchmark that's genuinely architecturally different, and pretending
otherwise would misrepresent the comparison.
"""

import csv
import json
import os
import time
from pathlib import Path

from arango import ArangoClient
from dotenv import load_dotenv

load_dotenv()

BATCH_SIZE = 2000
SAMPLE_DIR = Path(__file__).parent.parent / "data" / "sample"
RESULTS_DIR = Path(__file__).parent.parent / "results"


def _read_csv_batches(path: Path, batch_size: int):
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        batch = []
        for row in reader:
            batch.append(row)
            if len(batch) >= batch_size:
                yield batch
                batch = []
        if batch:
            yield batch


def main():
    url = os.environ.get("ARANGODB_URL", "http://localhost:8529")
    user = os.environ.get("ARANGODB_USER", "root")
    password = os.environ.get("ARANGODB_PASSWORD", "")
    db_name = os.environ.get("ARANGODB_DB", "benchmark")

    client = ArangoClient(hosts=url)
    sys_db = client.db("_system", username=user, password=password)
    if not sys_db.has_database(db_name):
        sys_db.create_database(db_name)
    db = client.db(db_name, username=user, password=password)

    if not db.has_collection("persons"):
        persons = db.create_collection("persons")
        persons.add_persistent_index(fields=["ext_id"], unique=True)  # our "id" -> ext_id (Arango reserves _key)
    else:
        persons = db.collection("persons")

    if not db.has_collection("friend_edges"):
        edges = db.create_collection("friend_edges", edge=True)
    else:
        edges = db.collection("friend_edges")

    # id -> Arango _id lookup, needed because Arango edges reference _id/_key,
    # not arbitrary property values like Cypher's MATCH ... {id: $x} does.
    id_to_arango_id: dict[int, str] = {}

    node_count = 0
    t0 = time.perf_counter()
    for batch in _read_csv_batches(SAMPLE_DIR / "nodes.csv", BATCH_SIZE):
        docs = []
        for row in batch:
            ext_id = int(row["id"])
            docs.append({
                "_key": str(ext_id),
                "ext_id": ext_id,
                "public": row.get("public", ""),
                "completion_percentage": row.get("completion_percentage", ""),
                "gender": row.get("gender", ""),
                "region": row.get("region", ""),
            })
        persons.insert_many(docs, overwrite=True)
        for d in docs:
            id_to_arango_id[d["ext_id"]] = f"persons/{d['_key']}"
        node_count += len(docs)
    node_load_seconds = time.perf_counter() - t0

    edge_count = 0
    t0 = time.perf_counter()
    for batch in _read_csv_batches(SAMPLE_DIR / "edges.csv", BATCH_SIZE):
        docs = []
        for row in batch:
            src, dst = int(row["src"]), int(row["dst"])
            if src not in id_to_arango_id or dst not in id_to_arango_id:
                continue  # endpoint outside sampled node set
            docs.append({"_from": id_to_arango_id[src], "_to": id_to_arango_id[dst]})
        if docs:
            edges.insert_many(docs, overwrite=True)
        edge_count += len(docs)
    edge_load_seconds = time.perf_counter() - t0

    stats = {
        "platform": "arangodb",
        "node_count": node_count,
        "edge_count": edge_count,
        "node_load_seconds": round(node_load_seconds, 3),
        "edge_load_seconds": round(edge_load_seconds, 3),
        "nodes_per_second": round(node_count / node_load_seconds, 1) if node_load_seconds > 0 else None,
        "relationships_per_second": round(edge_count / edge_load_seconds, 1) if edge_load_seconds > 0 else None,
        "total_wall_clock_seconds": round(node_load_seconds + edge_load_seconds, 3),
    }

    RESULTS_DIR.mkdir(exist_ok=True)
    out_path = RESULTS_DIR / "load_results.json"
    existing = json.loads(out_path.read_text()) if out_path.exists() else []
    existing = [s for s in existing if s["platform"] != "arangodb"]
    existing.append(stats)
    out_path.write_text(json.dumps(existing, indent=2))

    print(f"loaded arangodb: {node_count} nodes ({stats['nodes_per_second']}/s), "
          f"{edge_count} edges ({stats['relationships_per_second']}/s), "
          f"{stats['total_wall_clock_seconds']}s total")


if __name__ == "__main__":
    main()
