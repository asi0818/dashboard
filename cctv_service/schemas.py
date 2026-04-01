from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime


class CCTVOut(BaseModel):
    stable_id: str
    cctv_name: str
    center_name: str
    lat: float
    lon: float
    cctv_type: int
    is_candidate: bool
    is_active: bool
    disabled_reason: Optional[str] = None
    geo_score: float
    vision_score: float
    score_sky: float
    score_contrast: float


class CCTVDetailOut(CCTVOut):
    url: str
    first_seen_at: datetime
    last_seen_at: datetime
    score_horizon: float


class CCTVListResponse(BaseModel):
    total: int
    cameras: List[CCTVOut]


class WeatherOut(BaseModel):
    stable_id: str
    weather_class: str
    confidence: float
    visibility_range: str
    raw_probs: Optional[List[float]] = None
    timestamp: datetime


class StatsOut(BaseModel):
    total: int
    active: int
    candidate: int
    disabled: int
    by_disabled_reason: dict[str, int] = {}
