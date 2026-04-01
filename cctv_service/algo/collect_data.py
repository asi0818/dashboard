"""
CCTV 날씨 학습 데이터 자동 수집기

Open-Meteo API(무료) 또는 기상청 API를 사용하여 현재 날씨를 판별하고,
CCTV 스냅샷을 캡처하여 날씨 클래스별 폴더에 자동 저장합니다.

사용법:
    # 1회 수집 (기본 20개 CCTV)
    python -m cctv_service.algo.collect_data

    # 반복 수집 (30분 간격)
    python -m cctv_service.algo.collect_data --loop --interval 1800

    # 데이터셋 통계 확인
    python -m cctv_service.algo.collect_data --stats

디렉토리 구조 (자동 생성):
    cctv_service/data/weather_dataset/
        Clear/
        Fog/
        Rain/
        RainFog/
        Snow/
        SnowFog/
"""

import json
import time
import urllib.request
import ssl
import random
from datetime import datetime
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

# ── 경로 설정 ──
BASE_DIR = Path(__file__).resolve().parent.parent
DATASET_DIR = BASE_DIR / "data" / "weather_dataset"
GEOJSON_PATH = BASE_DIR.parent / "aqup-map" / "data" / "cctv_sites.geojson"

# ── Open-Meteo API (무료, 키 불필요) ──
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

# ── KMA API (기상청 APIHUB, 선택사항) ──
KMA_API_KEY = ""  # .env에서 로드하거나 직접 설정


# ── WMO Weather Code → 날씨 클래스 매핑 ──
# https://www.nodc.noaa.gov/archive/arc0021/0002199/1.1/data/0-data/HTML/WMO-CODE/WMO4677.HTM
def classify_from_wmo(code: int, visibility: float, humidity: int, temp: float) -> str:
    """
    WMO weather code + 부가 정보로 날씨 클래스를 결정합니다.

    Args:
        code: WMO weather code (0-99)
        visibility: 가시거리 (m)
        humidity: 상대습도 (%)
        temp: 기온 (℃)
    """
    is_foggy = visibility < 1000 or (humidity >= 95 and code <= 4)

    # 눈 계열 (70-79, 85-86)
    if code in range(71, 78) or code in (85, 86):
        return "SnowFog" if is_foggy else "Snow"

    # 비 계열 (51-67, 80-82, 95-99)
    if code in range(51, 68) or code in range(80, 83) or code in range(95, 100):
        return "RainFog" if is_foggy else "Rain"

    # 비/눈 혼합 (66-67 이미 위에서 처리됨)
    if code in (66, 67):
        return "Snow" if temp <= 0 else "Rain"

    # 안개 (45, 48)
    if code in (45, 48) or is_foggy:
        return "Fog"

    # 맑음/흐림
    return "Clear"


def fetch_weather_openmeteo(lat: float, lon: float) -> Optional[dict]:
    """Open-Meteo API로 현재 날씨를 조회합니다."""
    params = (
        f"?latitude={lat:.2f}&longitude={lon:.2f}"
        f"&current=temperature_2m,relative_humidity_2m,weather_code,visibility"
        f"&timezone=Asia/Seoul"
    )
    url = OPEN_METEO_URL + params

    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))

        current = data.get("current", {})
        return {
            "weather_code": current.get("weather_code", 0),
            "temp": current.get("temperature_2m", 20.0),
            "humidity": current.get("relative_humidity_2m", 50),
            "visibility": current.get("visibility", 10000.0),
        }
    except Exception as e:
        print(f"  [Weather] Open-Meteo failed: {e}")
        return None


def capture_cctv_snapshot(cctv_id: str) -> Optional[np.ndarray]:
    """CCTV ID로 실시간 스트림에서 프레임을 캡처합니다."""
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    try:
        # 1단계: CCTV 상세 정보 조회
        info_url = f"http://www.utic.go.kr/map/getCctvInfoById.do?cctvId={cctv_id}"
        req = urllib.request.Request(info_url, headers={"Referer": "http://www.utic.go.kr/"})
        with urllib.request.urlopen(req, timeout=5, context=ctx) as resp:
            info = json.loads(resp.read().decode("utf-8"))

        cctv_ip = info.get("CCTVIP", "")
        stream_id = info.get("ID", "")

        if not cctv_ip:
            return None

        # 2단계: 스트림 URL 조회
        stream_api = f"http://www.utic.go.kr/map/getGyeonggiCctvUrl.do?cctvIp={cctv_ip}"
        req2 = urllib.request.Request(stream_api, headers={"Referer": "http://www.utic.go.kr/"})
        with urllib.request.urlopen(req2, timeout=5, context=ctx) as resp2:
            raw_url = resp2.read().decode("utf-8").strip()

        if not raw_url or raw_url == "null":
            if stream_id:
                raw_url = f"http://cctvsec.ktict.co.kr/{stream_id}"
            else:
                return None

        if raw_url.startswith("//"):
            raw_url = "https:" + raw_url

        # 3단계: 프레임 캡처
        cap = cv2.VideoCapture(raw_url)
        if not cap.isOpened():
            return None
        ret, frame = cap.read()
        cap.release()
        return frame if ret else None

    except Exception as e:
        print(f"  [Capture] Failed for {cctv_id}: {e}")
        return None


