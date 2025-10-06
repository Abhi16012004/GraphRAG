import os
import sys
import traceback
import pandas as pd
import argparse
from dotenv import load_dotenv
from graphrag.logger import logger
from graphrag.neo4j_connector import Neo4jConnector

# Load environment variables
load_dotenv()


def read_csv(file_path: str) -> pd.DataFrame:
    """Reads a CSV file and returns a DataFrame."""
    return pd.read_csv(file_path)


def dataframe_info(df: pd.DataFrame) -> None:
    """Prints basic information about the DataFrame."""
    logger.info("DataFrame Info:")
    print(df.info())
    logger.info("DataFrame Columns:")
    print(df.columns)
    logger.info("DataFrame Head:")
    print(df.head())


def preprocess_data(df: pd.DataFrame) -> pd.DataFrame:
    """Preprocesses the DataFrame (e.g., handling missing values)."""
    # Check for NA values and log their count
    logger.info(f"Missing values before preprocessing:\n{df.isna().sum()}")

    # Replace NA values based on column data type
    for column in df.columns:
        if df[column].dtype == 'object':  # String/object columns
            df[column].fillna("unknown", inplace=True)
        elif pd.api.types.is_numeric_dtype(df[column]):  # Numeric columns
            df[column].fillna(0, inplace=True)
        elif pd.api.types.is_datetime64_dtype(df[column]):  # Date columns
            df[column].fillna(pd.Timestamp.now().date(), inplace=True)
        elif pd.api.types.is_bool_dtype(df[column]):  # Boolean columns
            df[column].fillna(False, inplace=True)
        else:  # Other types
            df[column].fillna("unknown", inplace=True)

    logger.info(f"Missing values after preprocessing:\n{df.isna().sum()}")
    return df


def export_to_neo4j(merged_data: pd.DataFrame) -> None:
    """Export processed data to Neo4j.
    
    Args:
        merged_data: Preprocessed and merged DataFrame.
    """
    logger.info("Starting Neo4j export...")
    
    # Create Neo4j connector
    try:
        uri = os.getenv("NEO4J_URI")
        username = os.getenv("NEO4J_USERNAME")
        password = os.getenv("NEO4J_PASSWORD")
        database = os.getenv("NEO4J_DATABASE", "neo4j")
        logger.info(f"Connecting to Neo4j at {uri} with user {username} and database {database}")
        with Neo4jConnector(uri=uri, username=username, password=password, database=database) as connector:
            # First, clear the database if needed (optional)
            # connector.clear_database()
            
            # Create Business Units
            bu_data = merged_data[['bpUnitId', 'bpUnitName']].drop_duplicates()
            created_bu_count = 0
            for _, row in bu_data.iterrows():
                properties = row.to_dict()
                # Skip rows with missing or NaN bpUnitName
                if 'bpUnitName' not in properties or pd.isna(properties['bpUnitName']):
                    continue
                node = connector.create_business_unit_node(properties)
                if node:
                    created_bu_count += 1
            logger.info(f"Exported {created_bu_count} Business Units to Neo4j")
            
            # Create Users
            user_columns = [
                'userName', 'userProfile', 'ownerId', 'email'
            ]
            user_data = merged_data[user_columns].drop_duplicates(subset=['ownerId'])
            created_user_count = 0
            for _, row in user_data.iterrows():
                properties = row.to_dict()
                # Skip rows with missing or NaN ownerId
                if 'ownerId' not in properties or pd.isna(properties['ownerId']):
                    continue
                node = connector.create_user_node(properties)
                if node:
                    created_user_count += 1
            logger.info(f"Exported {created_user_count} Users to Neo4j")
            
            # Create Business Processes
            bp_columns = [
                'uuid', 'processName', 'processDescription', 'processData',
                'ownerId', 'createdDate', 'updatedDate', 'bpUnitName',
                'approvalStatus', 'reviewer', 'submissionTime', 'attestationDate',
                'is_deleted'
            ]
            bp_data = merged_data[bp_columns].drop_duplicates(subset=['uuid'])
            created_bp_count = 0
            for _, row in bp_data.iterrows():
                properties = row.to_dict()
                # Skip rows with missing or NaN uuid
                if 'uuid' not in properties or pd.isna(properties['uuid']):
                    continue
                node = connector.create_business_process_node(properties)
                if node:
                    created_bp_count += 1
            logger.info(f"Exported {len(bp_data)} Business Processes to Neo4j")
            
            # Create relationships - User OWNS BusinessProcess
            logger.info("Creating User-BusinessProcess relationships...")
            query = """
            MATCH (u:User), (bp:BusinessProcess)
            WHERE u.ownerId = bp.ownerId
            MERGE (u)-[r:OWNS]->(bp)
            RETURN count(r) as relationship_count
            """
            result = connector.run_query(query)
            if result:
                count = result[0]['relationship_count']
                logger.info(f"Created {count} OWNS relationships")
            
            # Create relationships - BusinessProcess BELONGS_TO BusinessUnit
            logger.info("Creating BusinessProcess-BusinessUnit relationships...")
            query = """
            MATCH (bp:BusinessProcess), (bu:BusinessUnit)
            WHERE bp.bpUnitName = bu.bpUnitName AND bp.bpUnitName IS NOT NULL
            MERGE (bp)-[r:BELONGS_TO]->(bu)
            RETURN count(r) as relationship_count
            """
            result = connector.run_query(query)
            if result:
                count = result[0]['relationship_count']
                logger.info(f"Created {count} BELONGS_TO relationships")
                
            # Get graph statistics
            stats = connector.get_graph_statistics()
            logger.info(f"Neo4j Graph Statistics: {stats}")
            
    except Exception as e:
        logger.error(f"Error exporting to Neo4j: {e}")
        # Print detailed exception information for debugging
        traceback.print_exc()
        # Log stack trace
        logger.error(f"Stack trace: {traceback.format_exc()}")


