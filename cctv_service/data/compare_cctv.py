# -*- coding: utf-8 -*-
"""기상용 CCTV 목록과 OpenDataCCTV.xlsx를 비교하여 매칭 결과를 CSV로 출력"""
import csv
import re
import openpyxl

# ── 1. 기상용 CCTV 목록 로드 ──
weather_cctvs = []
with open("기상용_CCTV_목록.csv", encoding="utf-8-sig") as f:
    reader = csv.DictReader(f)
    for row in reader:
        weather_cctvs.append({
            "노선": row["노선"].strip(),
            "CCTV_ID": row["CCTV_ID"].strip(),
            "CCTV_명": row["CCTV_명"].strip(),
        })

print(f"기상용 CCTV: {len(weather_cctvs)}개")

# ── 2. OpenDataCCTV 로드 (고속도로만) ──
wb = openpyxl.load_workbook("OpenDataCCTV.xlsx")
ws = wb["sheet2"]

highway_cctvs = []  # 국가교통정보센터(고속도로) entries
for row in ws.iter_rows(min_row=2, max_col=6, values_only=True):
    cctvid = str(row[1] or "").strip()
    cctvname = str(row[2] or "").strip()
    center = str(row[3] or "").strip()
    x = str(row[4] or "").strip()
    y = str(row[5] or "").strip()

    if center != "국가교통정보센터(고속도로)":
        continue

    # Parse [노선][방향]이름 or [노선]이름
    route = ""
    name = cctvname
    brackets = re.findall(r"\[([^\]]+)\]", cctvname)
    if brackets:
        route = brackets[0]  # first bracket = route
        # Remove all [xxx] from name
        name = re.sub(r"\[[^\]]+\]", "", cctvname).strip()

    highway_cctvs.append({
        "CCTVID": cctvid,
        "CCTVNAME_원본": cctvname,
        "노선_parsed": route,
        "이름_parsed": name,
        "CENTERNAME": center,
        "X": x,
        "Y": y,
    })

wb.close()
print(f"OpenData 고속도로 CCTV: {len(highway_cctvs)}개")

# ── 3. 노선 매핑 테이블 ──
# 기상용 "경부고속도로" ↔ OpenData "[경부선]"
ROUTE_MAP = {
    "경부고속도로": "경부선",
    "서해안고속도로": "서해안선",
    "영동고속도로": "영동선",
    "중부고속도로": "중부선",
    "중부내륙고속도로": "중부내륙선",
    "중앙고속도로": "중앙선",
    "통영대전고속도로": "통영대전선",
    "호남고속도로": "호남선",
    "서울도시고속도로": "서울도시",
    "제2경인고속도로": "제2경인선",
    "인천공항고속도로": "인천공항선",
    "남해고속도로": "남해선",
    "호남고속도로지선": "호남지선",
    "경인고속도로": "경인선",
    "제2중부고속도로": "제2중부선",
    "수도권제1순환고속도로": "수도권제1순환선",
    "서울외곽순환고속도로": "수도권제1순환선",
    "울산고속도로": "울산선",
    "동해고속도로": "동해선",
    "세종포천고속도로": "세종포천선",
    "서천공주고속도로": "서천공주선",
    "평택제천고속도로": "평택제천선",
    "당진영덕고속도로": "당진영덕선",
    "익산장수고속도로": "익산장수선",
    "대전남부순환고속도로": "대전남부순환선",
    "광주대구고속도로": "광주대구선",
    "함양울산고속도로": "함양울산선",
    "상주영천고속도로": "상주영천선",
    "평택파주고속도로": "평택파주선",
    "제2영동고속도로": "제2영동선",
    "새만금포항고속도로": "새만금포항선",
    "광주원주고속도로": "광주원주선",
}

# Build reverse map too: "경부선" → "경부고속도로"
ROUTE_MAP_REV = {v: k for k, v in ROUTE_MAP.items()}

# Collect unique routes from OpenData to identify missing mappings
opendata_routes = set(h["노선_parsed"] for h in highway_cctvs)
weather_routes = set(w["노선"] for w in weather_cctvs)
print(f"\nOpenData 고유 노선 수: {len(opendata_routes)}")
print(f"기상용 고유 노선 수: {len(weather_routes)}")

# Check for unmapped weather routes
unmapped = []
for wr in weather_routes:
    if wr not in ROUTE_MAP:
        unmapped.append(wr)
if unmapped:
    print(f"\n⚠ 매핑되지 않은 기상용 노선: {unmapped}")

# ── 4. 이름 기반 인덱스 구축 ──
# Build name → list of highway CCTVs index
from collections import defaultdict

name_index = defaultdict(list)
for h in highway_cctvs:
    # Index by exact parsed name
    name_index[h["이름_parsed"]].append(h)

# ── 5. 매칭 수행 ──
results = []
matched_count = 0
route_matched_count = 0
name_only_count = 0
no_match_count = 0

