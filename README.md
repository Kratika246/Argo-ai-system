# Argo Ocean Data Pipeline

A Python-based pipeline for extracting Argo oceanographic data from NetCDF files and loading it into PostgreSQL for analysis.

## Features

- Extracts temperature, salinity, and pressure data from Argo NetCDF files
- Supports both profile and trajectory files
- Stores data in normalized PostgreSQL schema
- Provides SQL views for easy querying

## Database Schema

- `argo_metadata` - File metadata
- `argo_profiles` - Profile locations and timing
- `argo_vertical_data` - Vertical measurements (pressure, temperature, salinity)
- `argo_complete` - View joining all tables

## Requirements

- Python 3.7+
- PostgreSQL 12+
- Required packages (see requirements.txt)

## Installation

1. Clone this repository
2. Install dependencies: `pip install -r requirements.txt`
3. Create PostgreSQL database: `createdb argo_db`
4. Update database credentials in `netcdf_to_postgres.py`

## Usage
```bash

pip install -r requirements.txt

# Download netcdf files
python download_argo_data.py

# Import NetCDF files
python netcdf_to_postgres.py

# Query data
psql -U postgres -d argo_db
SELECT * FROM argo_complete LIMIT 10;
```

## Data Sources

Argo float data from: https://www.ocean-ops.org/board/wa/Platform

## License

MIT License
