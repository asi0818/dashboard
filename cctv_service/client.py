import requests
import xml.etree.ElementTree as ET
from typing import List, Optional
from .config import UTIC_API_KEY, ITS_API_KEY
from .models import CCTVMetadata

class UTICClient:
    """
    Client for UTIC CCTV.
    Includes fallback to internal map endpoint since OpenAPI key is unstable.
    """
    OPENAPI_URL = "https://openapi.its.go.kr:9443/cctvInfo"  # ITS OpenAPI (전체 HLS URL)
    INTERNAL_LIST_URL = "https://www.utic.go.kr/map/mapcctv.do"  # UTIC JSON List (ID만)

    def __init__(self, api_key: Optional[str] = None, its_api_key: Optional[str] = None):
        self.api_key = api_key or UTIC_API_KEY
        self.its_api_key = its_api_key or ITS_API_KEY

    def fetch_all_cctv_internal(self) -> List[CCTVMetadata]:
        """
        Fetches ALL CCTVs using the internal map endpoint.
        """
        print(f"[UTIC] Fetching Internal Master List from {self.INTERNAL_LIST_URL}...")
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
            "Referer": "https://www.utic.go.kr/"
        }
        
        try:
            # SSL verify=False needed for some environments/gov sites
            resp = requests.get(self.INTERNAL_LIST_URL, headers=headers, verify=False, timeout=30)
            resp.raise_for_status()
            
            data = resp.json()
            # Data structure: [{"CCTVID":..., "CCTVNAME":..., "XCOORD":..., "YCOORD":...}, ...]
            
            results = []
            for item in data:
                try:
                    # Map fields
                    # Internal API keys are uppercase: CCTVID, CCTVNAME, XCOORD, YCOORD
                    # Some inputs might be missing
                    
                    # Heuristic for cctv type: MOVIE="Y" -> Streaming(1), "N" -> Snapshot(3)?
                    # Consistently, we prefer Snapshot. 
                    is_movie = item.get("MOVIE") == "Y"
                    c_type = 1 if is_movie else 3 
                    
                    meta = CCTVMetadata(
                        cctvname=item.get("CCTVNAME") or item.get("NAME") or "Unknown",
                        centername=item.get("CENTERNAME", ""),
                        cctvtype=c_type,
                        coordx=float(item.get("XCOORD") or 0.0),
                        coordy=float(item.get("YCOORD") or 0.0),
                        cctvurl=item.get("ID") or "", # The 'ID' field seems to hold the stream key/url part
                        cctvformat="internal",
                        kind=item.get("KIND", ""),  # Camera kind (KB=KBS, EC=경찰청, etc.)
                        cctvip=item.get("CCTVIP", ""),  # For dynamic stream URL lookup
                    )
                    
                    if meta.coordx > 0 and meta.coordy > 0:
                         results.append(meta)
                         
                except Exception as e:
                    # print(f"Skip item: {e}")
                    continue
                    
            print(f"[UTIC] Fetched {len(results)} items via Internal API.")
            return results
            
        except Exception as e:
            print(f"[ERROR] Internal API failed: {e}")
            return []

    def fetch_cctv_openapi_bbox(self, min_x: float, max_x: float, min_y: float, max_y: float, cctv_type: int = 1) -> List[CCTVMetadata]:
        """
        OpenAPI를 사용하여 bbox 영역의 CCTV 목록을 가져옵니다.
        XML 응답에서 전체 HLS cctvurl을 포함합니다.
        """
        if not self.its_api_key:
            print("[ITS] No ITS API key configured. Skipping OpenAPI call.")
            return []

        params = {
            "apiKey": self.its_api_key,
            "type": "its",
            "cctvType": str(cctv_type),
            "minX": str(min_x),
            "maxX": str(max_x),
            "minY": str(min_y),
            "maxY": str(max_y),
            "getType": "xml",
        }

        try:
            resp = requests.get(self.OPENAPI_URL, params=params, timeout=30, verify=False)
            resp.raise_for_status()

            root = ET.fromstring(resp.text)
            results = []
            for data_el in root.findall("data"):
                try:
                    name = (data_el.findtext("cctvname") or "Unknown").rstrip(";").strip()
                    coordx_str = (data_el.findtext("coordx") or "0").rstrip(";").strip()
                    coordy_str = (data_el.findtext("coordy") or "0").rstrip(";").strip()
                    url = (data_el.findtext("cctvurl") or "").strip()
                    fmt = (data_el.findtext("cctvformat") or "").strip()
                    c_type = int(data_el.findtext("cctvtype") or "1")

                    cx = float(coordx_str)
                    cy = float(coordy_str)
                    if cx <= 0 or cy <= 0:
                        continue

                    meta = CCTVMetadata(
                        cctvname=name,
                        centername="",
                        cctvtype=c_type,
                        coordx=cx,
                        coordy=cy,
                        cctvurl=url,
                        cctvformat=fmt,
                    )
                    results.append(meta)
                except Exception:
                    continue

            return results
        except Exception as e:
            print(f"[ERROR] OpenAPI bbox fetch failed: {e}")
            return []

    def fetch_all_cctv_openapi(self) -> List[CCTVMetadata]:
        """
        OpenAPI를 사용하여 한반도 전체 CCTV를 격자 방식으로 수집합니다.
        전체 HLS URL을 포함한 CCTVMetadata를 반환합니다.
        """
        # 한반도 범위를 1도 격자로 분할
        MIN_X, MAX_X = 124.0, 132.0
        MIN_Y, MAX_Y = 33.0, 39.0
        STEP = 1.0

        all_results = []
        seen_urls = set()

        x = MIN_X
        while x < MAX_X:
            y = MIN_Y
            while y < MAX_Y:
                items = self.fetch_cctv_openapi_bbox(x, x + STEP, y, y + STEP)
                for item in items:
                    if item.cctvurl and item.cctvurl not in seen_urls:
                        seen_urls.add(item.cctvurl)
                        all_results.append(item)
                y += STEP
            x += STEP

        print(f"[UTIC] OpenAPI: Collected {len(all_results)} unique CCTVs with full URLs.")
        return all_results
