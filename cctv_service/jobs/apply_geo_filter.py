from pathlib import Path
import json
from cctv_service.models import OperationalCCTV
from cctv_service.filters.geo import GeoFilter

def run_geo_filter():
    print("[Filter] Geo Filter 작업을 시작합니다...")
    
    # 1. 마스터 리스트 로드
    input_file = Path("cctv_service/data/cctv_master_list.json")
    if not input_file.exists():
        print(f"[Error] 파일이 없습니다: {input_file}")
        return

    try:
        with open(input_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            # JSON 데이터를 OperationalCCTV 객체 리스트로 변환
            cctv_list = [OperationalCCTV(**item) for item in data]
            
        print(f"[Filter] 총 {len(cctv_list)}개 CCTV 로드됨.")
        
        # 2. 필터 적용
        geo_filter = GeoFilter()
        geo_filter.apply(cctv_list)
        
        # 3. 결과 저장 (업데이트)
        with open(input_file, "w", encoding="utf-8") as f:
            json_data = [c.dict() for c in cctv_list]
            json.dump(json_data, f, indent=2, ensure_ascii=False, default=str)
            
        print(f"[Filter] 필터링 적용 완료. {input_file} 업데이트됨.")
        
        # 통계 출력
        active_count = sum(1 for c in cctv_list if c.is_candidate)
        print(f"[Stats] 남은 후보 CCTV: {active_count}개 (전체 {len(cctv_list)}개)")

    except Exception as e:
        print(f"[Error] 필터링 중 오류 발생: {e}")

if __name__ == "__main__":
    run_geo_filter()
