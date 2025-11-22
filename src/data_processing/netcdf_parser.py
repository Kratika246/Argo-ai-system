"""NetCDF file parser for Argo data"""
import netCDF4 as nc
import numpy as np
from datetime import datetime
import pandas as pd

class ArgoNetCDFParser:
    def __init__(self, netcdf_file):
        self.file_path = netcdf_file
        self.dataset = None
        self.metadata = {}
        self.profiles = []
    
    def open_file(self):
        try:
            self.dataset = nc.Dataset(self.file_path, 'r')
            print(f"[OK] Opened: {self.file_path}")
            return True
        except Exception as e:
            print(f"[ERROR] Error: {e}")
            return False
    
    def extract_metadata(self):
        if not self.dataset:
            return {}
        
        self.metadata = {
            'file_name': self.file_path.split('/')[-1],
            'platform_number': getattr(self.dataset, 'platform_number', 'Unknown'),
            'project_name': getattr(self.dataset, 'project_name', 'Unknown'),
            'institution': getattr(self.dataset, 'institution', 'Unknown')
        }
        return self.metadata
    
    def extract_profiles(self):
        if not self.dataset:
            return []
        
        try:
            n_prof = self.dataset.dimensions['N_PROF'].size
            
            for prof_idx in range(n_prof):
                profile = {'profile_id': prof_idx}
                
                if 'LATITUDE' in self.dataset.variables:
                    profile['latitude'] = float(self.dataset.variables['LATITUDE'][prof_idx])
                if 'LONGITUDE' in self.dataset.variables:
                    profile['longitude'] = float(self.dataset.variables['LONGITUDE'][prof_idx])
                if 'TEMP' in self.dataset.variables:
                    temp = self.dataset.variables['TEMP'][prof_idx]
                    profile['temperature'] = float(np.nanmean(temp))
                if 'PSAL' in self.dataset.variables:
                    sal = self.dataset.variables['PSAL'][prof_idx]
                    profile['salinity'] = float(np.nanmean(sal))
                
                self.profiles.append(profile)
            
            return self.profiles
        except Exception as e:
            print(f"Error extracting profiles: {e}")
            return []
    
    def close(self):
        if self.dataset:
            self.dataset.close()
