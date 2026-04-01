from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime

class CCTVMetadata(BaseModel):
    """
    Raw metadata from UTIC API.
    """
    cctvname: str = Field(alias="cctvname")
    centername: str = Field(default="", alias="centername") # Optional in XML
    cctvtype: int = Field(alias="cctvtype")
    coordx: float = Field(alias="coordx")
    coordy: float = Field(alias="coordy")
    cctvurl: str = Field(alias="cctvurl")
    cctvformat: Optional[str] = Field(default=None, alias="cctvformat")
    kind: Optional[str] = Field(default=None, alias="kind")  # Camera kind (KB=KBS, EC=경찰청, etc.)
    cctvip: Optional[str] = Field(default=None, alias="cctvip")  # CCTVIP for dynamic stream URL lookup
    
    class Config:
        allow_population_by_field_name = True

class OperationalCCTV(BaseModel):
    """
    Full Schema for Database Storage (Operational).
    """
    stable_id: str # SHA-1 Hash
    cctv_name: str
    center_name: str
    lat: float
    lon: float
    url: str
    cctv_type: int
    cctv_ip: Optional[str] = None  # CCTVIP for dynamic stream URL lookup (esp. KBS cameras)
    kind: Optional[str] = None  # Camera kind (KB=KBS, EC=경찰청, etc.)
    
    # Operational Status
    first_seen_at: datetime = Field(default_factory=datetime.now)
    last_seen_at: datetime = Field(default_factory=datetime.now)
    is_candidate: bool = True # Passed Geo Filter
    is_active: bool = False   # Passed Vision Filter (Final Selection)
    disabled_reason: Optional[str] = None
    
    # Scores
    geo_score: float = 0.0
    vision_score: float = 0.0
    
    # Detailed Metrics
    score_sky: float = 0.0
    score_horizon: float = 0.0
    score_contrast: float = 0.0
    
    class Config:
        arbitrary_types_allowed = True
