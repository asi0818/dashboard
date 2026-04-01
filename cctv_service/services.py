import json
import os
import asyncio
from pathlib import Path
from datetime import datetime
from typing import List, Optional

from cctv_service.config import BASE_DIR
from cctv_service.models import OperationalCCTV
from cctv_service.client import UTICClient
from cctv_service.utils.id_gen import generate_stable_id

DATA_FILE = Path(__file__).resolve().parent / "data" / "cctv_master_list.json"

# In-memory cache
_camera_cache: Optional[List[OperationalCCTV]] = None
_cache_loaded_at: Optional[datetime] = None


def _load_from_json() -> List[OperationalCCTV]:
    if not DATA_FILE.exists():
        return []
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        raw = json.load(f)
    return [OperationalCCTV(**item) for item in raw]


def get_cameras(force_reload: bool = False) -> List[OperationalCCTV]:
    global _camera_cache, _cache_loaded_at
    if _camera_cache is None or force_reload:
        _camera_cache = _load_from_json()
        _cache_loaded_at = datetime.now()
    return _camera_cache


def get_camera_by_id(stable_id: str) -> Optional[OperationalCCTV]:
    for cam in get_cameras():
        if cam.stable_id == stable_id:
            return cam
    return None


def get_filtered_cameras(
    is_active: Optional[bool] = None,
    is_candidate: Optional[bool] = None,
    region: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
) -> tuple[List[OperationalCCTV], int]:
    cameras = get_cameras()

    if is_active is not None:
        cameras = [c for c in cameras if c.is_active == is_active]
    if is_candidate is not None:
        cameras = [c for c in cameras if c.is_candidate == is_candidate]
    if region:
        cameras = [c for c in cameras if region in c.cctv_name or region in c.center_name]

    total = len(cameras)
    return cameras[offset:offset + limit], total


def get_stats() -> dict:
    cameras = get_cameras()
    total = len(cameras)
    active = sum(1 for c in cameras if c.is_active)
    candidate = sum(1 for c in cameras if c.is_candidate)
    disabled = sum(1 for c in cameras if not c.is_candidate)

    reason_counts: dict[str, int] = {}
    for c in cameras:
        if c.disabled_reason:
            key = c.disabled_reason.split(":")[0].strip() if ":" in c.disabled_reason else c.disabled_reason
            reason_counts[key] = reason_counts.get(key, 0) + 1

    return {
        "total": total,
        "active": active,
        "candidate": candidate,
        "disabled": disabled,
        "by_disabled_reason": reason_counts,
    }


def get_camera_weather(stable_id: str) -> Optional[dict]:
    """실시간 스냅샷을 캡처하고 날씨/가시성을 추론합니다."""
    from cctv_service.utils.image_proc import ImageProcessor
    from cctv_service.algo.inference import VisibilityEstimator

    cam = get_camera_by_id(stable_id)
    if cam is None:
        return None

    # Build stream URL
    url = cam.url
    if not url.startswith("http"):
        url = f"http://cctvsec.ktict.co.kr/{url}"

    image = ImageProcessor.download_image_from_url(url)
    if image is None:
        return None

    estimator = VisibilityEstimator()
    result = estimator.predict(image)
    if result is None:
        return None

    result["stable_id"] = stable_id
    result["timestamp"] = datetime.now()
    return result


def update_camera_status(stable_id: str, is_active: bool) -> bool:
    """카메라의 is_active 상태를 변경하고 JSON 파일에 저장합니다."""
    cameras = get_cameras()
    for cam in cameras:
        if cam.stable_id == stable_id:
            cam.is_active = is_active
            _save_to_json(cameras)
            return True
    return False


def _save_to_json(cameras: List[OperationalCCTV]):
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    # Atomic write: temp file → rename to prevent corruption from concurrent workers
    import tempfile
    data = json.dumps([c.model_dump(mode="json") for c in cameras], ensure_ascii=False, default=str)
    fd, tmp_path = tempfile.mkstemp(dir=DATA_FILE.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(data)
        os.replace(tmp_path, DATA_FILE)
    except Exception:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise


def refresh_from_utic() -> int:
    """UTIC에서 CCTV 목록을 새로 가져와 마스터 리스트를 갱신합니다."""
    client = UTICClient()
    raw_list = client.fetch_all_cctv_internal()
    if not raw_list:
        return 0

    existing = {c.stable_id: c for c in get_cameras()}
    now = datetime.now()
    new_count = 0

    for meta in raw_list:
        sid = generate_stable_id({
            "cctvname": meta.cctvname,
            "coordx": meta.coordx,
            "coordy": meta.coordy,
            "cctvtype": meta.cctvtype,
        })
        if sid in existing:
            existing[sid].last_seen_at = now
            # URL(HLS 토큰)은 시간이 지나면 만료되므로 항상 갱신
            if meta.cctvurl:
                existing[sid].url = meta.cctvurl
            # CCTVIP와 KIND도 갱신 (KBS 등 동적 URL 조회용)
            if meta.cctvip:
                existing[sid].cctv_ip = meta.cctvip
            if meta.kind:
                existing[sid].kind = meta.kind
        else:
            cam = OperationalCCTV(
                stable_id=sid,
                cctv_name=meta.cctvname,
                center_name=meta.centername,
                lat=meta.coordy,
                lon=meta.coordx,
                url=meta.cctvurl,
                cctv_type=meta.cctvtype,
                cctv_ip=meta.cctvip,
                kind=meta.kind,
                first_seen_at=now,
                last_seen_at=now,
            )
            existing[sid] = cam
            new_count += 1

    # Save back (atomic write to prevent corruption from concurrent workers)
    all_cameras = list(existing.values())
    _save_to_json(all_cameras)

    global _camera_cache
    _camera_cache = all_cameras
    return new_count
