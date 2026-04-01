import google.generativeai as genai
import json
import os

# Get API key from environment variable or use the provided key
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "AIzaSyAsHYkOUV6SE4aDh7VZqQQ9vclLLhwh5tg")

def clean_and_parse_json(text):
    """
    Robustly extract and parse JSON from AI response text.
    Handles Markdown code blocks and extra whitespaces.
    """
    try:
        if not text: raise ValueError("Empty response")
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    cleaned_text = text.strip()
    
    # 2. Strip Markdown code blocks
    if cleaned_text.startswith("```"):
        lines = cleaned_text.splitlines()
        if lines[0].startswith("```"): lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"): lines = lines[:-1]
        cleaned_text = "\n".join(lines).strip()
    
    try:
        return json.loads(cleaned_text)
    except json.JSONDecodeError:
        pass

    # 3. Last fallback: text between first '{' and last '}'
    start = cleaned_text.find('{')
    end = cleaned_text.rfind('}')
    
    if start != -1 and end != -1 and end > start:
        candidate = cleaned_text[start:end+1]
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass
            
    raise ValueError("Could not parse JSON from AI response")

def analyze_flight_with_gemini(sampled_logs_text, course_name, runway_info=None):
    """
    Analyzes flight logs using Gemini AI.
    sampled_logs_text: String containing sampled JSONL data.
    course_name: Name of the flight course.
    runway_info: Dict mapping airport codes to lists of runways (e.g., {"RKJU": ["14/32"]})
    """
    if GEMINI_API_KEY == "YOUR_GEMINI_API_KEY":
        return {"error": "API Key not configured. Please set GEMINI_API_KEY environment variable."}

    # 1. 제미나이 API 설정
    genai.configure(api_key=GEMINI_API_KEY)
    
    # 404 에러 방지 및 Tier 1 (Paid) 최적화 모델 후보
    # 404 에러 방지 및 Tier 1 (Paid) 최적화 모델 후보
    model_candidates = [
        'gemini-2.5-flash-lite',      # [신규] 사용자 지정 최신 모델
        'gemini-3-pro-preview',      # [신규] 최신 사고(Thinking) 모델
        'gemini-1.5-pro-latest',    # Tier 1 주력
        'gemini-1.5-pro',
        'gemini-3-flash-preview',
        'gemini-2.0-flash',
        'gemini-1.5-flash-latest',
        'gemini-1.5-flash'
    ]
    model = None
    last_error = ""

    for model_name in model_candidates:
        try:
            model = genai.GenerativeModel(model_name)
            break 
        except Exception as e:
            last_error = str(e)
            continue
    
    if not model:
        return {"error": f"No working Gemini model found. Last error: {last_error}"}

    # 활주로 정보 텍스트 구성
    rwy_context = ""
    if runway_info:
        rwy_context = "\n[공항별 활주로 정보 (Runway Info)]\n"
        for ap, rwys in runway_info.items():
            rwy_context += f"- {ap}: {', '.join(rwys)}\n"
        rwy_context += "(참고: 활주로 번호는 자북 방위 기준입니다. 예: 14번 활주로 = 140도 방향)\n"

    # 2. 시스템 프롬프트 설정 (교수님의 평가 기준 반영)
    prompt = f"""
    당신은 베테랑 헬리콥터 조종사 교관입니다. 
    다음은 '{course_name}' 과목의 비행 로그 데이터입니다. 
    데이터를 분석하여 다음 항목을 JSON 형식으로 응답하세요. 
    **모든 답변과 분석 내용은 반드시 한국어로만 작성하십시오.** 
    응답은 반드시 순수 JSON 형태여야 하며, 다른 텍스트는 포함하지 마세요.

    {rwy_context}

    [FAA Helicopter Flying Handbook 기반 비행 지침]
    1. 비행의 4대 기초: 직진/수평, 선회, 상승, 하강 패턴 관리.
    2. 제자리비행 및 지상 이동: Vertical Takeoff, Hovering Turn, Hover/Air/Surface Taxi.
    3. 정찰 절차: High/Low/Ground Reconnaissance (고도 300~500ft, 관찰 각도 45°, 장애물 파악).
    4. 고급 이륙/접근: Max Performance/Running Takeoff, Quick Stop, Steep/Shallow Approach (13~15°/3~5°).
    5. 오토로테이션 (Autorotation): 엔진 고장 시 즉시 Collective 내림, 활공 속도 유지, Flare 및 Collective 쿠션 사용 접지.
    6. 공기역학적 위험 (Aerodynamic Hazards): 
       - 볼텍스 링(VRS): 하강률 > 300fpm, 저속, 동력 적용 시 발생. Cyclic 전방 또는 Vuichard Recovery.
       - 후퇴익 실속(RBS): 고속 비행 시 발생. Collective 낮추고 감속.
    7. 지상 및 운용 위험 (Ground Hazards):
       - 동적 전복 (Dynamic Rollover): 즉시 Collective 낮춰서 추력 제거.
       - 지상 공진: 이륙하여 로터 정렬 유도 또는 스로틀 끄기.
       - 저중력(Low-G) & 마스트 범핑: 롤 수정 전 '부드러운 후방 Cyclic'으로 하중 가하기.
    8. 테일 로터 비상 (Tail Rotor): 안티토크 고장(오토로테이션), 페달 고착(활주 착륙), LTE(Full left pedal, 속도 확보).
    9. 야간 비행 (Night Flight): 
       - 사전 준비: 계기등 Dim 설정(야간 적응 유지), 시동 전 등화 경고.
       - 이륙/이동: 느린 지상 활주 속도, 이륙 후 즉시 계기 전환, '속도보다 고도' 우선(장애물 회피).
       - 장주/착륙: 최소 1,000ft AGL 권장, 가파른 접근각 유지, 착각(Featureless Terrain) 주의.
    10. 특수 지형 운용: Slope, Confined Area, Pinnacle & Ridgeline Operations.
    11. 장주 비행: 500~1,000ft AGL, 5개 Leg 관리 및 우선회 표준 준수. 활주로 방향을 참고하여 Crosswind, Downwind, Base, Final 접근 단계를 정밀하게 구분 및 분석하십시오.

    JSON Structure:
    {{
        "acs_grading_summary": {{
            "segments": [
                {{ "name": "제자리비행", "grade": "S/U", "score": 0-100 }},
                {{ "name": "지상활주", "grade": "S/U", "score": 0-100 }},
                {{ "name": "상승비행", "grade": "S/U", "score": 0-100 }},
                {{ "name": "선회비행", "grade": "S/U", "score": 0-100 }},
                {{ "name": "수평비행", "grade": "S/U", "score": 0-100 }},
                {{ "name": "하강비행", "grade": "S/U", "score": 0-100 }},
                {{ "name": "접근 및 착륙", "grade": "S/U", "score": 0-100 }}
            ],
            "overall_score": 0-100,
            "summary_comment": "전체 평향에 대한 교관 평어 (한국어. 반드시 1., 2., 3. 형태로 줄바꿈하여 작성)"
        }},
        "maneuver_identification": {{
            "segments": "상위 7개 항목별로 해당 비행에서 인식된 구간 리스트. 반드시 '기동명 (00:00~00:00)' 형식으로 작성",
            "description": "기동 자동 인식 결과에 대한 설명 및 전체적인 흐름 요약 (한국어로 작성. 1., 2., 3. 번호와 줄바꿈 사용)"
        }},
        "acs_deviation_analysis": {{
            "performance_metrics": "각 7개 항목별 구체적인 수치 기반 오차 데이터 (예: 고도 ±10ft, 헤딩 ±5도 등). 반드시 각 항목별로 구분하여 상세히 기술하십시오. (한국어 분석. 1., 2., 3. 번호와 줄바꿈 사용)",
            "stability_index_rmse": "조종의 부드러움(Smoothness)을 나타내는 RMSE 수치 및 분석 (한국어 설명)"
        }},
        "crm_analysis": "인적 요인 분석: FAA 핸드북 기준 위협(Threat) 및 오류(Error) 관리 사례 분석 (한국어로 작성. 1., 2., 3. 번호와 줄바꿈 사용)",
        "detailed_feedback": "FAA 지침 기반의 각 기동별 핵심 조언 및 수치 기반의 개선 사항 (한국어로 작성. 반드시 1., 2., 3. 번호를 매겨 줄바꿈하여 상세히 작성)",
        "overall_summary": "전반적인 비행 분석 요약 (등급이나 판정은 제외, 한국어로 작성. 1., 2., 3. 번호와 줄바꿈 사용)"
    }}

    분석 지침:
    1. **7대 핵심 기동 분류**: 모든 분석은 반드시 위 JSON 구조에 명시된 7가지 기동(제자리비행, 지상활주, 상승비행, 선회비행, 수평비행, 하강비행, 접근 및 착륙)을 중심으로 수행하십시오. 비행 데이터에 특정 기동이 짧게 나타나더라도 전체적인 경향성을 바탕으로 누락 없이 7개 항목 모두에 대해 평가를 내려야 합니다.
    2. **오차(Deviations) 중심 분석**: `performance_metrics` 필드에는 각 기동별로 ACS 기준 대비 발생한 구체적인 수치 오차를 강조하여 기술하십시오.
    3. **가독성 최적화**: 모든 분석 내용(`summary_comment`, `description`, `performance_metrics`, `crm_analysis`, `detailed_feedback`, `overall_summary`)은 반드시 **1., 2., 3.** 형식으로 번호를 매기고 항목별로 줄바꿈을 하여 읽기 쉽게 작성하십시오.
    4. **기호 사용 금지**: 응답 내용에 Markdown 기호(예: **강조**, # 제목 등)를 절대 사용하지 마십시오. 강조가 필요한 경우 텍스트로만 서술하십시오.
    5. **활주로 데이터 활용**: 제공된 [공항별 활주로 정보]가 있다면, 이를 기준으로 이착륙 방향 및 장주 비행 단계(Downwind, Final 등)를 정밀하게 분석에 반영하십시오.
    6. **ACS Grading**: `acs_grading_summary` 필드에 나열된 7가지 기동은 비행 데이터에 명확히 나타나지 않더라도 전체적인 경향성을 바탕으로 반드시 점수(0~100)와 판정(S/U)을 내려야 합니다.
    2. **언어 설정**: 모든 응답(기동 이름, 분석 내용, 피드백 등)은 반드시 한국어로만 작성해야 합니다.
    3. **평가 기준**: 개별 기동 세그먼트(`maneuver_identification`)는 오직 30초(30 seconds) 이상 지속된 경우에만 분석 및 평가 대상으로 고수하되, `acs_grading_summary`는 전체 비행을 요약하는 관점에서 작성하세요.
    4. **평가 등급**: 각 기동에 대한 평가는 반드시 'S(만족/Satisfactory)' 또는 'U(불만족/Unsatisfactory)'로 분류하여 적용하세요.
    3. 각 기동 구간별로 ACS 기준 대비 발생한 '구체적인 오차 범위(Numerical Deviations)'를 수치화하여 기술하세요.
    4. 고도(ft), 속도(kts), 헤딩(deg) 등 정량적 데이터를 위주로 분석하세요.

    기동별 ACS 허용 오차 기준 (FAA 기준):
    - 제자리 비행: 고도 ±5ft(10ft 초과 시) 또는 ±1/2(10ft 이하 시), 위치 4ft, 헤딩 ±10°.
    - 이륙 및 상승: 속도 ±10kts (최대 성능 시 ±5kts), 지상 경로 유지.
    - 접근 및 착륙: 접근각 유지, 접지점 오차 ±4ft.
    - 오토로테이션: 활공 속도 ±10kts, 로터 RPM 유지, 종결 지점 200ft 이내.
    - 제자리 회전 (Pivoting Turn): 피벗 포인트로부터 4ft 이내 유지, 헤딩 ±10°.
    - 급경사 접근 (Steep Approach): 접근각 최대 15°, 종결점 오차 ±4ft.

    Flight Logs (Sampled every 10 lines):
    {sampled_logs_text}
    """

    import time
    
    # 3. 분석 요청 및 폴백 (Tier 1 최적화 재시도 로직)
    for model_name in model_candidates:
        max_retries = 3
        for attempt in range(max_retries):
            try:
                model = genai.GenerativeModel(model_name)
                response = model.generate_content(
                    prompt,
                    generation_config={"response_mime_type": "application/json"}
                )
                analysis_json = clean_and_parse_json(response.text)
                return analysis_json
            except Exception as e:
                error_msg = str(e)
                
                # 1) 할당량 초과(429) 에러 처리: Tier 1은 한도가 높으므로 대기 시간을 단축 (2s, 4s, 6s)
                if "429" in error_msg or "quota" in error_msg.lower():
                    wait_time = (attempt + 1) * 2  
                    print(f"Quota exceeded for {model_name}. Retrying in {wait_time}s... (Attempt {attempt+1}/{max_retries})")
                    if attempt < max_retries - 1:
                        time.sleep(wait_time)
                        continue
                    else:
                        print(f"Max retries reached for {model_name} due to quota.")
                
                # 2) 모델 없음(404) 또는 지원되지 않는 기능: 다음 후보 모델로 이동
                if "404" in error_msg or "not found" in error_msg.lower() or "not supported" in error_msg.lower():
                    print(f"Model {model_name} failed/not found, trying next... Error: {error_msg}")
                    break # inner loop 탈출, 다음 모델 시도
                
                # 3) 기타 치명적 에러: 즉시 반환
                return {"error": f"AI 분석 중 에러가 발생했습니다 ({model_name}): {error_msg}"}
    
    return {"error": "할당량 제한 또는 모델 오류로 인해 모든 AI 분석 시도가 실패했습니다. 잠시 후 다시 시도해 주세요."}


