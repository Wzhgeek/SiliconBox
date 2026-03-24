from neo4j import GraphDatabase
import os
from dotenv import load_dotenv

load_dotenv()

URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
USER = os.getenv("NEO4J_USERNAME", "neo4j")
PASSWORD = os.getenv("NEO4J_PASSWORD", "neo4j_local_pwd")

driver = GraphDatabase.driver(URI, auth=(USER, PASSWORD))


LABEL_MAP = {
    "Person": "Person",
    "Organization": "Organization",
    "Location": "Location",
    "Event": "Event",
    "Evidence": "Evidence"
}


def merge_document_and_chunk(tx, data):
    tx.run(
        """
        MERGE (d:Document {id: $document_id})
        ON CREATE SET d.title = $document_id

        MERGE (c:Chunk {id: $chunk_id})
        SET c.text = $text

        MERGE (d)-[:HAS_CHUNK]->(c)
        """,
        document_id=data["document_id"],
        chunk_id=data["chunk_id"],
        text=data["text"]
    )


def merge_entity(tx, entity, chunk_id):
    entity_type = entity.get("type")
    label = LABEL_MAP.get(entity_type)
    if not label:
        return

    props = dict(entity)
    entity_id = props.pop("id", None)
    name = props.pop("name", None)

    if not entity_id or not name:
        return

    aliases = props.get("aliases", [])
    if aliases is None:
        aliases = []
    if not isinstance(aliases, list):
        aliases = [str(aliases)]
    props["aliases"] = aliases

    query = f"""
    MERGE (e:{label} {{id: $id}})
    SET e.name = $name
    SET e += $extra_props
    WITH e
    MATCH (c:Chunk {{id: $chunk_id}})
    MERGE (c)-[:MENTIONS]->(e)
    """

    tx.run(
        query,
        id=entity_id,
        name=name.strip(),
        extra_props=props,
        chunk_id=chunk_id
    )


def merge_relation(tx, relation):
    allowed = {
        "INVOLVED_IN",
        "HAPPENED_AT",
        "MEMBER_OF",
        "SUPPORTS",
        "RELATED_TO"
    }

    rel_type = relation.get("type")
    start_id = relation.get("start_id")
    end_id = relation.get("end_id")

    if not rel_type or not start_id or not end_id:
        return

    if rel_type not in allowed:
        return

    query = f"""
    MATCH (a {{id: $start_id}})
    MATCH (b {{id: $end_id}})
    MERGE (a)-[r:{rel_type}]->(b)
    """

    tx.run(
        query,
        start_id=start_id,
        end_id=end_id
    )


def import_extraction(data: dict):
    with driver.session() as session:
        session.execute_write(merge_document_and_chunk, data)

        for entity in data.get("entities", []):
            session.execute_write(merge_entity, entity, data["chunk_id"])

        for relation in data.get("relations", []):
            session.execute_write(merge_relation, relation)


def close_driver():
    driver.close()