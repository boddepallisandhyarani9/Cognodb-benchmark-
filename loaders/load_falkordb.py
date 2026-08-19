import os

from dotenv import load_dotenv
from falkordb import FalkorDB

from cypher_loader import load_platform

load_dotenv()


def main():
    host = os.environ.get("FALKORDB_HOST", "localhost")
    port = int(os.environ.get("FALKORDB_PORT", 6380))
    username = os.environ.get("FALKORDB_USER", "") or None
    password = os.environ.get("FALKORDB_PASSWORD", "") or None

    db = FalkorDB(host=host, port=port, username=username, password=password, ssl=True)
    graph = db.select_graph("benchmark")

    def run_query(cypher, params):
        graph.query(cypher, params)

    try:
        graph.query("CREATE INDEX FOR (p:Person) ON (p.id)", {})
    except Exception as e:
        print(f"  [warn] index creation failed/unsupported on falkordb: {e}")

    load_platform("falkordb", run_query, create_index=False)


if __name__ == "__main__":
    main()