def load_cctv_list() -> list:
    """GeoJSON에서 CCTV 목록 로드"""
    if not GEOJSON_PATH.exists():
        print(f"[Error] GeoJSON not found: {GEOJSON_PATH}")
        return []

    with open(GEOJSON_PATH, "r", encoding="utf-8") as f:
        geo = json.load(f)

    cctvs = []
    for feat in geo["features"]:
        props = feat["properties"]
        coords = feat["geometry"]["coordinates"]
        cctv_id = props.get("cctvId", "")
        if not cctv_id:
            continue
        cctvs.append({
            "cctvId": cctv_id,
            "name": props.get("name", ""),
            "lon": coords[0],
            "lat": coords[1],
        })
    return cctvs


def collect_once(cctvs: list, max_per_run: int = 20) -> dict:
    """
    1회 수집: 날씨 조회 → CCTV 스냅샷 → 폴더에 저장

    Args:
        cctvs: CCTV 목록
        max_per_run: 1회당 최대 캡처 수

    Returns:
        수집 통계 dict
    """
    now = datetime.now()
    timestamp = now.strftime("%Y%m%d_%H%M%S")
    stats = {"total": 0, "success": 0, "failed": 0, "by_class": {}}

    # 폴더 생성
    for cls in ["Clear", "Fog", "Rain", "RainFog", "Snow", "SnowFog"]:
        (DATASET_DIR / cls).mkdir(parents=True, exist_ok=True)

    # 날씨 캐시 (같은 위경도 반복 방지 - 0.5도 격자)
    weather_cache = {}

    sampled = random.sample(cctvs, min(max_per_run, len(cctvs)))
    print(f"\n[Collect] {timestamp} - {len(sampled)} CCTVs selected")

    for cctv in sampled:
        stats["total"] += 1
        cctv_id = cctv["cctvId"]
        lat, lon = cctv["lat"], cctv["lon"]

        # 날씨 조회 (0.5도 격자 캐시)
        cache_key = (round(lat * 2) / 2, round(lon * 2) / 2)
        if cache_key not in weather_cache:
            weather = fetch_weather_openmeteo(lat, lon)
            weather_cache[cache_key] = weather
        else:
            weather = weather_cache[cache_key]

        if weather is None:
            stats["failed"] += 1
            continue

        # 날씨 분류
        weather_class = classify_from_wmo(
            code=weather["weather_code"],
            visibility=weather["visibility"],
            humidity=weather["humidity"],
            temp=weather["temp"],
        )

        # 스냅샷 캡처
        frame = capture_cctv_snapshot(cctv_id)
        if frame is None:
            print(f"  [{cctv_id}] Capture failed")
            stats["failed"] += 1
            continue

        # 저장
        filename = f"{cctv_id}_{timestamp}.jpg"
        save_path = DATASET_DIR / weather_class / filename
        cv2.imwrite(str(save_path), frame)

        stats["success"] += 1
        stats["by_class"][weather_class] = stats["by_class"].get(weather_class, 0) + 1
        print(f"  [{cctv_id}] {weather_class} (WMO={weather['weather_code']}, "
              f"vis={weather['visibility']:.0f}m, RH={weather['humidity']}%, "
              f"T={weather['temp']}°C) → {filename}")

    return stats


def print_dataset_stats():
    """현재 데이터셋 통계 출력"""
    if not DATASET_DIR.exists():
        print("Dataset directory not found.")
        return

    print(f"\n=== Dataset Stats ({DATASET_DIR}) ===")
    total = 0
    for cls_dir in sorted(DATASET_DIR.iterdir()):
        if cls_dir.is_dir():
            count = len(list(cls_dir.glob("*.jpg")))
            total += count
            bar = "#" * min(count // 5, 40)
            print(f"  {cls_dir.name:10s}: {count:5d} {bar}")
    print(f"  {'TOTAL':10s}: {total:5d}")


def main():
    import argparse

    parser = argparse.ArgumentParser(description="CCTV 날씨 학습 데이터 자동 수집기")
    parser.add_argument("--loop", action="store_true", help="반복 수집 모드")
    parser.add_argument("--interval", type=int, default=1800, help="반복 간격 (초, 기본 30분)")
    parser.add_argument("--max-per-run", type=int, default=20, help="1회당 최대 캡처 수")
    parser.add_argument("--stats", action="store_true", help="데이터셋 통계만 출력")
    args = parser.parse_args()

    if args.stats:
        print_dataset_stats()
        return

    cctvs = load_cctv_list()
    if not cctvs:
        print("[Error] No CCTVs loaded.")
        return

    print(f"[Init] Loaded {len(cctvs)} CCTVs from GeoJSON")
    print(f"[Init] Dataset dir: {DATASET_DIR}")

    if args.loop:
        print(f"[Init] Loop mode: every {args.interval}s, max {args.max_per_run}/run")
        run_count = 0
        while True:
            run_count += 1
            print(f"\n{'='*50}")
            print(f"Run #{run_count} at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            stats = collect_once(cctvs, max_per_run=args.max_per_run)
            print(f"Result: {stats['success']}/{stats['total']} success, by class: {stats['by_class']}")
            print_dataset_stats()
            print(f"Next run in {args.interval}s...")
            time.sleep(args.interval)
    else:
        stats = collect_once(cctvs, max_per_run=args.max_per_run)
        print(f"\nResult: {stats['success']}/{stats['total']} success")
        print(f"By class: {stats['by_class']}")
        print_dataset_stats()


if __name__ == "__main__":
    main()
