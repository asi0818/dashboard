from pathlib import Path
import json
import random
from cctv_service.models import OperationalCCTV
from cctv_service.filters.vision import VisionFilter

def run_vision_filter_sample(sample_size=20):
    print(f"[Filter] 비전 필터 샘플 테스트 시작 (크기={sample_size})...")
    
    input_file = Path("cctv_service/data/cctv_master_list.json")
    if not input_file.exists():
        print(f"[Error] 파일이 없습니다: {input_file}")
        return

    try:
        with open(input_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            # 전체 로드
            cctv_list = [OperationalCCTV(**item) for item in data]
            
        # 후보군만 추출
        candidates = [c for c in cctv_list if c.is_candidate]
        print(f"[Filter] 후보 CCTV: {len(candidates)}개 중 {sample_size}개 랜덤 샘플링.")
        
        if not candidates:
            print("[Warn] 후보가 없습니다.")
            return

        # 샘플링
        samples = random.sample(candidates, min(len(candidates), sample_size))
        
        vision_filter = VisionFilter()
        success_count = 0
        
        print("-" * 60)
        print(f"{'Name':<30} | {'Result':<10} | {'Sky':<5} | {'Contrast':<5} | {'Reason'}")
        print("-" * 60)
        
        for cctv in samples:
            # 처리 전 상태 백업 (테스트이므로)
            original_active = cctv.is_active
            
            result = vision_filter.process_candidate(cctv)
            
            status = "PASS" if cctv.is_active else "FAIL"
            if not result: status = "ERR"
            
            print(f"{cctv.cctv_name[:28]:<30} | {status:<10} | {cctv.score_sky:.2f} | {cctv.score_contrast:.1f} | {cctv.disabled_reason}")
            
            if result: success_count += 1
            
        print("-" * 60)
        print(f"[Stats] 샘플 처리 완료. 성공(연결됨): {success_count}/{len(samples)}")

    except Exception as e:
        print(f"[Error] 샘플링 중 오류: {e}")

if __name__ == "__main__":
    run_vision_filter_sample()