for w in weather_cctvs:
    w_name = w["CCTV_명"]
    w_route = w["노선"]
    w_route_mapped = ROUTE_MAP.get(w_route, "")

    candidates = name_index.get(w_name, [])

    if not candidates:
        # Try partial match: weather name is substring of opendata name or vice versa
        partial_candidates = []
        for h in highway_cctvs:
            h_name = h["이름_parsed"]
            if w_name and h_name and (w_name in h_name or h_name in w_name):
                partial_candidates.append(h)

        if partial_candidates:
            # Pick best: prefer route match
            best = None
            for pc in partial_candidates:
                if w_route_mapped and w_route_mapped in pc["노선_parsed"]:
                    best = pc
                    break
            if not best:
                best = partial_candidates[0]

            results.append({
                "매칭결과": "부분일치",
                "기상용_노선": w_route,
                "기상용_CCTV_ID": w["CCTV_ID"],
                "기상용_CCTV_명": w_name,
                "OpenData_CCTVID": best["CCTVID"],
                "OpenData_CCTVNAME": best["CCTVNAME_원본"],
                "OpenData_노선": best["노선_parsed"],
                "노선일치": "O" if (w_route_mapped and w_route_mapped in best["노선_parsed"]) else "X",
                "X좌표": best["X"],
                "Y좌표": best["Y"],
            })
            name_only_count += 1
        else:
            results.append({
                "매칭결과": "미매칭",
                "기상용_노선": w_route,
                "기상용_CCTV_ID": w["CCTV_ID"],
                "기상용_CCTV_명": w_name,
                "OpenData_CCTVID": "",
                "OpenData_CCTVNAME": "",
                "OpenData_노선": "",
                "노선일치": "",
                "X좌표": "",
                "Y좌표": "",
            })
            no_match_count += 1
        continue

    # Exact name match found - try to find route match
    route_match = None
    for c in candidates:
        if w_route_mapped and w_route_mapped in c["노선_parsed"]:
            route_match = c
            break

    if route_match:
        results.append({
            "매칭결과": "완전일치",
            "기상용_노선": w_route,
            "기상용_CCTV_ID": w["CCTV_ID"],
            "기상용_CCTV_명": w_name,
            "OpenData_CCTVID": route_match["CCTVID"],
            "OpenData_CCTVNAME": route_match["CCTVNAME_원본"],
            "OpenData_노선": route_match["노선_parsed"],
            "노선일치": "O",
            "X좌표": route_match["X"],
            "Y좌표": route_match["Y"],
        })
        route_matched_count += 1
    else:
        # Name matches but route doesn't
        best = candidates[0]
        results.append({
            "매칭결과": "이름일치(노선불일치)",
            "기상용_노선": w_route,
            "기상용_CCTV_ID": w["CCTV_ID"],
            "기상용_CCTV_명": w_name,
            "OpenData_CCTVID": best["CCTVID"],
            "OpenData_CCTVNAME": best["CCTVNAME_원본"],
            "OpenData_노선": best["노선_parsed"],
            "노선일치": "X",
            "X좌표": best["X"],
            "Y좌표": best["Y"],
        })
        name_only_count += 1

    matched_count += 1

# ── 6. 결과 CSV 저장 ──
output_file = "기상용_CCTV_매칭결과.csv"
fieldnames = [
    "매칭결과", "기상용_노선", "기상용_CCTV_ID", "기상용_CCTV_명",
    "OpenData_CCTVID", "OpenData_CCTVNAME", "OpenData_노선", "노선일치",
    "X좌표", "Y좌표",
]

with open(output_file, "w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    # Sort: 완전일치 first, then 이름일치, then 부분일치, then 미매칭
    order = {"완전일치": 0, "이름일치(노선불일치)": 1, "부분일치": 2, "미매칭": 3}
    results.sort(key=lambda r: (order.get(r["매칭결과"], 9), r["기상용_노선"], r["기상용_CCTV_명"]))
    writer.writerows(results)

# ── 7. Summary ──
summary = f"""
{'='*60}
  기상용 CCTV ↔ OpenDataCCTV 매칭 결과 요약
{'='*60}
  기상용 CCTV 총 수:     {len(weather_cctvs):>6}개
  OpenData 고속도로 CCTV: {len(highway_cctvs):>6}개

  완전일치 (이름+노선):   {route_matched_count:>6}개
  이름일치/부분일치:       {name_only_count:>6}개
  미매칭:                 {no_match_count:>6}개
{'='*60}
  결과 파일: {output_file}
{'='*60}
"""
print(summary)

# Also save summary
with open("기상용_CCTV_매칭결과_요약.txt", "w", encoding="utf-8") as f:
    f.write(summary)

    # Details of unmatched
    f.write("\n\n=== 미매칭 목록 ===\n")
    for r in results:
        if r["매칭결과"] == "미매칭":
            f.write(f"  {r['기상용_노선']} / {r['기상용_CCTV_명']} (ID: {r['기상용_CCTV_ID']})\n")

    f.write("\n\n=== 이름일치(노선불일치) 목록 ===\n")
    for r in results:
        if r["매칭결과"] == "이름일치(노선불일치)":
            f.write(f"  기상용: {r['기상용_노선']} / {r['기상용_CCTV_명']}\n")
            f.write(f"  OpenData: {r['OpenData_노선']} / {r['OpenData_CCTVNAME']}\n\n")

    f.write("\n=== 부분일치 목록 ===\n")
    for r in results:
        if r["매칭결과"] == "부분일치":
            f.write(f"  기상용: {r['기상용_노선']} / {r['기상용_CCTV_명']}\n")
            f.write(f"  OpenData: {r['OpenData_노선']} / {r['OpenData_CCTVNAME']}\n\n")
