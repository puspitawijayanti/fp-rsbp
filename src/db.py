import os
from dotenv import load_dotenv
from neo4j import GraphDatabase

load_dotenv()

# Project data lives in its own database so that loading (which clears the target database) never
# touches other databases on the same Neo4j instance (e.g. Neo4j Desktop DBMSs used for other work).
DATABASE = os.getenv("NEO4J_DATABASE", "disasteraid")


def get_driver():
    return GraphDatabase.driver(
        os.getenv("NEO4J_URI", "bolt://localhost:7687"),
        auth=(os.getenv("NEO4J_USER", "neo4j"), os.getenv("NEO4J_PASSWORD", "aidkb12345")),
        notifications_min_severity="OFF",  # "relationship type does not exist" warnings are expected on a fresh graph
    )


def ensure_database(driver):
    """Create the project database if it does not exist (needs Neo4j Enterprise/Desktop; Community only has 'neo4j')."""
    if DATABASE in ("neo4j", "system"):
        return
    driver.execute_query(f"CREATE DATABASE {DATABASE} IF NOT EXISTS WAIT", database_="system")


def run(driver, query, **params):
    records, _, _ = driver.execute_query(query, database_=DATABASE, **params)
    return [r.data() for r in records]