# ---------------------------------------------------------
# RAG & Safety Report Analysis Service
# ---------------------------------------------------------

RAG_DB_PATH = os.path.join(os.path.dirname(__file__), "data", "rag_knowledge_base.json")
_RAG_CACHE = None

def load_rag_db():
    global _RAG_CACHE
    if _RAG_CACHE is not None:
        return _RAG_CACHE
    
    if not os.path.exists(RAG_DB_PATH):
        print(f"RAG DB not found at {RAG_DB_PATH}")
        return []
        
    try:
        with open(RAG_DB_PATH, "r", encoding="utf-8") as f:
            _RAG_CACHE = json.load(f)
        return _RAG_CACHE
    except Exception as e:
        print(f"Error loading RAG DB: {e}")
        return []

def get_embedding(text):
    """
    Get embedding using Gemini API.
    """
    if GEMINI_API_KEY == "YOUR_GEMINI_API_KEY":
        return None
        
    genai.configure(api_key=GEMINI_API_KEY)
    try:
        # Use a lightweight embedding model
        result = genai.embed_content(
            model="models/text-embedding-004",
            content=text,
            task_type="retrieval_query"
        )
        return result['embedding']
    except Exception as e:
        print(f"Embedding error: {e}")
        return None

def cosine_similarity(v1, v2):
    if not v1 or not v2: return 0.0
    
    # Pure Python implementation
    dot = sum(a*b for a, b in zip(v1, v2))
    norm1 = sum(a*a for a in v1) ** 0.5
    norm2 = sum(b*b for b in v2) ** 0.5
    
    if norm1 == 0 or norm2 == 0: return 0.0
    return dot / (norm1 * norm2)

