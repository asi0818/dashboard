from fastapi import APIRouter, HTTPException, Query
from typing import Optional

from cctv_service.schemas import (
    CCTVOut,
    CCTVDetailOut,
    CCTVListResponse,
    WeatherOut,
    StatsOut,
)
from cctv_service import services

router = APIRouter()


@router.get("/cameras", response_model=CCTVListResponse)
async def list_cameras(
    is_active: Optional[bool] = Query(None, description="활성 상태 필터"),
    is_candidate: Optional[bool] = Query(None, description="후보 상태 필터"),
    region: Optional[str] = Query(None, description="지역명 검색 (이름에 포함)"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
):
    """CCTV 카메라 목록을 조회합니다."""
    cameras, total = services.get_filtered_cameras(
        is_active=is_active,
        is_candidate=is_candidate,
        region=region,
        limit=limit,
        offset=offset,
    )
    return CCTVListResponse(
        total=total,
        cameras=[CCTVOut(**c.model_dump()) for c in cameras],
    )


@router.get("/cameras/{stable_id}", response_model=CCTVDetailOut)
async def get_camera(stable_id: str):
    """특정 CCTV의 상세 정보를 조회합니다."""
    cam = services.get_camera_by_id(stable_id)
    if cam is None:
        raise HTTPException(status_code=404, detail="CCTV를 찾을 수 없습니다.")
    return CCTVDetailOut(**cam.model_dump())


@router.get("/cameras/{stable_id}/weather", response_model=WeatherOut)
async def get_camera_weather(stable_id: str):
    """특정 CCTV의 실시간 날씨/가시성을 추정합니다."""
    result = services.get_camera_weather(stable_id)
    if result is None:
        raise HTTPException(
            status_code=503,
            detail="날씨 정보를 가져올 수 없습니다. 스트림 접속 실패 또는 추론 오류.",
        )
    return WeatherOut(**result)


@router.get("/stats", response_model=StatsOut)
async def get_stats():
    """CCTV 전체 통계를 조회합니다."""
    return StatsOut(**services.get_stats())


@router.patch("/cameras/{stable_id}/status")
async def update_camera_status(stable_id: str, body: dict):
    """CCTV의 활성 상태를 변경합니다."""
    if "is_active" not in body:
        raise HTTPException(status_code=422, detail="is_active 필드가 필요합니다.")
    found = services.update_camera_status(stable_id, bool(body["is_active"]))
    if not found:
        raise HTTPException(status_code=404, detail="CCTV를 찾을 수 없습니다.")
    return {"stable_id": stable_id, "is_active": body["is_active"]}


@router.post("/scan")
async def scan_utic():
    """UTIC에서 CCTV 목록을 새로 가져옵니다."""
    new_count = services.refresh_from_utic()
    total = len(services.get_cameras())
    return {"message": f"스캔 완료. 신규 {new_count}개 추가. 총 {total}개."}
