"""
NetCDF to PostgreSQL Converter for Argo Ocean Data
Extracts ALL data from Argo NetCDF files and stores in PostgreSQL database
"""
import netCDF4 as nc
import numpy as np
import psycopg2
from psycopg2.extras import execute_values
import pandas as pd
from datetime import datetime
import os
import glob
from typing import Dict, List, Any, Union
import json

class ArgoNetCDFParser:
    """Parse Argo NetCDF files and extract ALL oceanographic data"""
    
    def __init__(self, netcdf_file: str):
        self.file_path = netcdf_file
        self.dataset = None
        self.metadata = {}
        self.profiles = []
    
    def open_file(self):
        """Open NetCDF file"""
        try:
            self.dataset = nc.Dataset(self.file_path, 'r')
            print(f"✓ Opened: {os.path.basename(self.file_path)}")
            
            # Debug: Print file structure
            print(f"  Dimensions: {dict(self.dataset.dimensions)}")
            print(f"  Global attributes: {list(self.dataset.ncattrs())[:10]}...")
            print(f"  Variables: {len(list(self.dataset.variables.keys()))} total")
            
            return True
        except Exception as e:
            print(f"✗ Error opening file: {e}")
            return False
    
    def _format_argo_date(self, date_str: Union[str, bytes]) -> str or None:
        """Convert Argo date string (YYYYMMDDhhmmss) to ISO format (TIMESTAMP)"""
        if isinstance(date_str, bytes):
            date_str = date_str.decode('utf-8')
        if not isinstance(date_str, str):
            return None
        date_str = date_str.strip()
        if date_str and date_str != 'Unknown' and len(date_str) == 14:
            try:
                dt_obj = datetime.strptime(date_str, '%Y%m%d%H%M%S')
                return dt_obj.isoformat()
            except ValueError:
                return None
        return None
    
    def _safe_extract_string(self, attr_name: str, default: str = 'Unknown') -> str:
        """Safely extract string attribute from NetCDF"""
        try:
            # First try as global attribute
            if hasattr(self.dataset, attr_name):
                value = getattr(self.dataset, attr_name)
            # Then try as variable
            elif attr_name in self.dataset.variables:
                var = self.dataset.variables[attr_name]
                
                # Check if this is a per-profile variable (N_PROF dimension)
                if hasattr(var, 'dimensions') and 'N_PROF' in var.dimensions:
                    # Take only the FIRST profile's value to avoid repetition
                    value = var[0] if len(var.shape) > 0 else var[:]
                else:
                    value = var[:] if hasattr(var, '__getitem__') else var
                
                # Handle character arrays
                if isinstance(value, np.ndarray):
                    if value.dtype.kind in ['S', 'U']:  # String types
                        value = ''.join([c.decode('utf-8') if isinstance(c, bytes) else str(c) 
                                       for c in value.flatten()]).strip().rstrip('-').strip()
                    elif value.ndim == 0:
                        value = value.item()
            else:
                return default
            
            if isinstance(value, bytes):
                value = value.decode('utf-8')
            elif isinstance(value, np.ndarray) and value.dtype.kind in ['S', 'U']:
                value = ''.join([c.decode('utf-8') if isinstance(c, bytes) else str(c) 
                               for c in value.flatten()]).strip().rstrip('-').strip()
            
            result = str(value).strip().rstrip('-').strip() if value else default
            result = result.replace('\x00', '').strip()
            return result if result and result != '' else default
        except Exception as e:
            return default
    
    def _safe_extract_array(self, var_name: str, index: int = None) -> Any:
        """Safely extract variable from NetCDF with proper handling of masked arrays"""
        try:
            if var_name not in self.dataset.variables:
                return None
            
            var = self.dataset.variables[var_name]
            
            # Check for fill value attribute
            fill_value = getattr(var, '_FillValue', None)
            if fill_value is None:
                fill_value = getattr(var, 'missing_value', None)
            
            # Get the data
            if index is not None:
                if len(var.shape) == 0:  # Scalar variable
                    data = var[:]
                elif len(var.shape) == 1:  # 1D array
                    data = var[index]
                elif len(var.shape) == 2:  # 2D array
                    data = var[index, :]
                else:
                    data = var[index]
            else:
                data = var[:]
            
            # Handle masked arrays
            if isinstance(data, np.ma.MaskedArray):
                if data.ndim == 0:  # Scalar
                    if data.mask:
                        return None
                    data = data.data
                else:  # Array
                    data = data.filled(np.nan)
            
            # Handle character/string arrays
            if isinstance(data, np.ndarray) and data.dtype.kind in ['S', 'U']:
                if data.ndim == 0:
                    result = data.item().decode('utf-8') if isinstance(data.item(), bytes) else str(data.item())
                    return result.strip().rstrip('-').strip() if result else None
                else:
                    result = ''.join([c.decode('utf-8') if isinstance(c, bytes) else str(c) for c in data.flatten()])
                    result = result.strip().rstrip('-').strip().replace('\x00', '').strip()
                    return result if result else None
            
            # Convert to appropriate Python type
            if np.ndim(data) == 0:  # Scalar
                if isinstance(data, (np.floating, np.integer)):
                    val = float(data)
                    if fill_value is not None and abs(val - float(fill_value)) < 0.01:
                        return None
                    if abs(val) > 1e10 or val < -1000:
                        return None
                    return None if np.isnan(val) else val
                return data.item()
            else:  # Array
                if data.dtype.kind in ['f', 'i', 'u']:  # float, int, unsigned int
                    result = []
                    for v in data.tolist():
                        if isinstance(v, float) and np.isnan(v):
                            continue
                        if fill_value is not None and abs(float(v) - float(fill_value)) < 0.01:
                            continue
                        if abs(float(v)) > 1e10:
                            continue
                        result.append(float(v))
                    return result if result else None
                return data.tolist()
        except Exception as e:
            return None
    
    def _convert_julian_date(self, julian_days: float, reference_date: str = 'REFERENCE_DATE_TIME') -> str or None:
        """Convert Julian days to ISO timestamp"""
        try:
            if julian_days is None or np.isnan(julian_days):
                return None
            
            # Get reference date from NetCDF (default is 1950-01-01)
            ref_date = datetime(1950, 1, 1)
            if reference_date in self.dataset.variables:
                ref_str = self._safe_extract_array(reference_date)
                if ref_str:
                    try:
                        ref_date = datetime.strptime(ref_str[:14], '%Y%m%d%H%M%S')
                    except:
                        pass
            
            dt = ref_date + pd.Timedelta(days=float(julian_days))
            return dt.isoformat()
        except:
            return None
    
    def extract_metadata(self) -> Dict:
        """Extract ALL global attributes and metadata"""
        if not self.dataset:
            return {}
        
        print("  Extracting metadata...")
        
        metadata = {
            'file_name': os.path.basename(self.file_path),
            'data_type': self._safe_extract_string('DATA_TYPE'),
            'format_version': self._safe_extract_string('FORMAT_VERSION'),
            'handbook_version': self._safe_extract_string('HANDBOOK_VERSION'),
            'date_creation': self._format_argo_date(self._safe_extract_string('DATE_CREATION')),
            'date_update': self._format_argo_date(self._safe_extract_string('DATE_UPDATE')),
            'platform_number': self._safe_extract_string('PLATFORM_NUMBER'),
            'project_name': self._safe_extract_string('PROJECT_NAME'),
            'pi_name': self._safe_extract_string('PI_NAME'),
            'data_centre': self._safe_extract_string('DATA_CENTRE'),
            'platform_type': self._safe_extract_string('PLATFORM_TYPE'),
            'float_serial_no': self._safe_extract_string('FLOAT_SERIAL_NO'),
            'firmware_version': self._safe_extract_string('FIRMWARE_VERSION'),
            'wmo_inst_type': self._safe_extract_string('WMO_INST_TYPE'),
            'positioning_system': self._safe_extract_string('POSITIONING_SYSTEM'),
        }
        
        print(f"    Platform: {metadata['platform_number']}, Type: {metadata['platform_type']}")
        print(f"    Data Type: {metadata['data_type']}, Centre: {metadata['data_centre']}")
        
        self.metadata = metadata
        return metadata
    
    def extract_profiles(self) -> List[Dict]:
        """Extract ALL profile data from Argo file"""
        if not self.dataset:
            return []
        
        profiles = []
        
        try:
            # Detect file type
            is_trajectory = 'N_MEASUREMENT' in self.dataset.dimensions and 'N_CYCLE' in self.dataset.dimensions
            is_profile = 'N_PROF' in self.dataset.dimensions
            
            if is_trajectory:
                print(f"\n  Detected TRAJECTORY file")
                return self._extract_trajectory_data()
            elif is_profile:
                print(f"\n  Detected PROFILE file")
                return self._extract_profile_data()
            else:
                print(f"\n  Unknown file structure, skipping...")
                return []
            
        except Exception as e:
            print(f"✗ Error extracting data: {e}")
            import traceback
            traceback.print_exc()
        
        return profiles
    
    def _extract_trajectory_data(self) -> List[Dict]:
        """Extract trajectory data (uses N_MEASUREMENT dimension)"""
        profiles = []
        
        try:
            n_measurements = self.dataset.dimensions['N_MEASUREMENT'].size
            n_cycles = self.dataset.dimensions['N_CYCLE'].size if 'N_CYCLE' in self.dataset.dimensions else 0
            
            print(f"  Found {n_measurements} measurements across {n_cycles} cycles")
            print(f"  Extracting cycle-level summaries...")
            
            # Get cycle numbers to group measurements
            cycle_numbers = None
            if 'CYCLE_NUMBER' in self.dataset.variables:
                cycle_var = self.dataset.variables['CYCLE_NUMBER']
                if cycle_var.dimensions[0] == 'N_MEASUREMENT':
                    cycle_numbers = cycle_var[:]
                    if isinstance(cycle_numbers, np.ma.MaskedArray):
                        cycle_numbers = cycle_numbers.filled(-999)
            
            # Get measurement codes
            measurement_codes = None
            if 'MEASUREMENT_CODE' in self.dataset.variables:
                mc_var = self.dataset.variables['MEASUREMENT_CODE']
                if mc_var.dimensions[0] == 'N_MEASUREMENT':
                    measurement_codes = mc_var[:]
            
            # Get all measurement-level data
            meas_data = {}
            for var_name in ['JULD', 'JULD_ADJUSTED', 'LATITUDE', 'LONGITUDE', 
                           'PRES', 'TEMP', 'PSAL', 'JULD_QC', 'POSITION_QC']:
                if var_name in self.dataset.variables:
                    var = self.dataset.variables[var_name]
                    if var.dimensions and var.dimensions[0] == 'N_MEASUREMENT':
                        data = var[:]
                        if isinstance(data, np.ma.MaskedArray):
                            data = data.filled(np.nan)
                        meas_data[var_name] = data
            
            # Get cycle-level data
            cycle_data = {}
            cycle_vars = ['JULD_DESCENT_START', 'JULD_PARK_START', 'JULD_ASCENT_START',
                         'JULD_TRANSMISSION_START', 'JULD_FIRST_MESSAGE', 'JULD_FIRST_LOCATION',
                         'JULD_LAST_LOCATION', 'JULD_LAST_MESSAGE', 'REPRESENTATIVE_PARK_PRESSURE',
                         'GROUNDED', 'CYCLE_NUMBER', 'CONFIG_MISSION_NUMBER', 'DATA_MODE']
            
            for var_name in cycle_vars:
                if var_name in self.dataset.variables:
                    var = self.dataset.variables[var_name]
                    if var.dimensions and var.dimensions[0] == 'N_CYCLE':
                        data = var[:]
                        if isinstance(data, np.ma.MaskedArray):
                            data = data.filled(np.nan)
                        cycle_data[var_name] = data
            
            # Process each cycle
            unique_cycles = set()
            if cycle_numbers is not None:
                unique_cycles = set([int(c) for c in cycle_numbers if c >= 0 and c != -999])
            else:
                unique_cycles = set(range(n_cycles))
            
            print(f"  Processing {len(unique_cycles)} unique cycles...")
            
            for cycle_idx, cycle_num in enumerate(sorted(unique_cycles)):
                profile = {
                    'profile_id': cycle_idx + 1,  # FIX: Use integer instead of string
                    'platform_number': self.metadata.get('platform_number', 'Unknown'),
                    'file_name': self.metadata.get('file_name', '')
                }
                
                # Get measurements for this cycle
                if cycle_numbers is not None:
                    cycle_mask = cycle_numbers == cycle_num
                    
                    # Extract surface position
                    if 'LATITUDE' in meas_data and 'LONGITUDE' in meas_data:
                        lats = meas_data['LATITUDE'][cycle_mask]
                        lons = meas_data['LONGITUDE'][cycle_mask]
                        valid_pos = ~(np.isnan(lats) | np.isnan(lons))
                        if np.any(valid_pos):
                            profile['latitude'] = float(lats[valid_pos][-1])
                            profile['longitude'] = float(lons[valid_pos][-1])
                    
                    # Extract profile date
                    if 'JULD' in meas_data:
                        julds = meas_data['JULD'][cycle_mask]
                        valid_julds = julds[~np.isnan(julds)]
                        if len(valid_julds) > 0:
                            profile['juld'] = self._convert_julian_date(float(valid_julds[0]))
                    
                    # Collect vertical profile data
                    if 'PRES' in meas_data:
                        pres = meas_data['PRES'][cycle_mask]
                        valid_pres = [float(p) for p in pres if not np.isnan(p)]
                        profile['pres'] = valid_pres if valid_pres else None
                    
                    if 'TEMP' in meas_data:
                        temp = meas_data['TEMP'][cycle_mask]
                        valid_temp = [float(t) for t in temp if not np.isnan(t)]
                        profile['temp'] = valid_temp if valid_temp else None
                    
                    if 'PSAL' in meas_data:
                        psal = meas_data['PSAL'][cycle_mask]
                        valid_psal = [float(s) for s in psal if not np.isnan(s)]
                        profile['psal'] = valid_psal if valid_psal else None
                
                # Extract cycle-level timing data
                if cycle_num < len(cycle_data.get('CYCLE_NUMBER', [])):
                    actual_cycle_idx = None
                    if 'CYCLE_NUMBER' in cycle_data:
                        cycle_nums = cycle_data['CYCLE_NUMBER']
                        matching = np.where(cycle_nums == cycle_num)[0]
                        if len(matching) > 0:
                            actual_cycle_idx = matching[0]
                    
                    if actual_cycle_idx is None and cycle_num < n_cycles:
                        actual_cycle_idx = cycle_num
                    
                    if actual_cycle_idx is not None:
                        profile['cycle_number'] = int(cycle_num)
                        
                        for var_name, data_array in cycle_data.items():
                            if actual_cycle_idx < len(data_array):
                                value = data_array[actual_cycle_idx]
                                
                                if var_name == 'DATA_MODE':
                                    if isinstance(value, bytes):
                                        profile['data_mode'] = value.decode('utf-8').strip()
                                    elif isinstance(value, np.ndarray):
                                        profile['data_mode'] = ''.join([c.decode('utf-8') if isinstance(c, bytes) else str(c) for c in value]).strip()
                                    else:
                                        profile['data_mode'] = str(value).strip()
                                elif 'JULD' in var_name:
                                    if not np.isnan(value):
                                        profile[var_name.lower()] = self._convert_julian_date(float(value))
                                elif var_name == 'REPRESENTATIVE_PARK_PRESSURE':
                                    if not np.isnan(value) and abs(value) < 1e10:
                                        profile['representative_park_pressure'] = float(value)
                                elif var_name == 'CONFIG_MISSION_NUMBER':
                                    if not np.isnan(value):
                                        profile['config_mission_number'] = int(value)
                
                # Debug first profile
                if cycle_idx == 0:
                    print(f"    Sample Cycle {cycle_num}:")
                    print(f"      Lat/Lon: {profile.get('latitude')}, {profile.get('longitude')}")
                    print(f"      Date: {profile.get('juld')}")
                    temp_data = profile.get('temp')
                    if isinstance(temp_data, list) and temp_data:
                        print(f"      Temp points: {len(temp_data)}")
                
                # Only add profiles with valid data
                has_location = profile.get('latitude') is not None and profile.get('longitude') is not None
                has_timing = profile.get('juld') is not None
                has_measurements = any(isinstance(profile.get(key), list) and profile.get(key) 
                                     for key in ['pres', 'temp', 'psal'])
                
                if has_location or has_timing or has_measurements:
                    profiles.append(profile)
            
            print(f"✓ Extracted {len(profiles)} valid cycle records from trajectory file")
            
        except Exception as e:
            print(f"✗ Error extracting trajectory data: {e}")
            import traceback
            traceback.print_exc()
        
        return profiles
    
    def _extract_profile_data(self) -> List[Dict]:
        """Extract standard profile data (uses N_PROF x N_LEVELS dimensions)"""
        profiles = []
        
        n_prof = self.dataset.dimensions['N_PROF'].size
        n_levels = self.dataset.dimensions['N_LEVELS'].size if 'N_LEVELS' in self.dataset.dimensions else 0
        
        print(f"  Extracting {n_prof} profiles with max {n_levels} levels each...")
        
        for i in range(n_prof):
            profile_data = {
                'platform_number': self.metadata['platform_number'],
                'file_name': self.metadata['file_name'],
                'cycle_number': self._safe_extract_array('CYCLE_NUMBER', index=i),
                'profile_id': i + 1,  # FIX: Always use integer
                
                # Time and Position
                'juld': self._convert_julian_date(self._safe_extract_array('JULD', index=i)),
                'juld_qc': self._safe_extract_array('JULD_QC', index=i),
                'latitude': self._safe_extract_array('LATITUDE', index=i),
                'longitude': self._safe_extract_array('LONGITUDE', index=i),
                'position_qc': self._safe_extract_array('POSITION_QC', index=i),
                
                # Status and Modes
                'data_mode': self._safe_extract_array('DATA_MODE', index=i),
                
                # Vertical array data (consistent naming: pres, temp, psal)
                'pres': self._safe_extract_array('PRES', index=i),
                'temp': self._safe_extract_array('TEMP', index=i),
                'psal': self._safe_extract_array('PSAL', index=i),
                'pres_qc': self._safe_extract_array('PRES_QC', index=i),
                'temp_qc': self._safe_extract_array('TEMP_QC', index=i),
                'psal_qc': self._safe_extract_array('PSAL_QC', index=i),
                
                # Adjusted values
                'pres_adjusted': self._safe_extract_array('PRES_ADJUSTED', index=i),
                'temp_adjusted': self._safe_extract_array('TEMP_ADJUSTED', index=i),
                'psal_adjusted': self._safe_extract_array('PSAL_ADJUSTED', index=i),
                
                # Other fields
                'representative_park_pressure': self._safe_extract_array('PRES_PARK', index=i),
                'config_mission_number': self._safe_extract_array('CONFIG_MISSION_NUMBER', index=i),
            }
            
            # Clean up data mode
            if isinstance(profile_data.get('data_mode'), str):
                profile_data['data_mode'] = profile_data['data_mode'].strip()
                if profile_data['data_mode'] == '':
                    profile_data['data_mode'] = None
            
            # Debug first profile
            if i == 0:
                temp_data = profile_data.get('temp')
                temp_pts = len(temp_data) if isinstance(temp_data, list) else 0
                print(f"    Sample Profile {i}:")
                print(f"      Lat/Lon: {profile_data['latitude']}, {profile_data['longitude']}")
                print(f"      Date: {profile_data['juld']}")
                print(f"      Temp points: {temp_pts}")
                
            profiles.append(profile_data)
        
        print(f"✓ Extracted {len(profiles)} valid profiles from profile file")
        return profiles
    
    def close(self):
        """Close NetCDF file"""
        if self.dataset:
            self.dataset.close()