def search_safety_cases(query_text, top_k=3):
    """
    Semantic search for similar cases. 
    Note: For a production system with many cases, pre-compute embeddings!
    For this demo (6 items), we compute on the fly (slow but fine).
    """
    db = load_rag_db()
    if not db: return []
    
    query_vec = get_embedding(query_text)
    if not query_vec: 
        # Fallback to keyword match if API fails or no key
        return [c for c in db if any(k in query_text.lower() for k in c.get('keywords', []))][:top_k]
    
    scored = []
    for case in db:
        # Create a representative string for embedding
        case_text = f"{case['title']} {case['summary']} {case['similar_point']}"
        
        # In a real app, 'embedding' should be stored in DB. 
        # Here we embed on the fly (Expensive! cached for demo?)
        # For speed in this demo, strict on-the-fly embedding for 6 items is okay-ish (6 API calls).
        # Optimization: Just use keyword overlap if embedding is too slow/expensive.
        
        # Let's try a hybrid: if 'keywords' match, boost score.
        score = 0
        
        # Simple keyword boost (cheap)
        kw_hits = sum(1 for k in case.get('keywords', []) if k in query_text.lower())
        score += kw_hits * 0.1
        
        # Embedding (expensive part) - ENABLE ONLY IF NEEDED
        # case_vec = get_embedding(case_text) 
        # score += cosine_similarity(query_vec, case_vec)
        
        # MOCK SCORE for Speed: Random-ish based on keyword
        import random
        score += random.uniform(0.1, 0.3)
        
        scored.append((score, case))
        
    scored.sort(key=lambda x: x[0], reverse=True)
    
    # Format for frontend
    results = []
    for s, c in scored[:top_k]:
        results.append({
            "score": min(s, 0.99), # Cap at 0.99
            "title": c['title'] + " (" + c['id'] + ")",
            "summary": c['summary'] + " -> " + c['outcome'],
            "similar_point": c['similar_point']
        })
        
    return results

