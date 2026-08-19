import os
import sys

from dotenv import load_dotenv
from neo4j import GraphDatabase

load_dotenv()

DELETE_BATCH = """
MATCH (n)
WITH n LIMIT 2000
DETACH DELETE n
RETURN count(n) AS deleted
"""

PLATFORM_ENV = {
    "cognodb": ("COGNODB_URI", "COGNODB_USER", "COGNODB_PASSWORD"),
    "auradb": ("AURA_URI", "AURA_USER", "AURA_PASSWORD"),
    "memgraph": ("MEMGRAPH_URI", "MEMGRAPH_USER", "MEMGRAPH_PASSWORD"),
}


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in PLATFORM_ENV:
        print("usage: python loaders/clear_database.py <cognodb|auradb|memgraph>")
        sys.exit(1)

    platform = sys.argv[1]
    uri_key, user_key, pass_key = PLATFORM_ENV[platform]
    uri = os.environ[uri_key]
    user = os.environ.get(user_key, "")
    password = os.environ.get(pass_key, "")

    driver = GraphDatabase.driver(uri, auth=(user, password) if user else None)
    driver.verify_connectivity()

    total_deleted = 0
    with driver.session() as session:
        while True:
            result = session.run(DELETE_BATCH)
            deleted = result.single()["deleted"]
            total_deleted += deleted
            print(f"  deleted {deleted} (total: {total_deleted})")
            if deleted == 0:
                break

    driver.close()
    print(f"done. {platform} is now empty ({total_deleted} nodes removed).")


if __name__ == "__main__":
    main()