if __name__ == "__main__":
    # Parse command line arguments
    parser = argparse.ArgumentParser(description="GraphRAG data processor")
    parser.add_argument(
        "--export-to-neo4j",
        action="store_true",
        help="Export processed data to Neo4j"
    )
    args = parser.parse_args()
    
    try:
        user_data = read_csv("data/user_dev.csv")
        businessProcess_data = read_csv("data/bp_dev.csv")
        businsessUnit_data = read_csv("data/bu_dev.csv")
        logger.info("CSV files read successfully.")
        dataframe_info(user_data)
        logger.info("-" * 40)
        dataframe_info(businessProcess_data)
        logger.info("-" * 40)
        dataframe_info(businsessUnit_data)
        user_data = preprocess_data(user_data)
        columns_to_drop = [
            'hashed_password', 'is_active', 'is_superuser', 'is_verified'
        ]
        user_data = user_data.drop(columns=columns_to_drop)
        # Rename id to ownerId for column name consistency
        user_data = user_data.rename(columns={'id': 'ownerId'})
        logger.info("Data preprocessing completed.")
        dataframe_info(user_data)
        businessProcess_data = preprocess_data(businessProcess_data)
        logger.info("Data preprocessing completed.")
        dataframe_info(businessProcess_data)
        # Merge user data with business process data
        user_data_merged_bp = pd.merge(
            user_data,
            businessProcess_data,
            on='ownerId',
            how='left'
        )
        logger.info("DataFrames merged successfully.")
        dataframe_info(user_data_merged_bp)
        
        # Merge with business unit data using bpUnitName
        user_bp_bu_merged = pd.merge(
            user_data_merged_bp,
            businsessUnit_data,
            on='bpUnitName',
            how='left'
        )
        logger.info("Final DataFrame after merging with Business Unit:")
        dataframe_info(user_bp_bu_merged)
        
        # Export to Neo4j if requested
        if args.export_to_neo4j:
            export_to_neo4j(user_bp_bu_merged)

    except Exception as e:
        logger.error(f"Error processing data: {e}")