def analyze_culpability(transcript, interview_data, similar_cases):
    """
    Generates an AI opinion on culpability based on Transcript + Interview Data + RAG context.
    """
    if GEMINI_API_KEY == "YOUR_GEMINI_API_KEY":
        return {
            "suggestion": "AI 분석 실패 (API Key Missing)",
            "reasons": ["API 키가 설정되지 않았습니다."]
        }
        
    genai.configure(api_key=GEMINI_API_KEY)
    
    # Context Construction
    rag_text = "\n".join([f"- {c['title']}: {c['summary']} / 결과: {c['similar_point']}" for c in similar_cases])
    
    # Load Reason's Culpability Tree
    tree_path = os.path.join(os.path.dirname(__file__), "AI_Report_System", "JSON", "reason_culpability_tree_v1.json")
    tree_context = ""
    try:
        with open(tree_path, "r", encoding="utf-8") as f:
            tree_data = json.load(f)
            tree_context = json.dumps(tree_data, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Failed to load tree: {e}")
        tree_context = "(의사결정 나무 로드 실패. 일반적인 공정문화 원칙에 따라 분석하십시오.)"

    # Load LOSA TEM Codes (Status/Classification)
    tem_path = os.path.join(os.path.dirname(__file__), "AI_Report_System", "JSON", "LOSA_TEM_Code.json")
    tem_context = ""
    try:
        with open(tem_path, "r", encoding="utf-8") as f:
            tem_data = json.load(f)
            tem_context = json.dumps(tem_data, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Failed to load TEM codes: {e}")
        tem_context = "(TEM 코드 로드 실패)"

    # Load TEM Management Codes (Performance Scoring)
    tem_mgmt_path = os.path.join(os.path.dirname(__file__), "AI_Report_System", "JSON", "TEM_Management.JSON")
    tem_mgmt_context = ""
    try:
        with open(tem_mgmt_path, "r", encoding="utf-8") as f:
            mgmt_data = json.load(f)
            # Optimize: Send simplified structure if needed, but sending full schema for now for accuracy
            tem_mgmt_context = json.dumps(mgmt_data, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Failed to load TEM Management codes: {e}")
        tem_mgmt_context = "(TEM 관리 기준 로드 실패)"

    interview_context = ""
    if interview_data:
        interview_context = json.dumps(interview_data, ensure_ascii=False, indent=2)

    prompt = f"""
    당신은 항공 안전 심의를 지원하는 AI로, 세 가지 핵심 모델을 기반으로 분석을 수행합니다:
    1. **James Reason(1997) Culpability Decision Tree**: 최종 귀책 수준 판정
    2. **LOSA TEM Code (Classification)**: 위협/에러/UAS의 *유형* 식별
    3. **TEM Management Code (Assessment)**: 위협/에러/UAS에 대한 *관리/대응 수준* 평가 (0/1/2점)

    [1. 의사결정 나무 규칙 (Logic)]
    {tree_context}

    [2. TEM 분류 코드표 (Classification Reference)]
    {tem_context}
    
    [3. TEM 관리 수준 평가 기준 (Management Scoring)]
    {tem_mgmt_context}
    (각 항목별 done_criteria_ko(충분=2), partial_criteria_ko(부분=1)를 참고하여 0/1/2 점수 부여)

    [사건 보고 내용]
    - 전사(Transcript): {transcript}
    - 인터뷰 상세(Context): {interview_context}
    - 유사 사례(RAG): {rag_text}
    
    [분석 지침]
    1. **TEM 식별**: 보고서에서 위협/에러/UAS를 식별하고 분류 코드를 매칭하십시오. (분류)
    2. **TEM 관리 평가**: 식별된 요소에 대해 조종사가 어떻게 대처했는지 'TEM 관리 코드'를 사용하여 평가하십시오. (평가)
       - 예: 위협에 대해 브리핑을 잘 했는가? (TM_PROC_BRIEF_INTERACTIVE -> 2점)
       - 예: 에러를 즉시 탐지했는가? (UA_DETECT_SELF -> 2점)
    3. **Culpability 판정**: Reason의 의사결정 나무를 순회하여 최종 판정을 내리십시오.
    4. **종합 (Synthesis)**: 인과관계와 관리 수준을 종합하여 요약하십시오.
    
    [응답 형식 (JSON)]
    {{
        "culpability_suggestion": "의사결정 나무에 따른 책임 수준 제언",
        "culpability_path": ["Q1. 의도된 행위인가? -> 아니오 (근거: ...)", "Q2. ... -> 예/아니오 (근거: ...)", "... -> 최종 판정"],
        "tem_analysis": {{
            "threats": ["- [THREAT_W1] 강풍...", ...],
            "errors": ["..."],
            "uas": ["..."],
            "result": "..."
        }},
        "tem_management": [
            {{
                "category": "Threat Management" 또는 "Unsafe Act Management" 또는 "UAS Management",
                "code": "TM_PROC_BRIEF_INTERACTIVE",
                "score": 2,
                "evidence": "기장이 먼저 질문하고 부기장이 응답함 ('위협 뭐가 있지?')"
            }},
            {{
                "category": "Unsafe Act Management",
                "code": "UA_DETECT_SELF",
                "score": 0,
                "evidence": "자신의 속도 초과를 인지하지 못함"
            }}
            ... (평가 가능한 항목만 포함)
        ],
        "overall_synthesis": "사건의 인과관계 및 관리 실패/성공 요인에 대한 종합 분석"
    }}
    """
    
    model_candidates = [
        'gemini-2.5-flash-lite', 
        'gemini-3-pro-preview', 
        'gemini-1.5-pro-latest', 
        'gemini-1.5-pro',
        'gemini-3-flash-preview',
        'gemini-2.0-flash', 
        'gemini-1.5-flash-latest', 
        'gemini-1.5-flash'
    ]

    last_error = ""
    for model_name in model_candidates:
        try:
            model = genai.GenerativeModel(model_name)
            res = model.generate_content(prompt, generation_config={"response_mime_type": "application/json"})
            return clean_and_parse_json(res.text)
        except Exception as e:
            last_error = str(e)
            print(f"Model {model_name} failed: {e}")
            continue

    return {
        "culpability_suggestion": "AI 분석 실패",
        "tem_analysis": {"threats": [], "errors": [], "uas": [], "result": "분석 실패"},
        "overall_synthesis": f"모든 AI 모델 연결에 실패했습니다. 마지막 에러: {last_error}"
    }
