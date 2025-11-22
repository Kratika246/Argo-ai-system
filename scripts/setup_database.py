"""
setup_database.py

Initializes the PostgreSQL database for the Argo data project.
It connects to the database and creates the 'argo_metadata', 
'argo_profiles', and 'argo_vertical_profiles' tables 
if they do not already exist.
"""

import psycopg2
from typing import Dict

class ArgoPostgresManager:
    """Manage PostgreSQL database connection and schema creation."""
    
    def __init__(self, host='localhost', database='argo_db', 
                 user='postgres', password='password', port=5432):
        self.connection_params = {
            'host': host,
            'database': database,
            'user': user,
            'password': password,
            'port': port
        }
        self.conn = None
        self.cursor = None
    
    def connect(self) -> bool:
        """Connect to PostgreSQL database."""
        try:
            self.conn = psycopg2.connect(**self.connection_params)
            self.cursor = self.conn.cursor()
            print("✓ Connected to PostgreSQL database")
            return True
        except psycopg2.OperationalError as e:
            print(f"✗ Database connection error. Check host, port, user, or password.")
            print(f"   Error: {e}")
            return False
        except Exception as e:
            print(f"✗ An unexpected error occurred during connection: {e}")
            return False
    
    def create_tables(self):
        """Create tables for Argo data."""
        if not self.conn:
            print("Database not connected. Cannot create tables.")
            return

        # Metadata table
        create_metadata_table = """
        CREATE TABLE IF NOT EXISTS argo_metadata (
            id SERIAL PRIMARY KEY,
            file_name VARCHAR(255) UNIQUE,
            data_type VARCHAR(100),
            format_version VARCHAR(50),
            platform_number VARCHAR(50),
            project_name VARCHAR(255),
            pi_name VARCHAR(255),
            institution VARCHAR(255),
            date_creation TIMESTAMP,
            date_update TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
        
        # Profiles table (flattened data)
        create_profiles_table = """
        CREATE TABLE IF NOT EXISTS argo_profiles (
            id SERIAL PRIMARY KEY,
            profile_id INTEGER,
            platform_number VARCHAR(50),
            file_name VARCHAR(255),
            latitude FLOAT,
            longitude FLOAT,
            date_time TIMESTAMP,
            pressure FLOAT,
            temperature FLOAT,
            salinity FLOAT,
            dissolved_oxygen FLOAT,
            chlorophyll_a FLOAT,
            backscatter FLOAT,
            ph FLOAT,
            nitrate FLOAT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (file_name) REFERENCES argo_metadata(file_name)
        );
        """
        
        # Vertical profiles table (stores array data)
        create_vertical_profiles_table = """
        CREATE TABLE IF NOT EXISTS argo_vertical_profiles (
            id SERIAL PRIMARY KEY,
            profile_id INTEGER,
            platform_number VARCHAR(50),
            file_name VARCHAR(255),
            latitude FLOAT,
            longitude FLOAT,
            date_time TIMESTAMP,
            pressure_array JSONB,
            temperature_array JSONB,
            salinity_array JSONB,
            dissolved_oxygen_array JSONB,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (file_name) REFERENCES argo_metadata(file_name)
        );
        """
        
        # Create indexes
        create_indexes = """
        CREATE INDEX IF NOT EXISTS idx_profiles_location 
            ON argo_profiles(latitude, longitude);
        CREATE INDEX IF NOT EXISTS idx_profiles_date 
            ON argo_profiles(date_time);
        CREATE INDEX IF NOT EXISTS idx_profiles_platform 
            ON argo_profiles(platform_number);
        """
        
        try:
            print("Creating tables and indexes...")
            self.cursor.execute(create_metadata_table)
            self.cursor.execute(create_profiles_table)
            self.cursor.execute(create_vertical_profiles_table)
            self.cursor.execute(create_indexes)
            self.conn.commit()
            print("✓ Database tables created successfully")
        except Exception as e:
            print(f"✗ Error creating tables: {e}")
            self.conn.rollback()
            
    def close(self):
        """Close database connection."""
        if self.cursor:
            self.cursor.close()
        if self.conn:
            self.conn.close()
            print("✓ Database connection closed")

def setup_database(db_config: Dict):
    """Main function to perform database setup."""
    print("=" * 40)
    print("ARGO DATABASE SETUP INITIATED")
    print("=" * 40)
    
    db = ArgoPostgresManager(**db_config)
    if db.connect():
        db.create_tables()
        db.close()
    
    print("=" * 40)
    print("ARGO DATABASE SETUP COMPLETE")
    print("=" * 40)

if __name__ == "__main__":
    
    # ⚠️ IMPORTANT: UPDATE YOUR DATABASE CREDENTIALS HERE ⚠️
    db_config = {
        'host': 'localhost',
        'database': 'argo_db',
        'user': 'postgres',
        'password': 'kratika0511',  # <--- Change this!
        'port': 5432
    }
    
    setup_database(db_config)