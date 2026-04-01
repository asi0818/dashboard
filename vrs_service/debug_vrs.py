import httpx
import asyncio
from fastapi.testclient import TestClient
from fastapi import FastAPI
from vrs_service.routes import router

# Setup minimal app for testing
app = FastAPI()
app.include_router(router, prefix="/api/vrs")
client = TestClient(app)

async def check_vrs_direct():
    """Check if VRS is running locally."""
    url = "http://127.0.0.1/VirtualRadar/AircraftList.json"
    print(f"[Debug] Checking VRS direct connection: {url}")
    try:
        async with httpx.AsyncClient(timeout=2.0) as ac:
            resp = await ac.get(url, params={"fNBnd": 38, "fSBnd": 37, "fWBnd": 126, "fEBnd": 128})
            print(f"[Debug] VRS Status Code: {resp.status_code}")
            if resp.status_code == 200:
                data = resp.json()
                ac_count = len(data.get("acList", []) or [])
                print(f"[Debug] VRS Direct Success. Total Aircraft in DB: {data.get('totalAc')}, In view: {ac_count}")
                return True
            else:
                print(f"[Debug] VRS returned error: {resp.text}")
                return False
    except Exception as e:
        print(f"[Debug] VRS Connection Failed: {e}")
        print("  -> Is Virtual Radar Server running? Is the port correct (80)?")
        return False

def check_api_endpoint():
    """Check our wrapper API."""
    print("\n[Debug] Testing AQup /api/vrs/aircraft.geojson Endpoint...")
    
    # Mock parameters for Korea region
    params = {
        "west": 126.0,
        "south": 33.0,
        "east": 130.0,
        "north": 39.0
    }
    
    try:
        # Note: TestClient runs synchronous, but our route is async. 
        # FastAPI TestClient handles async routes seamlessly.
        resp = client.get("/api/vrs/aircraft.geojson", params=params)
        print(f"[Debug] API Status Code: {resp.status_code}")
        
        if resp.status_code == 200:
            data = resp.json()
            print(f"[Debug] API Response Type: {data.get('type')}")
            features = data.get('features', [])
            print(f"[Debug] Features (Aircraft) Count: {len(features)}")
            
            if features:
                print(f"[Debug] Sample Aircraft 1: {features[0]['properties'].get('callsign')} (Alt: {features[0]['properties'].get('alt_ft')}ft)")
            else:
                print("[Debug] No aircraft in range (or VRS returned empty list).")
        else:
            print(f"[Debug] API Failed: {resp.text}")
            
    except Exception as e:
        print(f"[Debug] API Test Failed: {e}")

if __name__ == "__main__":
    # check_vrs_direct is async, so we run it properly
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        vrs_up = loop.run_until_complete(check_vrs_direct())
    except Exception as e:
        print(f"Async Error: {e}")
        vrs_up = False
        
    if vrs_up:
        check_api_endpoint()
    else:
        print("\n[Skip] Skipping API test because VRS is not accessible.")
