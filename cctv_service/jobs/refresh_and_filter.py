"""
CCTV URL 갱신 후 비전 필터 즉시 실행

1단계: UTIC에서 최신 URL(HLS 토큰) 가져와 마스터 리스트 갱신
2단계: 갱신된 URL로 비전 필터 실행 (토큰 만료 전 처리)
"""
import json
import time
import urllib3
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

from cctv_service.models import OperationalCCTV
from cctv_service.filters.vision import VisionFilter
from cctv_service.services import refresh_from_utic, get_cameras, DATA_FILE

MAX_WORKERS = 30
SAVE_INTERVAL = 300


def run():
    # ── 1단계: URL 갱신 ──
    print("[1/2] UTIC에서 최신 CCTV URL 갱신 중...")
    new_count = refresh_from_utic()
    cameras = get_cameras(force_reload=True)
    candidates = [c for c in cameras if c.is_candidate]
    print(f"  갱신 완료. 신규 {new_count}개. 총 {len(cameras)}개, 후보 {len(candidates)}개")

    if not candidates:
        print("[Done] 후보 없음.")
        return

    # ── 2단계: 비전 필터 실행 ──
    print(f"[2/2] 비전 필터 실행 ({MAX_WORKERS} 스레드)...")
    vision = VisionFilter()
    processed = 0
    success = 0
    fail = 0
    start = time.time()

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures = {pool.submit(vision.process_candidate, c): c for c in candidates}

        for future in as_completed(futures):
            cctv = futures[future]
            try:
                if future.result():
                    success += 1
                else:
                    fail += 1
            except Exception as e:
                print(f"  [Err] {cctv.cctv_name}: {e}")
                fail += 1

            processed += 1
            if processed % 100 == 0:
                elapsed = time.time() - start
                rate = processed / elapsed
                active_so_far = sum(1 for c in candidates[:processed] if c.is_active)
                print(f"  [{processed}/{len(candidates)}] {rate:.1f}/s  Pass:{success} Fail:{fail} Active:{active_so_far}")

            if processed % SAVE_INTERVAL == 0:
                _save(cameras)

    _save(cameras)

    total_time = time.time() - start
    active = sum(1 for c in candidates if c.is_active)
    print("-" * 50)
    print(f"[Done] {total_time:.1f}s, Processed:{processed}, Success:{success}, Active:{active}")
    print("-" * 50)


def _save(cameras):
    print("  [Save] ...")
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump([c.dict() for c in cameras], f, indent=2, ensure_ascii=False, default=str)


if __name__ == "__main__":
    run()
