from cctv_service.client import UTICClient
from cctv_service.utils.id_gen import generate_stable_id
from cctv_service.models import OperationalCCTV
import json
from pathlib import Path

def scan_nation():
    client = UTICClient()
    
    # Single Fetch
    print("[SCAN] Starting National Scan (Internal API Mode)...")
    raw_results = client.fetch_all_cctv_internal()
    
    all_cctvs = {}
    
    for cctv in raw_results:
        # Deduplication Logic
        c_dict = cctv.dict(by_alias=True)
        s_id = generate_stable_id(c_dict)
        
        if s_id not in all_cctvs:
            op_cctv = OperationalCCTV(
                stable_id=s_id,
                cctv_name=cctv.cctvname,
                center_name=cctv.centername,
                lat=cctv.coordy,
                lon=cctv.coordx,
                url=cctv.cctvurl, # This contains the internal ID/Key
                cctv_type=cctv.cctvtype,
                is_candidate=True 
            )
            all_cctvs[s_id] = op_cctv

    print(f"[SCAN] Complete. Total Unique CCTVs: {len(all_cctvs)}")
    
    # Save
    output_file = Path("cctv_service/data/cctv_master_list.json")
    output_file.parent.mkdir(parents=True, exist_ok=True)
    
    with open(output_file, "w", encoding="utf-8") as f:
        json_data = [c.dict() for c in all_cctvs.values()]
        json.dump(json_data, f, indent=2, ensure_ascii=False, default=str)
        
    print(f"[SCAN] Saved to {output_file}")

if __name__ == "__main__":
    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    scan_nation()
