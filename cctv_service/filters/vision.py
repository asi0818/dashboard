from typing import List, Optional
from cctv_service.models import OperationalCCTV
from cctv_service.utils.image_proc import ImageProcessor

class VisionFilter:
    """
    이미지 분석을 통해 시정 추정에 적합한 CCTV를 선별하는 필터.
    """
    
    # 내부 API ID를 실제 HLS URL로 변환하기 위한 베이스 도메인
    BASE_STREAM_DOMAIN = "http://cctvsec.ktict.co.kr"

    def __init__(self):
        self.processor = ImageProcessor()

    def process_candidate(self, cctv: OperationalCCTV) -> bool:
        """
        단일 CCTV에 대해 이미지 분석을 수행하고 점수를 업데이트합니다.
        """
        raw_url = cctv.url
        if not raw_url:
            cctv.disabled_reason = "No URL"
            return False

        # URL 구성 로직
        # 만약 raw_url이 "http"로 시작하지 않으면 internal ID로 간주하고 조합
        if not raw_url.startswith("http"):
            target_url = f"{self.BASE_STREAM_DOMAIN}/{raw_url}"
        else:
            target_url = raw_url
            
        img = self.processor.download_image_from_url(target_url)
        if img is None:
            cctv.disabled_reason = "Download/Capture Failed"
            return False
            
        scores = self.processor.analyze_image(img)
        
        cctv.score_sky = scores['sky_fraction']
        cctv.score_contrast = scores['contrast']
        cctv.score_horizon = scores['edge_density']

        # 종합 점수: sky 비중 높게, edge_density 낮을수록 좋음 (하늘이 트여있음)
        edge_penalty = min(scores['edge_density'] * 2.0, 0.3)  # 엣지 많으면 감점
        cctv.vision_score = (scores['sky_fraction'] * 0.7) + (min(scores['contrast'], 80) / 80 * 0.15) - edge_penalty + 0.15

        # 선별 기준:
        # 1) 하늘이 상단 40%의 25% 이상 보여야 함
        # 2) 엣지 밀도가 너무 높으면 건물/나무로 꽉 찬 화면
        # 3) 대비가 최소한 있어야 함 (어두운 화면 제외)
        if cctv.score_sky >= 0.25 and scores['edge_density'] < 0.15 and scores['contrast'] > 15:
            cctv.is_active = True
            cctv.disabled_reason = None
        else:
            cctv.is_active = False
            reasons = []
            if cctv.score_sky < 0.25:
                reasons.append(f"Low sky({cctv.score_sky:.2f}<0.25)")
            if scores['edge_density'] >= 0.15:
                reasons.append(f"High edge({scores['edge_density']:.2f})")
            if scores['contrast'] <= 15:
                reasons.append(f"Low contrast({scores['contrast']:.1f})")
            cctv.disabled_reason = "; ".join(reasons)

        return True
