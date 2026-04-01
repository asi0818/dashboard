# metar_service.py
# 항공기상청(AMO) METAR/TAF 스크래핑 서비스
#
# 데이터 소스: https://global.amo.go.kr/observation/metar.do
# 군공항 포함 전국 공항 METAR 정보 제공

from __future__ import annotations

import re
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

try:
    import httpx
    from bs4 import BeautifulSoup
    _HAS_DEPS = True
except ImportError as _e:
    _HAS_DEPS = False
    logging.getLogger(__name__).warning(
        "metar_service: missing dependencies (httpx/bs4). "
        "Install with: pip install httpx beautifulsoup4. Error: %s", _e
    )

logger = logging.getLogger(__name__)

# ------------------------------------
# Constants
# ------------------------------------
AMO_BASE_URL = "https://global.amo.go.kr"
METAR_LIST_URL = f"{AMO_BASE_URL}/observation/SearchObsMetarList.do"
METAR_DETAIL_URL = f"{AMO_BASE_URL}/observation/PkObsMetarList.do"
TAF_LIST_URL = f"{AMO_BASE_URL}/forecast/SearchAirFcstBeforeList.do"

REQUEST_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Referer": f"{AMO_BASE_URL}/observation/metar.do",
    "X-Requested-With": "XMLHttpRequest",
}

REQUEST_TIMEOUT = 10  # seconds

# 공항 분류
CIVILIAN_AIRPORTS = [
    "RKSI", "RKSS", "RKPC", "RKJB", "RKPU", "RKNY", "RKJY",
    "RKPK", "RKTU", "RKTN", "RKJJ", "RKTH", "RKPS", "RKNW", "RKJK",
]
MILITARY_AIRPORTS = [
    "RKNL", "RKTF", "RKSW", "RKSO", "RKSM", "RKSU", "RKPM",
    "RKSD", "RKSF", "RKSP", "RKSQ", "RKSV", "RKNR", "RKNO",
    "RKNN", "RKNF", "RKTY", "RKTS", "RKTP", "RKTB", "RKTE", "RKTI",
]
AUTO_AIRPORTS = ["RKTL"]

# ICAO -> 한글 공항명 매핑 (EUC-KR 인코딩 문제 대비 정적 매핑)
AIRPORT_NAMES_KR: Dict[str, str] = {
    # 민간공항
    "RKSI": "인천공항",
    "RKSS": "김포공항",
    "RKPC": "제주공항",
    "RKJB": "무안공항",
    "RKPU": "울산공항",
    "RKNY": "양양공항",
    "RKJY": "여수공항",
    "RKPK": "김해공항",
    "RKTU": "청주공항",
    "RKTN": "대구공항",
    "RKJJ": "광주공항",
    "RKTH": "포항공항",
    "RKPS": "사천공항",
    "RKNW": "원주공항",
    "RKJK": "군산공항",
    # 군공항 / 관측소
    "RKTL": "울진",
    "RKNN": "강릉",
    "RKTE": "청원",
    "RKSM": "서울(성남)",
    "RKSO": "오산",
    "RKNF": "황병산",
    "RKNL": "울릉도",
    "RKTF": "신도안",
    "RKSP": "백령도",
    "RKSQ": "연평도",
    "RKPM": "모슬포",
    "RKTI": "중원",
    "RKTP": "서산",
    "RKTY": "예천",
    "RKSW": "수원",
    "RKTB": "덕적도",
    "RKSF": "신용산",
    "RKSV": "별립산",
    "RKSU": "여주",
    "RKNR": "상동",
    "RKSD": "매산리",
    "RKNO": "속초",
    "RKTS": "대전(진)",
}


