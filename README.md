# GraphRAG

A graph-based RAG (Retrieval-Augmented Generation) system using Neo4j for storing and querying structured data.

## Setup

1. Clone this repository:
   ```
   git clone https://github.com/Abhi16012004/GraphRAG.git
   cd GraphRAG
   ```

2. Install dependencies:
   ```
   poetry install
   ```

3. Configure Neo4j connection:
   ```
   cp .env.template .env
   ```
   
   Edit the `.env` file with your Neo4j credentials.

## Usage

### Process CSV Data

To process the CSV data without exporting to Neo4j:

```
poetry run python -m graphrag
```

### Process and Export to Neo4j

To process the CSV data and export it to Neo4j:

```
poetry run python -m graphrag --export-to-neo4j
```

### Neo4j Connector

The project includes a Neo4j connector class that simplifies interaction with the Neo4j database:

```python
from graphrag.neo4j_connector import Neo4jConnector

# Using with context manager
with Neo4jConnector() as connector:
    results = connector.run_query("MATCH (n) RETURN count(n) as node_count")
    print(f"Total nodes: {results[0]['node_count']}")
    
# Manual connection management
connector = Neo4jConnector()
connector.connect()
try:
    # Create a node
    node = connector.create_node("Person", {"name": "John", "age": 30})
    print(f"Created node: {node}")
    
    # Query the graph
    results = connector.run_query(
        "MATCH (p:Person) WHERE p.name = $name RETURN p", 
        {"name": "John"}
    )
    print(results)
finally:
    connector.close()
```

## Neo4j Data Model

The data model in Neo4j consists of:

### Nodes
- **User**: Represents a user in the system
- **BusinessProcess**: Represents a business process
- **BusinessUnit**: Represents a business unit

### Relationships
- **OWNS**: Links a User to a BusinessProcess they own
- **BELONGS_TO**: Links a BusinessProcess to a BusinessUnit

## Example Queries

Here are some example Cypher queries to run in Neo4j Browser:

### Find all business processes owned by a user:
```cypher
MATCH (u:User {userName: "Alice"})-[:OWNS]->(bp:BusinessProcess)
RETURN u.userName, bp.processName
```

### Find all business processes in a specific business unit:
```cypher
MATCH (bp:BusinessProcess)-[:BELONGS_TO]->(bu:BusinessUnit {bpUnitName: "Consumer Banking"})
RETURN bp.processName, bp.processDescription
```

### Find users and their business processes with approval status:
```cypher
MATCH (u:User)-[:OWNS]->(bp:BusinessProcess)
WHERE bp.approvalStatus = "Approved"
RETURN u.userName, bp.processName, bp.submissionTime, bp.attestationDate
```
