from neo4j import GraphDatabase
from neo4j.exceptions import Neo4jError

from app.core.config import settings


def check_neo4j_health() -> tuple[bool, str]:
    try:
        driver = GraphDatabase.driver(
            settings.neo4j_uri,
            auth=(settings.neo4j_user, settings.neo4j_password),
        )
        with driver.session(database=settings.neo4j_db) as session:
            session.run("RETURN 1 AS ok").single()
        driver.close()
        return True, "connected"
    except Neo4jError as exc:
        return False, str(exc.__class__.__name__)
    except Exception as exc:  # pragma: no cover - startup diagnostics
        return False, str(exc.__class__.__name__)

