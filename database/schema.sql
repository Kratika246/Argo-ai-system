-- Argo Database Schema

CREATE TABLE IF NOT EXISTS argo_metadata (
    id SERIAL PRIMARY KEY,
    file_name VARCHAR(255) UNIQUE NOT NULL,
    data_type VARCHAR(100),
    platform_number VARCHAR(50),
    project_name VARCHAR(255),
    institution VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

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
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (file_name) REFERENCES argo_metadata(file_name) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS conversation_history (
    id SERIAL PRIMARY KEY,
    session_id VARCHAR(255),
    user_message TEXT,
    bot_response TEXT,
    intent VARCHAR(100),
    confidence FLOAT,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_profiles_location ON argo_profiles(latitude, longitude);
CREATE INDEX IF NOT EXISTS idx_profiles_date ON argo_profiles(date_time);
CREATE INDEX IF NOT EXISTS idx_profiles_platform ON argo_profiles(platform_number);
