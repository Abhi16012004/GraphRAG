"""
Example usage of the Neo4j connector.

This script demonstrates how to use the Neo4jConnector class
to interact with a Neo4j database.
"""
import os
import pandas as pd
from dotenv import load_dotenv
from graphrag.neo4j_connector import Neo4jConnector
from graphrag.logger import logger

# Load environment variables
load_dotenv()


def create_sample_graph():
    """Create a sample graph in Neo4j."""
    # Create connector instance using environment variables
    connector = Neo4jConnector()
    
    try:
        # Connect to Neo4j
        connector.connect()
        logger.info("Connected to Neo4j database")
        
        # Create sample nodes
        alice = connector.create_node("Person", {"name": "Alice", "age": 30})
        bob = connector.create_node("Person", {"name": "Bob", "age": 40})
        
        # Create relationship
        connector.run_query("""
            MATCH (a:Person {name: $name1}), (b:Person {name: $name2})
            CREATE (a)-[r:KNOWS {since: $since}]->(b)
            RETURN r
        """, {"name1": "Alice", "name2": "Bob", "since": 2020})
        
        # Query the graph
        results = connector.run_query("""
            MATCH (a:Person)-[r:KNOWS]->(b:Person)
            RETURN a.name as person1, b.name as person2, r.since as since
        """)
        
        # Display results
        for record in results:
            logger.info(f"{record['person1']} knows {record['person2']} since {record['since']}")
            
    finally:
        # Close the connection
        connector.close()


def load_data_from_csv(csv_path, neo4j_connector):
    """Load data from CSV file into Neo4j.
    
    Args:
        csv_path: Path to CSV file.
        neo4j_connector: Instance of Neo4jConnector.
    """
    try:
        # Load CSV into pandas DataFrame
        df = pd.read_csv(csv_path)
        logger.info(f"Loaded {len(df)} rows from {csv_path}")
        
        # Process each row
        for _, row in df.iterrows():
            # Convert row to dictionary
            data = row.to_dict()
            
            # Determine node type based on file name
            if "user" in csv_path.lower():
                neo4j_connector.create_user_node(data)
            elif "bp" in csv_path.lower():
                neo4j_connector.create_business_process_node(data)
            elif "bu" in csv_path.lower():
                neo4j_connector.create_business_unit_node(data)
                
        logger.info(f"Successfully imported data from {csv_path}")
        
    except Exception as e:
        logger.error(f"Error loading data from {csv_path}: {e}")


def import_all_data_to_neo4j():
    """Import all CSV data into Neo4j."""
    # Create connector
    connector = Neo4jConnector()
    
    try:
        # Connect to Neo4j
        connector.connect()
        
        # Import data from CSV files
        load_data_from_csv("data/user_dev.csv", connector)
        load_data_from_csv("data/bp_dev.csv", connector)
        load_data_from_csv("data/bu_dev.csv", connector)
        
        # Create relationships
        # 1. Link users to business processes they own
        query = """
        MATCH (u:User), (bp:BusinessProcess)
        WHERE u.ownerId = bp.ownerId
        CREATE (u)-[r:OWNS]->(bp)
        RETURN count(r) as relationships_created
        """
        result = connector.run_query(query)
        logger.info(f"Created {result[0]['relationships_created']} OWNS relationships")
        
        # 2. Link business processes to business units
        query = """
        MATCH (bp:BusinessProcess), (bu:BusinessUnit)
        WHERE bp.bpUnitName = bu.bpUnitName
        CREATE (bp)-[r:BELONGS_TO]->(bu)
        RETURN count(r) as relationships_created
        """
        result = connector.run_query(query)
        logger.info(f"Created {result[0]['relationships_created']} BELONGS_TO relationships")
        
        # Get statistics
        stats = connector.get_graph_statistics()
        logger.info(f"Graph statistics: {stats}")
        
    finally:
        # Close the connection
        connector.close()


if __name__ == "__main__":
    # Uncomment one of these functions to run
    # create_sample_graph()
    # import_all_data_to_neo4j()
    
    # Example of using context manager
    with Neo4jConnector() as connector:
        # Simple query to check database connection
        try:
            result = connector.run_query("RETURN 1 as test")
            logger.info(f"Database connection test: {result}")
        except Exception as e:
            logger.error(f"Database connection failed: {e}")