# ------------------------------------
# METAR Parser helpers
# ------------------------------------
def parse_metar_fields(raw: str) -> Dict[str, Any]:
    """METAR 원문에서 주요 필드를 추출합니다."""
    result: Dict[str, Any] = {"raw": raw}

    # 타입 (METAR / SPECI)
    m = re.match(r"(METAR|SPECI)\s+", raw)
    if m:
        result["type"] = m.group(1)

    # ICAO code
    m = re.search(r"(RK[A-Z]{2})\s+", raw)
    if m:
        result["station"] = m.group(1)

    # 관측 시간 (DDHHMMz)
    m = re.search(r"(\d{6})Z", raw)
    if m:
        result["obs_time"] = m.group(1) + "Z"

    # 바람 (dddffGffKT)
    m = re.search(r"(\d{3}|VRB)(\d{2,3})(G(\d{2,3}))?KT", raw)
    if m:
        wind: Dict[str, Any] = {
            "direction": int(m.group(1)) if m.group(1) != "VRB" else "VRB",
            "speed_kt": int(m.group(2)),
        }
        if m.group(4):
            wind["gust_kt"] = int(m.group(4))
        result["wind"] = wind

    # 시정 (미터 또는 SM)
    m_vis = re.search(r"\s(\d{4})\s", raw)
    m_sm = re.search(r"(\d+)SM", raw)
    if m_vis:
        result["visibility_m"] = int(m_vis.group(1))
    elif m_sm:
        result["visibility_sm"] = int(m_sm.group(1))

    # 기온/이슬점 (TT/Td, M = minus)
    m = re.search(r"\s(M?\d{2})/(M?\d{2})\s", raw)
    if m:
        def _parse_temp(s: str) -> int:
            return -int(s[1:]) if s.startswith("M") else int(s)
        result["temperature_c"] = _parse_temp(m.group(1))
        result["dewpoint_c"] = _parse_temp(m.group(2))

    # 기압 (QNH or altimeter)
    m_q = re.search(r"Q(\d{4})", raw)
    m_a = re.search(r"A(\d{4})", raw)
    if m_q:
        result["qnh_hpa"] = int(m_q.group(1))
    elif m_a:
        result["altimeter_inhg"] = int(m_a.group(1)) / 100

    # 구름
    clouds = []
    for cm in re.finditer(r"(FEW|SCT|BKN|OVC|CLR|SKC|NCD|NSC|VV)(\d{3})?(///)?", raw):
        entry: Dict[str, Any] = {"cover": cm.group(1)}
        if cm.group(2):
            entry["base_ft"] = int(cm.group(2)) * 100
        clouds.append(entry)
    if clouds:
        result["clouds"] = clouds

    # 현재 날씨 현상 (RMK 이전 부분에서만 추출)
    main_part = raw.split("RMK")[0] if "RMK" in raw else raw
    wx_codes = re.findall(
        r"(?:^|\s)([+-]?(?:MI|BC|PR|DR|BL|SH|TS|FZ)?(?:DZ|RA|SN|SG|IC|PL|GR|GS|UP|BR|FG|FU|VA|DU|SA|HZ|PY|PO|SQ|FC|SS|DS)+)",
        main_part,
    )
    if wx_codes:
        result["weather"] = [w.strip() for w in wx_codes]

    return result


# ------------------------------------
# Cache
# ------------------------------------
class _MetarCache:
    """간단한 인메모리 캐시 (60초 TTL)."""

    def __init__(self, ttl_seconds: int = 60):
        self.ttl = ttl_seconds
        self._data: Optional[List[Dict[str, Any]]] = None
        self._fetched_at: Optional[datetime] = None

    def get(self) -> Optional[List[Dict[str, Any]]]:
        if self._data and self._fetched_at:
            if datetime.now() - self._fetched_at < timedelta(seconds=self.ttl):
                return self._data
        return None

    def set(self, data: List[Dict[str, Any]]) -> None:
        self._data = data
        self._fetched_at = datetime.now()

    def invalidate(self) -> None:
        self._data = None
        self._fetched_at = None


_cache = _MetarCache(ttl_seconds=60)


# ------------------------------------
# Scraping functions
# ------------------------------------
def _format_tm(dt: Optional[datetime] = None) -> str:
    """AMO 사이트가 요구하는 시간 포맷 생성."""
    if dt is None:
        dt = datetime.now()
    return f"{dt.year}.{dt.month:02d}.{dt.day:02d} {dt.hour:02d}:00"


