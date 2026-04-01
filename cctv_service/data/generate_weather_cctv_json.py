# -*- coding: utf-8 -*-
"""기상용 CCTV 매칭결과 CSV + OpenDataCCTV.xlsx 좌표를 합쳐서 weather_cctv_ids.json 생성"""
import csv
import json
import openpyxl

# 1. OpenDataCCTV에서 좌표 로드
wb = openpyxl.load_workbook("OpenDataCCTV.xlsx")
ws = wb["sheet2"]
opendata = {}
for row in ws.iter_rows(min_row=2, max_col=6, values_only=True):
    cctvid = str(row[1] or "").strip()
    if cctvid:
        opendata[cctvid] = {
            "name": str(row[2] or "").strip(),
            "center": str(row[3] or "").strip(),
            "x": str(row[4] or "").strip(),
            "y": str(row[5] or "").strip(),
        }
wb.close()
print(f"OpenData loaded: {len(opendata)} CCTVs")

# 2. 매칭결과 CSV 로드
weather_cctvs = []
with open("기상용_CCTV_매칭결과.csv", encoding="utf-8-sig") as f:
    reader = csv.DictReader(f)
    for row in reader:
        cctvid = row.get("OpenData_CCTVID", "").strip()
        if not cctvid:
            continue
        od = opendata.get(cctvid, {})
        x = row.get("X좌표", "").strip() or od.get("x", "")
        y = row.get("Y좌표", "").strip() or od.get("y", "")
        if not x or not y:
            print(f"  SKIP (no coords): {cctvid} / {row.get('기상용_CCTV_명','')}")
            continue
        weather_cctvs.append({
            "cctvId": cctvid,
            "weatherName": row.get("기상용_CCTV_명", "").strip(),
            "weatherRoute": row.get("기상용_노선", "").strip(),
            "openDataName": od.get("name", ""),
            "center": od.get("center", ""),
            "x": float(x),
            "y": float(y),
        })

print(f"Weather CCTVs with coords: {len(weather_cctvs)}")

# 3. JSON 출력
output = {
    "count": len(weather_cctvs),
    "cctvIds": list(set(w["cctvId"] for w in weather_cctvs)),
    "cctvs": weather_cctvs,
}

output_path = "weather_cctv_ids.json"
with open(output_path, "w", encoding="utf-8") as f:
    json.dump(output, f, ensure_ascii=False, indent=2)

print(f"Output: {output_path} ({len(weather_cctvs)} entries)")
