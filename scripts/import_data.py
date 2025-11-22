"""Import Argo NetCDF files into PostgreSQL"""
import sys
import glob
sys.path.append('..')
from src.data_processing.netcdf_parser import ArgoNetCDFParser
from src.database.postgres_manager import ArgoPostgresManager

def import_data(file_pattern='../argo_data/*.nc'):
    files = glob.glob(file_pattern)
    if not files:
        print(f"No files found matching: {file_pattern}")
        return
    
    db = ArgoPostgresManager()
    if not db.connect():
        return
    
    db.execute_schema('../database/schema.sql')
    
    for i, file_path in enumerate(files, 1):
        print(f"\n[{i}/{len(files)}] Processing: {file_path}")
        parser = ArgoNetCDFParser(file_path)
        
        if parser.open_file():
            metadata = parser.extract_metadata()
            profiles = parser.extract_profiles()
            
            db.insert_metadata(metadata)
            db.insert_profiles(profiles, metadata['file_name'])
            parser.close()
    
    db.close()
    print("\n[OK] Import complete!")

if __name__ == "__main__":
    import_data()