def _classify_airport(icao: str) -> str:
    """공항 유형 분류."""
    if icao in CIVILIAN_AIRPORTS:
        return "civilian"
    if icao in MILITARY_AIRPORTS:
        return "military"
    if icao in AUTO_AIRPORTS:
        return "auto"
    return "unknown"


def _parse_html_response(html: str) -> List[Dict[str, Any]]:
    """AMO 응답 HTML에서 METAR 데이터를 파싱합니다."""
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table", id="contentsTb")
    if not table:
        logger.warning("METAR table (contentsTb) not found in response")
        return []

    results: List[Dict[str, Any]] = []
    rows = table.find_all("tr")

    for row in rows:
        tds = row.find_all("td")
        if len(tds) < 3:
            continue

        icao = tds[0].get_text(strip=True)
        if not icao or not icao.startswith("RK"):
            continue

        # 사이트에서 가져온 이름 (EUC-KR 인코딩 문제 가능)
        site_name = tds[1].get_text(strip=True)
        # 정적 매핑 우선 사용, 없으면 사이트 이름 사용
        name_kr = AIRPORT_NAMES_KR.get(icao, site_name)

        # METAR 원문 (공백 정리)
        raw_metar = " ".join(tds[2].get_text(strip=True).split())

        entry: Dict[str, Any] = {
            "icao": icao,
            "name": name_kr,
            "type": _classify_airport(icao),
            "raw_metar": raw_metar,
        }

        # 주요 필드 파싱
        try:
            parsed = parse_metar_fields(raw_metar)
            entry["parsed"] = parsed
        except Exception as e:
            logger.debug("Failed to parse METAR for %s: %s", icao, e)

        results.append(entry)

    return results


