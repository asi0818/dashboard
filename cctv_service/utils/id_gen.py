import hashlib

def generate_stable_id(cctv_data: dict) -> str:
    """
    Generates a stable SHA-1 hash ID based on CCTV properties.
    Recommended properties: roadsectionid + cctvname + coordx + coordy + cctvtype
    """
    
    # Extract components with defaults
    cctvname = str(cctv_data.get('cctvname', '')).strip()
    coordx = f"{float(cctv_data.get('coordx', 0.0)):.5f}" # normalize precision
    coordy = f"{float(cctv_data.get('coordy', 0.0)):.5f}"
    cctvtype = str(cctv_data.get('cctvtype', ''))
    
    # Construct raw string
    raw_str = f"{cctvname}|{coordx}|{coordy}|{cctvtype}"
    
    # Generate SHA-1
    return hashlib.sha1(raw_str.encode('utf-8')).hexdigest()
