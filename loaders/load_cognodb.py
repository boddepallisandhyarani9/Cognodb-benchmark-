import os

from dotenv import load_dotenv
from neo4j import GraphDatabase

from cypher_loader import load_platform

load_dotenv()


def main():
    uri = os.environ["COGNODB_URI"]
    user = os.environ["COGNODB_USER"]
    password = os.environ["COGNODB_PASSWORD"]

    driver = GraphDatabase.driver(uri, auth=(user, password))
    driver.verify_connectivity()

    session_holder = {"session": driver.session()}

    def run_query(cypher, params):
        try:
            session_holder["session"].run(cypher, params).consume()
        except Exception:
            try:
                session_holder["session"].close()
            except Exception:
                pass
            session_holder["session"] = driver.session()
            session_holder["session"].run(cypher, params).consume()

    try:
        load_platform("cognodb", run_query)
    finally:
        session_holder["session"].close()
        driver.close()


if __name__ == "__main__":
    main()