async def fetch_metar_all(tm: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    전체 공항 METAR 데이터를 가져옵니다.

    Args:
        tm: 조회 시간 (예: "2026.02.04 21:00"). None이면 현재 시간.

    Returns:
        공항별 METAR 데이터 리스트.
    """
    if not _HAS_DEPS:
        logger.error("Cannot fetch METAR: missing httpx/bs4")
        return []

    # 캐시 확인 (tm이 기본값일 때만)
    if tm is None:
        cached = _cache.get()
        if cached is not None:
            logger.debug("Returning cached METAR data (%d stations)", len(cached))
            return cached

    request_tm = tm or _format_tm()

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                METAR_LIST_URL,
                data={"tm": request_tm},
                headers=REQUEST_HEADERS,
                timeout=REQUEST_TIMEOUT,
            )
            resp.raise_for_status()

        # EUC-KR 디코딩
        html = resp.content.decode("euc-kr", errors="replace")
        results = _parse_html_response(html)

        # 캐시 저장 (기본 시간 조회만)
        if tm is None and results:
            _cache.set(results)

        logger.info("Fetched METAR for %d stations (tm=%s)", len(results), request_tm)
        return results

    except httpx.HTTPError as e:
        logger.error("HTTP error fetching METAR: %s", e)
        raise
    except Exception as e:
        logger.error("Error fetching METAR: %s", e)
        raise


async def fetch_metar_station(icao: str, tm: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """
    특정 공항의 METAR 데이터를 가져옵니다.

    Args:
        icao: ICAO 공항 코드 (예: "RKSO").
        tm: 조회 시간. None이면 현재 시간.

    Returns:
        해당 공항의 METAR 데이터, 없으면 None.
    """
    icao = icao.upper().strip()

    # 전체 목록에서 찾기 (캐시 활용)
    all_data = await fetch_metar_all(tm)
    for entry in all_data:
        if entry["icao"] == icao:
            return entry

    return None


async def fetch_metar_by_type(
    airport_type: str = "military",
    tm: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    공항 유형별 METAR 데이터를 가져옵니다.

    Args:
        airport_type: "civilian", "military", "auto", "all"
        tm: 조회 시간.

    Returns:
        해당 유형의 공항 METAR 데이터 리스트.
    """
    all_data = await fetch_metar_all(tm)
    if airport_type == "all":
        return all_data
    return [e for e in all_data if e["type"] == airport_type]


# ------------------------------------
# TAF Scraping
# ------------------------------------
_taf_cache = _MetarCache(ttl_seconds=300)  # TAF는 변경 빈도가 낮아 5분 캐시


def _parse_taf_html_response(html: str) -> List[Dict[str, Any]]:
    """AMO TAF 응답 HTML에서 TAF 데이터를 파싱합니다."""
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table")
    if not table:
        logger.warning("TAF table not found in response")
        return []

    results: List[Dict[str, Any]] = []
    rows = table.find_all("tr")

    for row in rows:
        tds = row.find_all("td")
        if len(tds) < 3:
            continue

        # TAF 테이블: [한글이름, ICAO코드, TAF 원문]
        icao = tds[1].get_text(strip=True)
        if not icao or not icao.startswith("RK"):
            continue

        site_name = tds[0].get_text(strip=True)
        name_kr = AIRPORT_NAMES_KR.get(icao, site_name)
        raw_taf = " ".join(tds[2].get_text(strip=True).split())

        entry: Dict[str, Any] = {
            "icao": icao,
            "name": name_kr,
            "type": _classify_airport(icao),
            "raw_taf": raw_taf,
        }
        results.append(entry)

    return results


async def fetch_taf_all() -> List[Dict[str, Any]]:
    """전체 공항 TAF 데이터를 가져옵니다."""
    if not _HAS_DEPS:
        logger.error("Cannot fetch TAF: missing httpx/bs4")
        return []

    cached = _taf_cache.get()
    if cached is not None:
        logger.debug("Returning cached TAF data (%d stations)", len(cached))
        return cached

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                TAF_LIST_URL,
                data={"stnCd": ""},
                headers={
                    **REQUEST_HEADERS,
                    "Referer": f"{AMO_BASE_URL}/forecast/taf.do",
                },
                timeout=REQUEST_TIMEOUT,
            )
            resp.raise_for_status()

        html = resp.content.decode("euc-kr", errors="replace")
        results = _parse_taf_html_response(html)

        if results:
            _taf_cache.set(results)

        logger.info("Fetched TAF for %d stations", len(results))
        return results

    except Exception as e:
        logger.error("Error fetching TAF: %s", e)
        raise


# ------------------------------------
# KMA 형식 변환 (aqup-map 통합용)
# ------------------------------------
def _obs_time_to_iso(obs_time_str: str) -> str:
    """METAR 관측시간(DDHHMMz)을 ISO 형식으로 변환."""
    if not obs_time_str or len(obs_time_str) < 7:
        return ""
    try:
        now = datetime.utcnow()
        day = int(obs_time_str[:2])
        hour = int(obs_time_str[2:4])
        minute = int(obs_time_str[4:6])
        dt = now.replace(day=day, hour=hour, minute=minute, second=0, microsecond=0)
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    except (ValueError, IndexError):
        return ""


