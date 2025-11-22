from ftplib import FTP, error_perm
import os

def download_argo_files(dac_name, float_id, output_dir='argo_data'):
    """
    Downloads files for a specific Argo float.
    
    Args:
        dac_name (str): The Data Assembly Center (e.g., 'aoml', 'coriolis').
        float_id (str): The unique float identifier (e.g., '1900722').
        output_dir (str): Local folder to save files.
    """
    # Create a specific subfolder for this float to keep things organized
    local_path = os.path.join(output_dir, float_id)
    os.makedirs(local_path, exist_ok=True)
    
    ftp_host = 'ftp.ifremer.fr'
    
    # Construct the dynamic path
    # 
    remote_path = f'/ifremer/argo/dac/{dac_name}/{float_id}'

    print(f"Connecting to {ftp_host}...")
    
    try:
        ftp = FTP(ftp_host)
        ftp.login()
        
        # Navigate to the variable path
        print(f"Navigating to: {remote_path}")
        ftp.cwd(remote_path)
        
        # List files
        files = ftp.nlst()
        
        count = 0
        for filename in files:
            if filename.endswith('.nc'):
                local_filename = os.path.join(local_path, filename)
                
                # simple check to skip if already exists (optional)
                if not os.path.exists(local_filename):
                    with open(local_filename, 'wb') as f:
                        ftp.retrbinary(f'RETR {filename}', f.write)
                    count += 1
                    print(f'  Downloaded: {filename}')
                else:
                    print(f'  Skipping {filename} (already exists)')
        
        print(f"Complete. {count} files downloaded to '{local_path}'.")
        ftp.quit()

    except error_perm as e:
        print(f"Error: Could not find path '{remote_path}'. Check DAC or Float ID.")
    except Exception as e:
        print(f"An error occurred: {e}")

# --- usage examples ---

# Example 1: The original float you requested
# download_argo_files(dac_name='aoml', float_id='1900722')

# Example 2: A different float (e.g., from Coriolis)
download_argo_files(dac_name='coriolis', float_id='6902919')