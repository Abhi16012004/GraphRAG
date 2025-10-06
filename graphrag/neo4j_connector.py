"""
Neo4j connector module for GraphRAG.

This module provides a Neo4jConnector class to interact with Neo4j databases,
including functions for connection management, query execution, and
graph operations (create, read, update, delete).
"""
from typing import Dict, List, Any, Optional, Union, Tuple
import os
import pandas as pd
from dotenv import load_dotenv
from neo4j import GraphDatabase, Driver, Session, Result
from graphrag.logger import logger

# Load environment variables from .env file if available
load_dotenv()


class Neo4jConnector:
    """Neo4j database connector for GraphRAG application.
    
    Provides methods for connecting to Neo4j, executing queries, and
    managing graph data operations.
    """

    def __init__(
        self,
        uri: Optional[str] = None,
        username: Optional[str] = None,
        password: Optional[str] = None,
        database: Optional[str] = "neo4j",
    ):
        """Initialize Neo4j connector.
        
        Args:
            uri: Neo4j connection URI. If None, will use NEO4J_URI environment variable.
            username: Neo4j username. If None, will use NEO4J_USERNAME environment variable.
            password: Neo4j password. If None, will use NEO4J_PASSWORD environment variable.
            database: Neo4j database name. Defaults to "neo4j".
        """
        self.uri = uri or os.getenv("NEO4J_URI", "neo4j://localhost:7687")
        self.username = username or os.getenv("NEO4J_USERNAME", "neo4j")
        self.password = password or os.getenv("NEO4J_PASSWORD", "")
        self.database = database
        self.driver = None
        logger.info(f"Neo4j connector initialized for URI: {self.uri}")
        
    def connect(self) -> None:
        """Establish connection to Neo4j database."""
        if self.driver is None:
            try:
                self.driver = GraphDatabase.driver(
                    self.uri, auth=(self.username, self.password)
                )
                # Test the connection
                self.driver.verify_connectivity()
                logger.info("Successfully connected to Neo4j database")
            except Exception as e:
                logger.error(f"Failed to connect to Neo4j: {e}")
                raise
    
    def close(self) -> None:
        """Close the Neo4j connection."""
        if self.driver is not None:
            self.driver.close()
            self.driver = None
            logger.info("Neo4j connection closed")
    
    def __enter__(self) -> 'Neo4jConnector':
        """Context manager entry point."""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """Context manager exit point."""
        self.close()
    
    def get_session(self) -> Session:
        """Get a new Neo4j session.
        
        Returns:
            A new Neo4j session.
        """
        if self.driver is None:
            self.connect()
        return self.driver.session(database=self.database)
    
    def run_query(
        self, 
        query: str, 
        parameters: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Execute a Cypher query and return the results.
        
        Args:
            query: Cypher query string.
            parameters: Query parameters.
            
        Returns:
            List of records as dictionaries.
        """
        if parameters is None:
            parameters = {}
            
        try:
            with self.get_session() as session:
                result = session.run(query, parameters)
                records = [record.data() for record in result]
                logger.info(f"Query executed successfully: {query[:50]}...")
                return records
        except Exception as e:
            logger.error(f"Error executing query: {e}")
            logger.error(f"Query: {query}")
            logger.error(f"Parameters: {parameters}")
            raise
    
    def execute_query(
        self, 
        query: str, 
        parameters: Optional[Dict[str, Any]] = None,
        return_summary: bool = False
    ) -> Union[List[Dict[str, Any]], Tuple[List[Dict[str, Any]], Any]]:
        """Execute a Cypher query with parameters and optionally return summary.
        
        Args:
            query: Cypher query string.
            parameters: Query parameters.
            return_summary: If True, return both records and summary.
            
        Returns:
            List of records or tuple of (records, summary).
        """
        if parameters is None:
            parameters = {}
            
        try:
            with self.get_session() as session:
                result = session.run(query, parameters)
                records = [record.data() for record in result]
                
                if return_summary:
                    summary = result.consume()
                    logger.info(f"Query stats: {summary.counters}")
                    return records, summary
                return records
        except Exception as e:
            logger.error(f"Error executing query: {e}")
            logger.error(f"Query: {query}")
            logger.error(f"Parameters: {parameters}")
            raise

    # Graph-wide operations
    def clear_database(self) -> None:
        """Clear all data from the database (USE WITH CAUTION!)."""
        try:
            self.run_query("MATCH (n) DETACH DELETE n")
            logger.warning("Database cleared - all nodes and relationships deleted")
        except Exception as e:
            logger.error(f"Error clearing database: {e}")
            raise
            
    # Business-specific methods for GraphRAG
    def create_user_node(self, user_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a User node from user data.
        
        Args:
            user_data: Dictionary containing user properties.
            
        Returns:
            The created User node.
        """
        # Check if user ID is valid
        if 'ownerId' not in user_data or pd.isna(user_data['ownerId']):
            logger.warning("Skipping User creation - invalid or missing ownerId")
            return None
            
        # Clean NaN values from properties
        clean_data = {k: v for k, v in user_data.items() if not pd.isna(v)}
        
        # Use MERGE pattern with explicit key
        query = """
        MERGE (n:User {ownerId: $ownerId})
        ON CREATE SET n = $properties
        RETURN n
        """
        
        records = self.run_query(
            query, 
            {
                "ownerId": clean_data.get("ownerId", ""),
                "properties": clean_data
            }
        )
        logger.info(f"Created or merged User node with ownerId: {clean_data.get('ownerId', '')}")
        return records[0]["n"] if records else None
    
    def create_business_process_node(
        self, 
        bp_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Create a BusinessProcess node from BP data.
        
        Args:
            bp_data: Dictionary containing business process properties.
            
        Returns:
            The created BusinessProcess node.
        """
        # Check if business process UUID is valid
        if 'uuid' not in bp_data or pd.isna(bp_data['uuid']):
            logger.warning("Skipping BusinessProcess creation - invalid or missing uuid")
            return None
            
        # Clean NaN values from properties
        clean_data = {k: v for k, v in bp_data.items() if not pd.isna(v)}
        
        # Use MERGE pattern with explicit key
        query = """
        MERGE (n:BusinessProcess {uuid: $uuid})
        ON CREATE SET n = $properties
        RETURN n
        """
        
        records = self.run_query(
            query, 
            {
                "uuid": clean_data.get("uuid", ""),
                "properties": clean_data
            }
        )
        logger.info(f"Created or merged BusinessProcess node with uuid: {clean_data.get('uuid', '')}")
        return records[0]["n"] if records else None
    
    def create_business_unit_node(
        self, 
        bu_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Create a BusinessUnit node from BU data.
        
        Args:
            bu_data: Dictionary containing business unit properties.
            
        Returns:
            The created BusinessUnit node.
        """        
        # For MERGE operations, we need to specify properties individually
        # We can't use parameter maps directly in MERGE patterns
        query = """
        MERGE (n:BusinessUnit {bpUnitName: $bpUnitName})
        ON CREATE SET n = $properties
        RETURN n
        """
        
        records = self.run_query(
            query, 
            {
                "bpUnitName": bu_data.get("bpUnitName", ""),
                "properties": bu_data
            }
        )
        logger.info(f"Created or merged BusinessUnit node with name: {bu_data.get('bpUnitName', '')}")
        return records[0]["n"] if records else None
    

    def get_graph_statistics(self) -> Dict[str, int]:
        """Get database statistics about nodes and relationships.
        
        Returns:
            Dictionary with counts of different node types and relationships.
        """
        stats = {}
        
        # Count node labels
        query = """
        CALL db.labels() YIELD label
        CALL apoc.cypher.run(
            "MATCH (n:`" + label + "`) RETURN count(n) AS count", {}
        ) YIELD value
        RETURN label, value.count AS count
        """
        
        try:
            for record in self.run_query(query):
                stats[f"{record['label']}s"] = record["count"]
                
            # Count relationship types
            query = """
            CALL db.relationshipTypes() YIELD relationshipType
            CALL apoc.cypher.run(
                "MATCH ()-[r:`" + relationshipType + "`]->() RETURN count(r) AS count", {}
            ) YIELD value
            RETURN relationshipType, value.count AS count
            """
            
            for record in self.run_query(query):
                stats[f"{record['relationshipType']}_relationships"] = record["count"]
                
            return stats
        except Exception as e:
            logger.error(f"Error getting graph statistics: {e}")
            return {"error": "Failed to get statistics"}
