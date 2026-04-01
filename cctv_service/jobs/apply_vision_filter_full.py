from pathlib import Path
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from cctv_service.models import OperationalCCTV
from cctv_service.filters.vision import VisionFilter

# Configuration
INPUT_FILE = Path("cctv_service/data/cctv_master_list.json")
MAX_WORKERS = 30  # Adjust based on system/network limits
SAVE_INTERVAL = 500 # Save every N items

def run_vision_filter_full():
    print(f"[Filter] 비전 필터 전체 실행 시작 (불러오는 중...)...")
    
    if not INPUT_FILE.exists():
        print(f"[Error] 파일이 없습니다: {INPUT_FILE}")
        return

    # 1. Load Data
    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
        cctv_list = [OperationalCCTV(**item) for item in data]
        
    candidates = [c for c in cctv_list if c.is_candidate]
    print(f"[Filter] 총 CCTV: {len(cctv_list)}개, 후보(Candidate): {len(candidates)}개")
    
    if not candidates:
        print("[Done] 처리할 후보가 없습니다.")
        return

    vision_filter = VisionFilter()
    processed_count = 0
    success_count = 0
    fail_count = 0
    
    print(f"[Filter] {MAX_WORKERS}개 스레드로 병렬 처리를 시작합니다...")
    start_time = time.time()
    
    # 2. Parallel Processing
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        # Map futures to cctv objects
        future_to_cctv = {executor.submit(vision_filter.process_candidate, cctv): cctv for cctv in candidates}
        
        for i, future in enumerate(as_completed(future_to_cctv)):
            cctv = future_to_cctv[future]
            try:
                result = future.result()
                if result:
                    success_count += 1
                else:
                    fail_count += 1
            except Exception as e:
                print(f"[Err] {cctv.cctv_name}: {e}")
                fail_count += 1
                
            processed_count += 1
            
            # Progress Log
            if processed_count % 100 == 0:
                elapsed = time.time() - start_time
                rate = processed_count / elapsed
                print(f"[Progress] {processed_count}/{len(candidates)} 완료 ({rate:.1f} items/sec) - Pass: {success_count}, Fail: {fail_count}")
                
            # Periodic Save (Crucial for long jobs)
            if processed_count % SAVE_INTERVAL == 0:
                _save_data(cctv_list)

    # Final Save
    _save_data(cctv_list)
    
    total_time = time.time() - start_time
    print("-" * 60)
    print(f"[Done] 전체 처리 완료 in {total_time:.1f}s")
    print(f"Total Processed: {processed_count}")
    print(f"Success (Analyzed): {success_count}")
    print(f"Active (Passed QA): {sum(1 for c in candidates if c.is_active)}")
    print("-" * 60)

def _save_data(cctv_list):
    print(f"   [Save] 진행 상황 저장 중...")
    with open(INPUT_FILE, "w", encoding="utf-8") as f:
        json_data = [c.dict() for c in cctv_list]
        json.dump(json_data, f, indent=2, ensure_ascii=False, default=str)

if __name__ == "__main__":
    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    run_vision_filter_full()
