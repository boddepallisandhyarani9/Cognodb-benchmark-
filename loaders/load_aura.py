import os

from dotenv import load_dotenv
from neo4j import GraphDatabase

from cypher_loader import load_platform

load_dotenv()


def main():
    uri = os.environ["AURA_URI"]
    user = os.environ["AURA_USER"]
    password = os.environ["AURA_PASSWORD"]

    driver = GraphDatabase.driver(uri, auth=(user, password))
    driver.verify_connectivity()

    def run_query(cypher: str, params: dict) -> None:
        with driver.session() as session:
            session.run(cypher, params)

    try:
        load_platform("auradb", run_query)
    finally:
        driver.close()


if __name__ == "__main__":
    main()
