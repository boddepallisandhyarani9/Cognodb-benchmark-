import os

from dotenv import load_dotenv
from neo4j import GraphDatabase

from cypher_loader import load_platform

load_dotenv()


def main():
    uri = os.environ.get("MEMGRAPH_URI", "bolt://localhost:7688")
    user = os.environ.get("MEMGRAPH_USER", "")
    password = os.environ.get("MEMGRAPH_PASSWORD", "")

    driver = GraphDatabase.driver(uri, auth=(user, password) if user else None)
    driver.verify_connectivity()

    def run_query(cypher: str, params: dict) -> None:
        with driver.session() as session:
            session.run(cypher, params)

    try:
        # Memgraph's index syntax differs slightly from Neo4j's
        load_platform("memgraph", run_query, create_index=False)
        run_query("CREATE INDEX ON :Person(id)", {})
    finally:
        driver.close()


if __name__ == "__main__":
    main()