class ArgoPostgresManager:
    """Manage PostgreSQL database for ALL Argo data"""
    
    def __init__(self, host='localhost', database='argo_db', user='postgres', password='password', port=5432):
        self.connection_params = {
            'host': host,
            'database': database,
            'user': user,
            'password': password,
            'port': port
        }
        self.conn = None
        self.cursor = None
    
    def connect(self):
        try:
            self.conn = psycopg2.connect(**self.connection_params)
            self.cursor = self.conn.cursor()
            print("✓ Connected to PostgreSQL database")
            return True
        except Exception as e:
            print(f"✗ Database connection error: {e}")
            return False
    
    def create_tables(self):
        """Create comprehensive tables for ALL Argo data"""
        
        drop_tables = """
        DROP TABLE IF EXISTS argo_vertical_data CASCADE;
        DROP TABLE IF EXISTS argo_profiles CASCADE;
        DROP TABLE IF EXISTS argo_metadata CASCADE;
        """
        
        create_metadata_table = """
        CREATE TABLE IF NOT EXISTS argo_metadata (
            id SERIAL PRIMARY KEY,
            file_name VARCHAR(255) UNIQUE,
            data_type VARCHAR(100),
            format_version VARCHAR(50),
            handbook_version VARCHAR(50),
            platform_number VARCHAR(50),
            project_name VARCHAR(255),
            pi_name VARCHAR(255),
            data_centre VARCHAR(100),
            platform_type VARCHAR(100),
            float_serial_no VARCHAR(100),
            firmware_version VARCHAR(100),
            wmo_inst_type VARCHAR(50),
            positioning_system VARCHAR(100),
            date_creation TIMESTAMP,
            date_update TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
        
        create_profiles_table = """
        CREATE TABLE IF NOT EXISTS argo_profiles (
            id SERIAL PRIMARY KEY,
            profile_id INTEGER,
            platform_number VARCHAR(50),
            file_name VARCHAR(255),
            
            -- Position and Time
            latitude FLOAT,
            longitude FLOAT,
            juld TIMESTAMP,
            juld_qc VARCHAR(10),
            juld_adjusted TIMESTAMP,
            position_qc VARCHAR(10),
            
            -- Cycle Information
            cycle_number INTEGER,
            data_mode VARCHAR(10),
            config_mission_number INTEGER,
            
            -- Vertical Profile Timing
            juld_descent_start TIMESTAMP,
            juld_park_start TIMESTAMP,
            juld_ascent_start TIMESTAMP,
            juld_transmission_start TIMESTAMP,
            juld_first_message TIMESTAMP,
            juld_first_location TIMESTAMP,
            juld_last_location TIMESTAMP,
            juld_last_message TIMESTAMP,
            
            -- Float Status
            grounded VARCHAR(10),
            representative_park_pressure FLOAT,
            
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (file_name) REFERENCES argo_metadata(file_name) ON DELETE CASCADE
        );
        """
        
        # FIX: Add the missing vertical data table
        create_vertical_table = """
        CREATE TABLE IF NOT EXISTS argo_vertical_data (
            id SERIAL PRIMARY KEY,
            profile_db_id INTEGER NOT NULL,
            pres JSONB,
            temp JSONB,
            psal JSONB,
            pres_qc JSONB,
            temp_qc JSONB,
            psal_qc JSONB,
            FOREIGN KEY (profile_db_id) REFERENCES argo_profiles(id) ON DELETE CASCADE
        );
        """
        
        create_indexes = """
        CREATE INDEX IF NOT EXISTS idx_profiles_location ON argo_profiles(latitude, longitude);
        CREATE INDEX IF NOT EXISTS idx_profiles_date ON argo_profiles(juld);
        CREATE INDEX IF NOT EXISTS idx_profiles_platform ON argo_profiles(platform_number);
        CREATE INDEX IF NOT EXISTS idx_profiles_cycle ON argo_profiles(cycle_number);
        CREATE INDEX IF NOT EXISTS idx_metadata_platform ON argo_metadata(platform_number);
        CREATE INDEX IF NOT EXISTS idx_vertical_profile ON argo_vertical_data(profile_db_id);
        """
        
        try:
            print("Recreating database schema...")
            self.cursor.execute(drop_tables)
            self.cursor.execute(create_metadata_table)
            self.cursor.execute(create_profiles_table)
            self.cursor.execute(create_vertical_table)  # FIX: Added this
            self.cursor.execute(create_indexes)
            self.conn.commit()
            print("✓ Database tables created successfully")
        except Exception as e:
            print(f"✗ Error creating tables: {e}")
            if self.conn:
                self.conn.rollback()
    
    def insert_metadata(self, metadata: Dict):
        insert_query = """
        INSERT INTO argo_metadata (
            file_name, data_type, format_version, handbook_version,
            platform_number, project_name, pi_name, data_centre,
            platform_type, float_serial_no, firmware_version,
            wmo_inst_type, positioning_system, date_creation, date_update
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (file_name) DO NOTHING;
        """
        
        try:
            self.cursor.execute(insert_query, (
                metadata.get('file_name'),
                metadata.get('data_type'),
                metadata.get('format_version'),
                metadata.get('handbook_version'),
                metadata.get('platform_number'),
                metadata.get('project_name'),
                metadata.get('pi_name'),
                metadata.get('data_centre'),
                metadata.get('platform_type'),
                metadata.get('float_serial_no'),
                metadata.get('firmware_version'),
                metadata.get('wmo_inst_type'),
                metadata.get('positioning_system'),
                metadata.get('date_creation'),
                metadata.get('date_update')
            ))
            self.conn.commit()
            if self.cursor.rowcount > 0:
                print(f"✓ Metadata inserted for {metadata.get('file_name')}")
            else:
                print(f"~ Metadata already exists for {metadata.get('file_name')}, skipping.")
        except Exception as e:
            print(f"✗ Error inserting metadata: {e}")
            self.conn.rollback()
    
    def insert_profiles(self, profiles: List[Dict]) -> int:
        """Insert profile data (scalar fields only)"""
        if not profiles:
            return 0
        
        profile_data = []
        for profile in profiles:
            profile_data.append((
                profile.get('profile_id'),
                profile.get('platform_number'),
                profile.get('file_name'),
                profile.get('latitude'),
                profile.get('longitude'),
                profile.get('juld'),
                profile.get('juld_qc'),
                profile.get('juld_adjusted'),
                profile.get('position_qc'),
                profile.get('cycle_number'),
                profile.get('data_mode'),
                profile.get('config_mission_number'),
                profile.get('juld_descent_start'),
                profile.get('juld_park_start'),
                profile.get('juld_ascent_start'),
                profile.get('juld_transmission_start'),
                profile.get('juld_first_message'),
                profile.get('juld_first_location'),
                profile.get('juld_last_location'),
                profile.get('juld_last_message'),
                profile.get('grounded'),
                profile.get('representative_park_pressure')
            ))
        
        insert_query = """
        INSERT INTO argo_profiles (
            profile_id, platform_number, file_name,
            latitude, longitude, juld, juld_qc, juld_adjusted,
            position_qc, cycle_number, data_mode, config_mission_number,
            juld_descent_start, juld_park_start, juld_ascent_start,
            juld_transmission_start, juld_first_message, juld_first_location,
            juld_last_location, juld_last_message,
            grounded, representative_park_pressure
        ) VALUES %s;
        """
        
        try:
            with self.conn.cursor() as cur:
                execute_values(cur, insert_query, profile_data)
            self.conn.commit()
            print(f"✓ Inserted {len(profiles)} profiles")
            return len(profiles)
        except Exception as e:
            print(f"✗ Error inserting profiles: {e}")
            import traceback
            traceback.print_exc()
            self.conn.rollback()
            return 0
    
    def insert_vertical_data(self, data: List[Dict]) -> int:
        """Insert vertical profile data (arrays) into argo_vertical_data table"""
        if not data:
            return 0
        
        values = []
        for row in data:
            val = (
                row['profile_db_id'],
                json.dumps(row.get('pres')),
                json.dumps(row.get('temp')),
                json.dumps(row.get('psal')),
                json.dumps(row.get('pres_qc')),
                json.dumps(row.get('temp_qc')),
                json.dumps(row.get('psal_qc')),
            )
            values.append(val)

        insert_query = """
        INSERT INTO argo_vertical_data (
            profile_db_id, pres, temp, psal, pres_qc, temp_qc, psal_qc
        ) VALUES %s;
        """
        
        try:
            with self.conn.cursor() as cur:
                execute_values(cur, insert_query, values)
            self.conn.commit()
            print(f"✓ Inserted {len(data)} vertical data records")
            return len(data)
        except Exception as e:
            print(f"✗ Error inserting vertical data: {e}")
            import traceback
            traceback.print_exc()
            self.conn.rollback()
            return 0
    
    def query_data(self, query: str) -> pd.DataFrame:
        try:
            return pd.read_sql_query(query, self.conn)
        except Exception as e:
            print(f"✗ Query error: {e}")
            return pd.DataFrame()
    
    def get_statistics(self):
        queries = {
            'total_files': "SELECT COUNT(*) FROM argo_metadata",
            'total_profiles': "SELECT COUNT(*) FROM argo_profiles",
            'total_vertical_records': "SELECT COUNT(*) FROM argo_vertical_data",
            'platforms': "SELECT COUNT(DISTINCT platform_number) FROM argo_profiles",
            'date_range': "SELECT MIN(juld), MAX(juld) FROM argo_profiles WHERE juld IS NOT NULL",
            'cycles': "SELECT MIN(cycle_number), MAX(cycle_number) FROM argo_profiles WHERE cycle_number IS NOT NULL"
        }
        
        stats = {}
        for key, query in queries.items():
            try:
                self.cursor.execute(query)
                result = self.cursor.fetchone()
                if key == 'date_range' and result and len(result) == 2:
                    stats[key] = f"{result[0]} to {result[1]}" if result[0] and result[1] else None
                elif key == 'cycles' and result and len(result) == 2:
                    stats[key] = f"{result[0]} to {result[1]}" if result[0] and result[1] else None
                else:
                    stats[key] = result[0] if result else None
            except:
                stats[key] = None
        
        return stats
    
    def close(self):
        if self.cursor:
            self.cursor.close()
        if self.conn:
            self.conn.close()
        print("✓ Database connection closed")


def process_argo_files(file_pattern: str, db_config: Dict):
    files = glob.glob(file_pattern)
    
    if not files:
        print(f"No files found matching pattern: {file_pattern}")
        return
    
    print(f"\nFound {len(files)} NetCDF files to process")
    print("=" * 60)
    
    db = ArgoPostgresManager(**db_config)
    if not db.connect():
        return
    
    db.create_tables()
    
    # File processing loop
    for i, file_path in enumerate(files):
        print(f"\n--- Processing File {i+1}/{len(files)}: {os.path.basename(file_path)} ---")
        
        parser = ArgoNetCDFParser(file_path)
        if not parser.open_file():
            continue
        
        # FIX: Extract and insert metadata BEFORE processing profiles
        metadata = parser.extract_metadata()
        db.insert_metadata(metadata)
        
        # Extract profile data
        profiles = parser.extract_profiles()
        
        if profiles:
            # Separate scalar and array data
            array_keys = ['pres', 'temp', 'psal', 'pres_qc', 'temp_qc', 'psal_qc',
                         'pres_adjusted', 'temp_adjusted', 'psal_adjusted']
            
            profiles_scalar = []
            vertical_data = []
            
            for profile in profiles:
                # Scalar profile data
                scalar_profile = {k: v for k, v in profile.items() if k not in array_keys}
                profiles_scalar.append(scalar_profile)
                
                # Vertical array data
                vertical_row = {k: profile.get(k) for k in array_keys[:6]}
                vertical_data.append(vertical_row)
            
            # Insert scalar data first
            inserted_count = db.insert_profiles(profiles_scalar)
            
            # Insert vertical data with correct profile_db_id references
            if inserted_count > 0:
                # Get the last inserted IDs
                last_id_query = db.query_data("SELECT COALESCE(MAX(id), 0) FROM argo_profiles")
                last_id = int(last_id_query.iloc[0, 0])
                start_id = last_id - len(profiles_scalar) + 1
                
                # Add profile_db_id to vertical data
                vertical_data_for_db = []
                for j, vertical_row in enumerate(vertical_data):
                    # Only insert if there's actual data
                    if vertical_row.get('pres') or vertical_row.get('temp') or vertical_row.get('psal'):
                        vertical_row['profile_db_id'] = start_id + j
                        vertical_data_for_db.append(vertical_row)
                
                if vertical_data_for_db:
                    db.insert_vertical_data(vertical_data_for_db)
        
        parser.close()
    
    print("\n" + "=" * 60)
    print("DATABASE STATISTICS")
    print("=" * 60)
    stats = db.get_statistics()
    for key, value in stats.items():
        print(f" {key:25s}: {value}")
    
    db.close()
    print("\n✓ All files processed successfully!")


if __name__ == "__main__":
    print("=" * 60)
    print("ARGO NetCDF TO POSTGRESQL CONVERTER")
    print("=" * 60)
    
    db_config = {
        'host': 'localhost',
        'database': 'argo_db',
        'user': 'postgres',
        'password': 'kratika0511',
        'port': 5432
    }
    
    file_pattern = 'argo_data/*.nc'
    
    print("\nConfiguration:")
    print(f" Database: {db_config['database']}")
    print(f" File pattern: {file_pattern}")
    print("\nStarting processing...")
    
    process_argo_files(file_pattern, db_config)
    
    print("\n" + "=" * 60)
    print("EXAMPLE QUERIES")
    print("=" * 60)
    
    db = ArgoPostgresManager(**db_config)
    if db.connect():
        print("\n1. Sample profiles with key fields:")
        df = db.query_data("""
            SELECT
                p.id,
                p.cycle_number,
                p.platform_number,
                ROUND(p.latitude::numeric, 3) as lat,
                ROUND(p.longitude::numeric, 3) as lon,
                p.juld,
                p.data_mode,
                jsonb_array_length(v.pres) as pressure_pts,
                jsonb_array_length(v.temp) as temp_pts,
                jsonb_array_length(v.psal) as sal_pts
            FROM argo_profiles p
            LEFT JOIN argo_vertical_data v ON p.id = v.profile_db_id
            WHERE p.latitude IS NOT NULL
            ORDER BY p.juld
            LIMIT 10
        """)
        print(df.to_string())
        
        print("\n2. Profiles with measurements summary:")
        df = db.query_data("""
            SELECT
                p.platform_number,
                p.data_mode,
                COUNT(p.id) as num_profiles,
                COUNT(CASE WHEN v.temp IS NOT NULL THEN 1 END) as with_temp,
                COUNT(CASE WHEN v.psal IS NOT NULL THEN 1 END) as with_sal,
                COUNT(CASE WHEN v.pres IS NOT NULL THEN 1 END) as with_pres
            FROM argo_profiles p
            LEFT JOIN argo_vertical_data v ON p.id = v.profile_db_id
            GROUP BY p.platform_number, p.data_mode
            ORDER BY p.platform_number, p.data_mode
        """)
        print(df.to_string())
        
        print("\n3. Temperature/Salinity data sample (first profile with data):")
        df = db.query_data("""
            SELECT
                p.id as profile_id,
                p.cycle_number,
                p.platform_number,
                v.pres::text as pressure_array,
                v.temp::text as temperature_array,
                v.psal::text as salinity_array
            FROM argo_profiles p
            JOIN argo_vertical_data v ON p.id = v.profile_db_id
            WHERE v.temp IS NOT NULL
            LIMIT 1
        """)
        if not df.empty:
            print(f"\nProfile {df.iloc[0]['profile_id']}, Cycle {df.iloc[0]['cycle_number']}:")
            
            pressure = json.loads(df.iloc[0]['pressure_array'])
            temperature = json.loads(df.iloc[0]['temperature_array'])
            salinity = json.loads(df.iloc[0]['salinity_array'])
            
            print(f"\nDepth profile ({len(pressure)} points):")
            print(f"{'Pressure (dbar)':<20} {'Temperature (°C)':<20} {'Salinity (PSU)':<20}")
            print("-" * 60)
            for i in range(min(10, len(pressure))):
                p = pressure[i] if i < len(pressure) else 'N/A'
                t = temperature[i] if i < len(temperature) else 'N/A'
                s = salinity[i] if i < len(salinity) else 'N/A'
                print(f"{p:<20.2f} {t:<20.2f} {s:<20.3f}")
            if len(pressure) > 10:
                print(f"... and {len(pressure) - 10} more depth levels")
        
        print("\n4. Geographic coverage:")
        df = db.query_data("""
            SELECT 
                ROUND(MIN(latitude)::numeric, 2) as min_lat,
                ROUND(MAX(latitude)::numeric, 2) as max_lat,
                ROUND(MIN(longitude)::numeric, 2) as min_lon,
                ROUND(MAX(longitude)::numeric, 2) as max_lon,
                COUNT(*) as total_positions
            FROM argo_profiles
            WHERE latitude IS NOT NULL AND longitude IS NOT NULL
        """)
        print(df.to_string())
        
        print("\n5. Time coverage:")
        df = db.query_data("""
            SELECT 
                MIN(juld) as first_profile,
                MAX(juld) as last_profile,
                COUNT(DISTINCT DATE(juld)) as days_covered
            FROM argo_profiles
            WHERE juld IS NOT NULL
        """)
        print(df.to_string())
        
        db.close()