from fastapi import APIRouter, Query, HTTPException
import httpx

router = APIRouter()

# VRS Configuration - SSH reverse tunnel (local VRS:80 -> server:18080)
VRS_BASE = "http://127.0.0.1:18080"
VRS_AIRCRAFTLIST = f"{VRS_BASE}/VirtualRadar/AircraftList.json"

@router.get("/aircraft.geojson")
async def vrs_aircraft_geojson(
    west: float = Query(..., description="West bound (min lon)"),
    south: float = Query(..., description="South bound (min lat)"),
    east: float = Query(..., description="East bound (max lon)"),
    north: float = Query(..., description="North bound (max lat)"),
    feed: int | None = Query(None, description="Optional Feed ID"),
):
    """
    Proxies request to local VRS and converts response to GeoJSON.
    """
    # map bounds to VRS params
    # fNBnd, fSBnd, fWBnd, fEBnd
    params = {
        "fWBnd": west,
        "fSBnd": south,
        "fEBnd": east,
        "fNBnd": north,
    }
    if feed is not None:
        params["feed"] = feed

    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(VRS_AIRCRAFTLIST, params=params)
            resp.raise_for_status()
            data = resp.json()
    except Exception as e:
        print(f"[VRS] Error fetching data: {e}")
        # Return empty collection on error to prevent frontend crash
        return {
            "type": "FeatureCollection",
            "features": [],
            "error": str(e)
        }

    features = []
    ac_list = data.get("acList", []) or []
    
    for ac in ac_list:
        lat = ac.get("Lat")
        lon = ac.get("Long")
        
        # Skip aircraft with no position
        if lat is None or lon is None:
            continue
            
        features.append({
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [lon, lat] # GeoJSON is [lon, lat]
            },
            "properties": {
                "id": ac.get("Id"),
                "icao": ac.get("Icao"),
                "callsign": ac.get("Call"),
                "reg": ac.get("Reg"),
                "alt_ft": ac.get("Alt"),
                "galt_ft": ac.get("GAlt"),
                "spd_kts": ac.get("Spd"),
                "trak_deg": ac.get("Trak"),
                "squawk": ac.get("Sqk"),
                "type": ac.get("Type"),
                "model": ac.get("Mdl"),
                "operator": ac.get("Op"),
                "country": ac.get("Cou")
            }
        })

    return {
        "type": "FeatureCollection",
        "features": features,
        "vrs_lastDv": data.get("lastDv"),
        "vrs_totalAc": data.get("totalAc")
    }
