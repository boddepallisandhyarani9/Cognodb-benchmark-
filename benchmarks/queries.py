"""
Same logical queries, expressed in Cypher (CognoDB/AuraDB/Memgraph/FalkorDB)
and AQL (ArangoDB). Keeping both versions side by side here makes it easy to
audit that they're actually equivalent -- reviewers should be able to read
this file and see the comparison is apples-to-apples.
"""

CYPHER = {
    "traversal_1hop": "MATCH (n:Person {id: $id})-->(m) RETURN count(m) AS c",
    "traversal_2hop": "MATCH (n:Person {id: $id})-->()-->(m) RETURN count(m) AS c",
    "traversal_3hop": "MATCH (n:Person {id: $id})-->()-->()-->(m) RETURN count(m) AS c",
    "point_lookup": "MATCH (n:Person {id: $id}) RETURN n",
    "filtered_lookup": "MATCH (n:Person {region: $region}) RETURN n LIMIT 50",
    "aggregation": "MATCH (n:Person) RETURN n.gender AS gender, count(n) AS c ORDER BY c DESC",
    "mixed_read": "MATCH (n:Person {id: $id})-->(m) RETURN count(m) AS c",
    "mixed_write": (
        "MATCH (n:Person {id: $id}) "
        "SET n.completion_percentage = $val"
    ),
}

AQL = {
    "traversal_1hop": (
        "FOR v IN 1..1 OUTBOUND CONCAT('persons/', @id) friend_edges "
        "COLLECT WITH COUNT INTO c RETURN c"
    ),
    "traversal_2hop": (
        "FOR v IN 2..2 OUTBOUND CONCAT('persons/', @id) friend_edges "
        "COLLECT WITH COUNT INTO c RETURN c"
    ),
    "traversal_3hop": (
        "FOR v IN 3..3 OUTBOUND CONCAT('persons/', @id) friend_edges "
        "COLLECT WITH COUNT INTO c RETURN c"
    ),
    "point_lookup": "RETURN DOCUMENT(CONCAT('persons/', @id))",
    "filtered_lookup": (
        "FOR p IN persons FILTER p.region == @region LIMIT 50 RETURN p"
    ),
    "aggregation": (
        "FOR p IN persons COLLECT gender = p.gender WITH COUNT INTO c "
        "SORT c DESC RETURN {gender, c}"
    ),
    "mixed_read": (
        "FOR v IN 1..1 OUTBOUND CONCAT('persons/', @id) friend_edges "
        "COLLECT WITH COUNT INTO c RETURN c"
    ),
    "mixed_write": (
        "UPDATE @id WITH { completion_percentage: @val } IN persons"
    ),
}


def params_for(adapter_kind: str, query_name: str, node_id: int, region: str = "", val: str = "50") -> dict:
    """Builds the right param dict shape for the given query/adapter kind."""
    if query_name in ("traversal_1hop", "traversal_2hop", "traversal_3hop", "point_lookup", "mixed_read"):
        return {"id": str(node_id)} if adapter_kind == "aql" else {"id": node_id}
    if query_name == "filtered_lookup":
        return {"region": region}
    if query_name == "aggregation":
        return {}
    if query_name == "mixed_write":
        return {"id": str(node_id), "val": val} if adapter_kind == "aql" else {"id": node_id, "val": val}
    raise ValueError(f"unknown query: {query_name}")


def query_for(adapter_kind: str, query_name: str) -> str:
    return AQL[query_name] if adapter_kind == "aql" else CYPHER[query_name]
