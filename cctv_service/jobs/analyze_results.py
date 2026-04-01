import json
from pathlib import Path
from collections import Counter

INPUT_FILE = Path("cctv_service/data/cctv_master_list.json")

def analyze_results():
    if not INPUT_FILE.exists():
        print("File not found.")
        return

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    total = len(data)
    
    # 1. Successfully Active CCTVs
    # Vision Filter sets is_active=True and is_candidate=False
    active_cctvs = [d for d in data if d.get("is_active")]
    
    # 2. Vision Failed Candidates
    # Still is_candidate=True (or False? check vision.py logic again), but has disabled_reason NOT from GeoFilter
    # In vision.py: if failed, is_active=False. is_candidate remains True (default)? 
    # Let's check logic: process_candidate returns False? is_active=False. disabled_reason="...".
    # It does NOT change is_candidate if failed.
    vision_failed = [d for d in data if d.get("disabled_reason") and "GeoFilter" not in d.get("disabled_reason", "") and not d.get("is_active")]
    
    # 3. Geo Filtered
    geo_filtered = [d for d in data if d.get("disabled_reason") and "GeoFilter" in d.get("disabled_reason", "")]
    
    # 4. Pending Candidates
    # is_candidate=True, no disabled_reason
    pending = [d for d in data if d.get("is_candidate") and not d.get("disabled_reason")]
    
    print(f"Total CCTV: {total}")
    print(f"Active (Passed Vision): {len(active_cctvs)}")
    print(f"Vision Failed: {len(vision_failed)}")
    print(f"Geo Filtered: {len(geo_filtered)}")
    print(f"Pending (Not Processed): {len(pending)}")
    
    reasons = Counter([d.get("disabled_reason") for d in vision_failed])
    print("\nVision Failure Reasons:")
    for r, c in reasons.most_common(10):
        print(f"  {r}: {c}")
        
    # Region Stats for Active
    print("\nTop 5 Regions (Active):")
    regions = Counter([d.get("cctv_name", "").split("]")[0].replace("[", "") for d in active_cctvs])
    for r, c in regions.most_common(5):
        print(f"  {r}: {c}")

if __name__ == "__main__":
    analyze_results()
