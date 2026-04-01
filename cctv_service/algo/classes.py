from enum import Enum

class WeatherClass(str, Enum):
    CLEAR = "Clear"
    FOG = "Fog"
    RAIN = "Rain"
    RAINFOG = "RainFog"
    SNOW = "Snow"
    SNOWFOG = "SnowFog"

class VisibilityRange(str, Enum):
    VERY_POOR = "0~1km (매우 나쁨)"
    POOR = "2~4km (나쁨)"
    GOOD = "5~9km (좋음)"
    VERY_GOOD = "10km 이상 (매우 좋음)"

def map_weather_to_visibility_range(weather_class: str, confidence: float = 1.0) -> VisibilityRange:
    """
    날씨 클래스와 신뢰도(Confidence)를 기반으로 시정 거리 범위를 추정합니다.
    (Heuristic Mapping)
    """
    w = weather_class.lower()
    
    # 1. 안개 계열 (가장 시정이 안 좋음)
    if "fog" in w:
        return VisibilityRange.VERY_POOR
        
    # 2. 강수 계열 (비/눈)
    # 비나 눈이 오면 시정이 2~4km 정도로 떨어지는 것으로 가정
    if "rain" in w or "snow" in w:
        return VisibilityRange.POOR
        
    # 3. 맑음 (Clear)
    if "clear" in w:
        # 모델이 '맑음'이라고 확신하면(0.9 이상) -> 매우 좋음
        if confidence >= 0.9:
            return VisibilityRange.VERY_GOOD
        # '맑음'이긴 한데 확신이 낮으면(약간 흐림/박무 가능성) -> 좋음
        else:
            return VisibilityRange.GOOD
            
    # Default Fallback
    return VisibilityRange.GOOD