def convert_metar_to_kma_format(entry: Dict[str, Any]) -> Dict[str, Any]:
    """AMO METAR 데이터를 KMA API 응답 형식으로 변환합니다."""
    parsed = entry.get("parsed", {})
    wind = parsed.get("wind", {})

    # 시정 변환 (SM → m)
    visibility = ""
    if "visibility_m" in parsed:
        visibility = str(parsed["visibility_m"])
    elif "visibility_sm" in parsed:
        visibility = str(int(parsed["visibility_sm"] * 1609.34))

    # QNH 변환 (inHg → hPa)
    qnh = ""
    if "qnh_hpa" in parsed:
        qnh = str(parsed["qnh_hpa"])
    elif "altimeter_inhg" in parsed:
        qnh = str(round(parsed["altimeter_inhg"] * 33.8639))

    # 구름 변환
    clouds = []
    for c in parsed.get("clouds", []):
        clouds.append({
            "amount": c.get("cover", ""),
            "base_ft": str(c["base_ft"]) if "base_ft" in c else "",
        })

    wind_dir = ""
    if "direction" in wind:
        wind_dir = "VRB" if wind["direction"] == "VRB" else str(wind["direction"])

    return {
        "icao": entry["icao"],
        "name": entry["name"],
        "time": _obs_time_to_iso(parsed.get("obs_time", "")),
        "cavok": False,
        "temperature": str(parsed["temperature_c"]) if "temperature_c" in parsed else "",
        "dewpoint": str(parsed["dewpoint_c"]) if "dewpoint_c" in parsed else "",
        "qnh": qnh,
        "wind_dir": wind_dir,
        "wind_speed": str(wind.get("speed_kt", "")) if wind else "",
        "wind_gust": str(wind["gust_kt"]) if wind.get("gust_kt") else "",
        "visibility": visibility,
        "visibility_uom": "m",
        "clouds": clouds,
        "raw": entry.get("raw_metar", ""),
        "source": "AMO",
    }


def convert_taf_to_kma_format(entry: Dict[str, Any]) -> Dict[str, Any]:
    """AMO TAF 데이터를 KMA API 응답 형식으로 변환합니다."""
    raw = entry.get("raw_taf", "")

    # 발표시간 추출
    issue_time = ""
    m = re.search(r"TAF\s+(?:AMD\s+)?RK[A-Z]{2}\s+(\d{6})Z", raw)
    if m:
        issue_time = _obs_time_to_iso(m.group(1) + "Z")

    # 유효기간 추출 (DDHH/DDHH)
    valid_from = ""
    valid_to = ""
    m = re.search(r"(\d{4})/(\d{4})\s", raw)
    if m:
        try:
            now = datetime.utcnow()
            vf_day, vf_hour = int(m.group(1)[:2]), int(m.group(1)[2:])
            vt_day, vt_hour = int(m.group(2)[:2]), int(m.group(2)[2:])
            vf_dt = now.replace(day=vf_day, hour=vf_hour, minute=0, second=0)
            vt_dt = now.replace(day=vt_day, hour=vt_hour, minute=0, second=0)
            if vt_dt < vf_dt:
                vt_dt = vt_dt.replace(month=vt_dt.month + 1 if vt_dt.month < 12 else 1)
            valid_from = vf_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
            valid_to = vt_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        except (ValueError, IndexError):
            pass

    return {
        "icao": entry["icao"],
        "name": entry["name"],
        "time": issue_time,
        "valid_from": valid_from,
        "valid_to": valid_to,
        "forecasts": [],  # 프론트엔드는 raw를 직접 표시하므로 상세 파싱 생략
        "raw": raw,
        "source": "AMO",
    }


async def get_military_metar_kma_format() -> List[Dict[str, Any]]:
    """군공항 METAR를 KMA API 형식으로 반환합니다."""
    all_data = await fetch_metar_all()
    military = [e for e in all_data if e["type"] in ("military", "auto")]
    return [convert_metar_to_kma_format(e) for e in military]


async def get_military_taf_kma_format() -> List[Dict[str, Any]]:
    """군공항 TAF를 KMA API 형식으로 반환합니다."""
    all_data = await fetch_taf_all()
    military = [e for e in all_data if e["type"] in ("military", "auto")]
    return [convert_taf_to_kma_format(e) for e in military]


async def get_all_metar_kma_format() -> List[Dict[str, Any]]:
    """모든 공항(민간+군+자동) METAR를 KMA API 형식으로 반환합니다."""
    all_data = await fetch_metar_all()
    return [convert_metar_to_kma_format(e) for e in all_data]


async def get_all_taf_kma_format() -> List[Dict[str, Any]]:
    """모든 공항(민간+군+자동) TAF를 KMA API 형식으로 반환합니다."""
    all_data = await fetch_taf_all()
    return [convert_taf_to_kma_format(e) for e in all_data]
