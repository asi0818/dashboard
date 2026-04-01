from typing import List, Set
from cctv_service.models import OperationalCCTV

class GeoFilter:
    """
    지리적 특성 및 키워드를 기반으로 CCTV를 필터링하는 클래스입니다.
    터널, 지하차도, 실내 등 시정(Visibility) 관측에 부적합한 CCTV를 제외합니다.
    """
    
    # 제외할 키워드 목록 (터널, 지하, 실내 관련)
    EXCLUDE_KEYWORDS: Set[str] = {
        "터널", "지하", "실내", "단속", "과속", # 단속 카메라는 주로 바닥을 향함
        "TG", "영업소", # 요금소 캐노피 아래일 가능성
        "휴게소", # 휴게소 내부는 복잡할 수 있음 (선별적 적용 고려)
        "졸음쉼터"
    }

    def apply(self, cctv_list: List[OperationalCCTV]) -> List[OperationalCCTV]:
        """
        CCTV 목록을 받아 필터링 규칙을 적용하고, 
        부적합한 CCTV의 is_candidate를 False로 설정하고 disabled_reason을 업데이트합니다.
        """
        filtered_count = 0
        
        for cctv in cctv_list:
            if not cctv.is_candidate:
                continue
                
            reason = self._check_exclusion(cctv)
            if reason:
                cctv.is_candidate = False
                cctv.disabled_reason = f"GeoFilter: {reason}"
                filtered_count += 1
                
        print(f"[GeoFilter] {len(cctv_list)}개 중 {filtered_count}개 제외 처리됨.")
        return cctv_list

    def _check_exclusion(self, cctv: OperationalCCTV) -> str:
        """
        개별 CCTV에 대한 제외 사유를 확인합니다.
        """
        name = cctv.cctv_name
        
        # 1. 키워드 검사
        for keyword in self.EXCLUDE_KEYWORDS:
            if keyword in name:
                return f"Keyword '{keyword}' matched"
                
        # 2. 추가적인 지리적 로직이 있다면 여기에 구현 (예: 고도 데이터 확인)
        
        return ""
