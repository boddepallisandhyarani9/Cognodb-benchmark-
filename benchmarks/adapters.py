"""
One adapter per platform, each exposing the same interface:
    adapter.query(cypher_or_aql: str, params: dict) -> list[dict]
    adapter.kind -> "cypher" | "aql"
    adapter.close()

This is what lets run_traversals.py / run_lookups.py / run_aggregations.py
iterate `for platform in PLATFORMS: ...` instead of hand-rolling
platform-specific branches in every workload script.
"""

import os
from dataclasses import dataclass
from typing import Callable

from arango import ArangoClient
from dotenv import load_dotenv
from falkordb import FalkorDB
from neo4j import GraphDatabase

load_dotenv()


@dataclass
class Adapter:
    name: str
    kind: str  # "cypher" or "aql"
    query: Callable[[str, dict], list]
    close: Callable[[], None]


def _bolt_adapter(name: str, uri: str, user: str, password: str) -> Adapter:
    driver = GraphDatabase.driver(uri, auth=(user, password) if user else None)
    driver.verify_connectivity()

    def query(q: str, params: dict) -> list:
        with driver.session() as session:
            return list(session.run(q, params))

    return Adapter(name=name, kind="cypher", query=query, close=driver.close)


def cognodb_adapter() -> Adapter:
    return _bolt_adapter("cognodb", os.environ["COGNODB_URI"], os.environ["COGNODB_USER"], os.environ["COGNODB_PASSWORD"])


def auradb_adapter() -> Adapter:
    return _bolt_adapter("auradb", os.environ["AURA_URI"], os.environ["AURA_USER"], os.environ["AURA_PASSWORD"])


def memgraph_adapter() -> Adapter:
    return _bolt_adapter(
        "memgraph",
        os.environ.get("MEMGRAPH_URI", "bolt://localhost:7688"),
        os.environ.get("MEMGRAPH_USER", ""),
        os.environ.get("MEMGRAPH_PASSWORD", ""),
    )


def falkordb_adapter() -> Adapter:
    host = os.environ.get("FALKORDB_HOST", "localhost")
    port = int(os.environ.get("FALKORDB_PORT", 6380))
    db = FalkorDB(host=host, port=port)
    graph = db.select_graph("benchmark")

    def query(q: str, params: dict) -> list:
        result = graph.query(q, params)
        return result.result_set

    return Adapter(name="falkordb", kind="cypher", query=query, close=lambda: None)


def arangodb_adapter() -> Adapter:
    url = os.environ.get("ARANGODB_URL", "http://localhost:8529")
    user = os.environ.get("ARANGODB_USER", "root")
    password = os.environ.get("ARANGODB_PASSWORD", "")
    db_name = os.environ.get("ARANGODB_DB", "benchmark")
    client = ArangoClient(hosts=url)
    db = client.db(db_name, username=user, password=password)

    def query(q: str, params: dict) -> list:
        cursor = db.aql.execute(q, bind_vars=params)
        return list(cursor)

    return Adapter(name="arangodb", kind="aql", query=query, close=lambda: None)


ADAPTER_FACTORIES = {
    "cognodb": cognodb_adapter,
    "auradb": auradb_adapter,
    "memgraph": memgraph_adapter,
    "falkordb": falkordb_adapter,
    "arangodb": arangodb_adapter,
}


def get_adapters(platforms: list[str] | None = None) -> list[Adapter]:
    names = platforms or list(ADAPTER_FACTORIES.keys())
    adapters = []
    for name in names:
        try:
            adapters.append(ADAPTER_FACTORIES[name]())
        except Exception as e:
            print(f"[warn] could not connect to {name}, skipping: {e}")
    return adapters
