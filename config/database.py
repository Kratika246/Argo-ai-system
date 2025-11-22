"""Database configuration and connection management"""
import os
from dotenv import load_dotenv
import psycopg2
from psycopg2.pool import SimpleConnectionPool

load_dotenv()

DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'port': int(os.getenv('DB_PORT', 5432)),
    'database': os.getenv('DB_NAME', 'argo_db'),
    'user': os.getenv('DB_USER', 'postgres'),
    'password': os.getenv('DB_PASSWORD', '')
}

connection_pool = None

def get_connection_pool():
    global connection_pool
    if connection_pool is None:
        connection_pool = SimpleConnectionPool(minconn=1, maxconn=10, **DB_CONFIG)
    return connection_pool

def get_connection():
    return get_connection_pool().getconn()

def return_connection(conn):
    get_connection_pool().putconn(conn)
