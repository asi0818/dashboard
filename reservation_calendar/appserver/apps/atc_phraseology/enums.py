import enum


class FlightPhase(str, enum.Enum):
    """비행 단계"""
    PREFLIGHT = "preflight"
    TAXI = "taxi"
    TAKEOFF = "takeoff"
    CLIMB = "climb"
    CRUISE = "cruise"
    DESCENT = "descent"
    APPROACH = "approach"
    LANDING = "landing"
    PARKING = "parking"


class ATCRole(str, enum.Enum):
    """발화자 역할"""
    ATC = "atc"
    PILOT = "pilot"


class SituationType(str, enum.Enum):
    """상황 유형"""
    NORMAL = "normal"
    EMERGENCY = "emergency"
    GO_AROUND = "go_around"
    HOLD = "hold"
    DIVERT = "divert"
    WEATHER = "weather"


class PositionType(str, enum.Enum):
    """위치 유형"""
    RUNWAY = "runway"
    TAXIWAY = "taxiway"
    HOLDING_POINT = "holding_point"
    APRON = "apron"
    FINAL = "final"
    BASE = "base"
    DOWNWIND = "downwind"
    CROSSWIND = "crosswind"
    DEPARTURE = "departure"
    ENROUTE = "enroute"
    INITIAL = "initial"
