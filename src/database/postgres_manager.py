"""PostgreSQL database manager"""
import psycopg2
from psycopg2.extras import execute_values
import pandas as pd
import sys
sys.path.append('../..')
from config.database import DB_CONFIG

class ArgoPostgresManager:
    def __init__(self):
        self.conn = None
        self.cursor = None
    
    def connect(self):
        try:
            self.conn = psycopg2.connect(**DB_CONFIG)
            self.cursor = self.conn.cursor()
            print("[OK] Connected to database")
            return True
        except Exception as e:
            print(f"[ERROR] Connection error: {e}")
            return False
    
    def execute_schema(self, schema_file):
        try:
            with open(schema_file, 'r') as f:
                self.cursor.execute(f.read())
            self.conn.commit()
            print("[OK] Schema executed")
        except Exception as e:
            print(f"[ERROR] Schema error: {e}")
            self.conn.rollback()
    
    def insert_metadata(self, metadata):
        query = """
        INSERT INTO argo_metadata (file_name, platform_number, project_name, institution)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (file_name) DO NOTHING;
        """
        try:
            self.cursor.execute(query, (
                metadata['file_name'],
                metadata.get('platform_number'),
                metadata.get('project_name'),
                metadata.get('institution')
            ))
            self.conn.commit()
        except Exception as e:
            print(f"Error inserting metadata: {e}")
            self.conn.rollback()
    
    def insert_profiles(self, profiles, file_name):
        data = [(
            p.get('profile_id'),
            p.get('platform_number'),
            file_name,
            p.get('latitude'),
            p.get('longitude'),
            p.get('date_time'),
            p.get('temperature'),
            p.get('salinity')
        ) for p in profiles]
        
        query = """
        INSERT INTO argo_profiles 
        (profile_id, platform_number, file_name, latitude, longitude, date_time, temperature, salinity)
        VALUES %s;
        """
        try:
            execute_values(self.cursor, query, data)
            self.conn.commit()
            print(f"[OK] Inserted {len(profiles)} profiles")
        except Exception as e:
            print(f"Error: {e}")
            self.conn.rollback()
    
    def query(self, sql):
        try:
            return pd.read_sql_query(sql, self.conn)
        except Exception as e:
            print(f"Query error: {e}")
            return pd.DataFrame()
    
    def close(self):
        if self.cursor:
            self.cursor.close()
        if self.conn:
            self.conn.close()
