import cv2
import numpy as np
import requests
from typing import Optional, Tuple

class ImageProcessor:
    """
    이미지 다운로드 및 OpenCV 기반 분석을 담당하는 유틸리티 클래스입니다.
    """
    
    @staticmethod
    def download_image_from_url(url: str, timeout: int = 5) -> Optional[np.ndarray]:
        """
        URL에서 이미지를 다운로드하거나, 
        HLS 스트림(m3u8)인 경우 첫 프레임을 캡처합니다.
        """
        # 1. HLS 스트림 처리
        if ".m3u8" in url or "cctvsec.ktict.co.kr" in url:
             return ImageProcessor.capture_frame_from_stream(url)

        # 2. 일반 이미지 다운로드
        try:
            resp = requests.get(url, timeout=timeout, verify=False)
            if resp.status_code != 200:
                return None
                
            image_array = np.asarray(bytearray(resp.content), dtype=np.uint8)
            img = cv2.imdecode(image_array, cv2.IMREAD_COLOR)
            return img
        except Exception as e:
            # print(f"[ImgProc] Download failed: {e}")
            return None

    @staticmethod
    def capture_frame_from_stream(url: str) -> Optional[np.ndarray]:
        """
        영상 스트림(HLS 등)에서 프레임 하나를 캡처합니다.
        """
        try:
            cap = cv2.VideoCapture(url)
            if not cap.isOpened():
                return None
            
            ret, frame = cap.read()
            cap.release()
            
            if ret:
                return frame
            return None
        except Exception as e:
            # print(f"[ImgProc] Stream capture failed: {e}")
            return None

    @staticmethod
    def analyze_image(img: np.ndarray) -> dict:
        """
        이미지를 분석하여 주요 지표를 반환합니다.
        - sky_fraction: 하늘로 추정되는 영역의 비율 (간이 알고리즘)
        - contrast: 이미지 대비 (표준편차)
        - edge_density: 엣지 밀도 (복잡도)
        """
        if img is None:
            return {}
            
        h, w, _ = img.shape
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # 1. 대비 (Contrast)
        contrast = np.std(gray)
        
        # 2. 엣지 밀도 (Edge Density)
        edges = cv2.Canny(gray, 100, 200)
        edge_density = np.sum(edges) / (w * h * 255)
        
        # 3. 하늘 비율 (Sky Fraction) - 상단 40%에서 분석
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        top_region = hsv[0:int(h*0.4), :]

        # 밝은 회색/흰색 하늘 (흐린 날, 맑은 날 밝은 부분)
        lower_gray = np.array([0, 0, 130])
        upper_gray = np.array([180, 60, 255])
        mask_gray = cv2.inRange(top_region, lower_gray, upper_gray)

        # 파란 하늘 (맑은 날)
        lower_blue = np.array([85, 30, 50])
        upper_blue = np.array([135, 255, 255])
        mask_blue = cv2.inRange(top_region, lower_blue, upper_blue)

        # 연한 하늘 (옅은 파란색, 흰색에 가까운 하늘)
        lower_light = np.array([0, 0, 180])
        upper_light = np.array([180, 40, 255])
        mask_light = cv2.inRange(top_region, lower_light, upper_light)

        combined_mask = cv2.bitwise_or(mask_gray, mask_blue)
        combined_mask = cv2.bitwise_or(combined_mask, mask_light)
        sky_pixels = cv2.countNonZero(combined_mask)
        total_pixels = top_region.shape[0] * top_region.shape[1]

        sky_fraction_top = sky_pixels / total_pixels if total_pixels > 0 else 0.0
        
        return {
            "contrast": float(contrast),
            "edge_density": float(edge_density),
            "sky_fraction": float(sky_fraction_top)
        }
