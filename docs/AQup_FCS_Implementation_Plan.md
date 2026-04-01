# AQup Flight Control System (AQup-FCS) 구현 계획서

**버전**: 1.0  
**작성일**: 2026-04-01  
**작성자**: AQup Dev Team  

---

## 1. 개요

### 1.1 목적
대학교 비행훈련실(8대 X-Plane 12 시뮬레이터)에서 교관이 웹 브라우저만으로 모든 학생 시뮬레이터를 실시간 모니터링하고 원격 제어할 수 있는 시스템을 구축한다.

### 1.2 참고 시스템
- FS-FlightControl (https://www.fs-flightcontrol.com)
- 웹 기반으로 구현하여 별도 소프트웨어 설치 없이 브라우저에서 운용

### 1.3 기존 시스템 활용
| 기존 자산 | 활용 방안 |
|-----------|----------|
| AQup FlightLogger 플러그인 | DataRef 읽기 패턴, 서버 통신 로직 재활용 |
| AeroMap (map.aqup.kr) | 지도 기반 항공기 위치 표시, SID/STAR/APP 절차 경로 |
| Dashboard (dashboard.aqup.kr) | 교관용 웹 UI 프레임워크 |
| 교육과정 DB | 학생/교관/과목 관리 체계 |

---

## 2. 시스템 아키텍처

```
┌─────────────────────────────────────────────────────────────────┐
│                    학교 비행훈련실 네트워크                        │
│                                                                 │
│  [X-Plane 1] ──ws──┐                                           │
│  [X-Plane 2] ──ws──┤                     ┌──────────────────┐  │
│  [X-Plane 3] ──ws──┤    ┌────────────┐   │ 교관 브라우저     │  │
│  [X-Plane 4] ──ws──┼───>│ FastAPI    │<──│ (Flight Control  │  │
│  [X-Plane 5] ──ws──┤    │ Server     │   │  Panel)          │  │
│  [X-Plane 6] ──ws──┤    │ Port 8002  │   │                  │  │
│  [X-Plane 7] ──ws──┤    │            │   │ ┌──────────────┐ │  │
│  [X-Plane 8] ──ws──┘    │ WS Hub     │──>│ │AeroMap iframe│ │  │
│                          │ REST API   │   │ │(항공기 표시) │ │  │
│                          │ DB (MySQL) │   │ └──────────────┘ │  │
│                          └────────────┘   └──────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                                │
                    aqup.kr (175.125.21.65)
```

### 2.1 통신 구조
- **플러그인 → 서버**: WebSocket 아웃바운드 (각 X-Plane이 서버에 접속)
- **서버 → 교관**: WebSocket (서버가 텔레메트리 집계하여 전달)
- **교관 → 서버 → 플러그인**: 명령 라우팅 (위치이동, 고장설정 등)

### 2.2 데이터 흐름
```
[플러그인] 2Hz 텔레메트리 ──> [서버 WS Hub] ──> [교관 브라우저]
[교관 브라우저] 명령 전송 ──> [서버 WS Hub] ──> [대상 플러그인]
[플러그인] 명령 실행 + ACK ──> [서버] ──> [교관 브라우저] 확인
```

---

## 3. 개발 단계

### Phase 1: 실시간 모니터링 (4~5주)

**목표**: 교관이 8대 시뮬레이터의 항공기 위치와 상태를 실시간으로 확인

#### 3.1.1 플러그인 개발 - AQup_FlightControl.py

| 항목 | 내용 |
|------|------|
| WebSocket 클라이언트 | asyncio 기반, 별도 스레드에서 구동 |
| 텔레메트리 전송 | 2Hz (0.5초 간격) FlightLoop 콜백에서 수집 → 큐 → WS 스레드에서 전송 |
| 스테이션 식별 | AQup_Toolkit_Settings.json에 station_id 추가 |
| 자동 재접속 | 연결 끊김 시 5초 후 자동 재시도 |

**텔레메트리 패킷**:
```json
{
  "type": "telemetry",
  "station_id": "SIM-01",
  "user_id": "2024010001",
  "user_name": "김학생",
  "ts": 1711929600.123,
  "pos": {
    "lat": 37.5583,
    "lon": 126.7906,
    "alt_msl_ft": 1200,
    "alt_agl_ft": 450
  },
  "att": {
    "pitch": 3.2,
    "roll": -1.5,
    "hdg": 270.5
  },
  "spd": {
    "ias_kts": 85,
    "gs_kts": 92,
    "vsi_fpm": -200
  },
  "eng": {
    "rpm": 2400,
    "mp_inhg": 24.5,
    "fuel_lbs": 120.5
  },
  "state": {
    "on_ground": false,
    "gear_down": true,
    "flaps": 0.0,
    "logging": true
  }
}
```

#### 3.1.2 서버 개발 - fcs_ws_hub.py

| 항목 | 내용 |
|------|------|
| WebSocket 엔드포인트 | `/ws/fcs/station` (플러그인용), `/ws/fcs/instructor` (교관용) |
| 연결 관리 | 스테이션별 연결 레지스트리, 하트비트 체크 |
| 메시지 라우팅 | 텔레메트리 집계 → 교관 전달, 명령 → 대상 스테이션 전달 |
| 인증 | 기존 plugin/login API 토큰 재활용 |

#### 3.1.3 AeroMap 오버레이 - fcs-overlay.js

| 항목 | 내용 |
|------|------|
| 항공기 아이콘 | 헬리콥터/비행기 SVG, 방위(hdg)에 따라 회전 |
| 라벨 | 스테이션 ID + 학생 이름 |
| 팝업 | 클릭 시 상세 텔레메트리 표시 |
| 통신 | 부모 윈도우(대시보드)와 postMessage API |

#### 3.1.4 교관 대시보드 - fcs.html

```
┌──────────┬───────────────────────────────┬──────────────┐
│ STATIONS │          MAP (AeroMap)        │  TELEMETRY   │
│          │                               │              │
│ SIM-01 ● │  [8대 항공기 실시간 표시]     │ Station: 03  │
│  김학생  │                               │ 학생: 이OO   │
│ SIM-02 ● │  항공기 아이콘 (방위 회전)    │              │
│  이학생  │  비행 궤적 (색상 구분)        │ ALT: 3,200ft │
│ SIM-03 ● │  선택 절차 경로 표시          │ IAS: 95 kts  │
│  박학생  │                               │ HDG: 270°    │
│ ...      │                               │ VS: -200fpm  │
│ SIM-08 ● │                               │ RPM: 2,400   │
│  정학생  │                               │ Fuel: 120 lb │
│          │                               ├──────────────┤
│ [전체정지]│                               │   CONTROLS   │
│ [전체복구]│                               │ [위치 이동]  │
│          │                               │ [고장 설정]  │
│          │                               │ [시간 변경]  │
│          │                               │ [FMS 로드]   │
│          │                               │ [일시정지]   │
└──────────┴───────────────────────────────┴──────────────┘
```

---

### Phase 2: 항공기 제어 (3~4주)

**목표**: 교관이 학생 항공기를 원격으로 제어

#### 3.2.1 제어 기능 목록

| 기능 | X-Plane DataRef / Command | 설명 |
|------|--------------------------|------|
| **위치 이동** | `sim/flightmodel/position/latitude, longitude, local_y, psi` | 지도 클릭 또는 공항 선택으로 항공기 재배치 |
| **고장 설정** | `sim/operation/failures/rel_*` | 엔진, 전기, 계기, 조종면 고장 시뮬레이션 |
| **시간 변경** | `sim/time/zulu_time_sec` | 주간/야간/특정 시간 설정 |
| **일시정지** | `sim/operation/pause_toggle` | 개별/전체 정지 및 재개 |
| **연료 설정** | `sim/flightmodel/weight/m_fuel[0-8]` | 연료량 직접 설정 |
| **전체 리셋** | `sim/operation/fix_all_systems` | 모든 고장 복구 |

#### 3.2.2 위치 이동 프로세스
```
1. override 활성화: sim/operation/override/override_planepath = 1
2. 좌표 설정: latitude, longitude, local_y, psi 쓰기
3. 1프레임 대기 (FlightLoop)
4. override 해제: override_planepath = 0
```

#### 3.2.3 고장 설정 카테고리

| 카테고리 | 항목 예시 |
|---------|----------|
| 엔진 | 엔진 고장, 시동 불가, 출력 저하 |
| 전기 | 발전기 고장, 배터리 방전, 버스 차단 |
| 계기 | 자세계 고장, 고도계 고장, 속도계 고장 |
| 조종면 | 러더 고착, 엘리베이터 고착, 에일러론 고착 |
| 유압 | 유압계통 고장, 기어 고장 |
| 항법 | VOR 수신 불가, GPS 고장, ILS 고장 |

#### 3.2.4 명령 프로토콜

**교관 → 서버 → 플러그인**:
```json
{
  "type": "cmd",
  "cmd_id": "uuid-xxx",
  "target": "SIM-03",
  "action": "reposition",
  "params": {
    "lat": 37.46,
    "lon": 126.44,
    "alt_ft": 3000,
    "hdg": 90,
    "spd_kts": 120
  }
}
```

**플러그인 → 서버 → 교관 (ACK)**:
```json
{
  "type": "cmd_ack",
  "cmd_id": "uuid-xxx",
  "status": "ok",
  "message": "Aircraft repositioned to RKSI RWY 15L"
}
```

---

### Phase 3: FMS/비행계획 + 고급 기능 (3~4주)

**목표**: 절차를 X-Plane FMS에 직접 로드, 비행 궤적 표시

#### 3.3.1 FMS 경로 로드
- 기존 AeroMap의 SID/STAR/APP 절차 데이터 활용
- 교관이 공항 → 활주로 → 절차 선택
- 웨이포인트 시퀀스를 X-Plane FMS API로 로드
  - `xp.clearFMSEntry()` → `xp.setFMSEntryInfo()` 또는 `xp.setFMSEntryLatLon()`

#### 3.3.2 비행계획 빌더 UI
```
┌─────────────────────────────────┐
│ 비행계획 로드                    │
│                                 │
│ 출발공항: [RKSS ▼]             │
│ 출발활주로: [RWY 14L ▼]        │
│ SID: [RNAV OSPOT 2U ▼]        │
│                                 │
│ 도착공항: [RKPC ▼]             │
│ 도착활주로: [RWY 07 ▼]         │
│ STAR: [CHUJA 1A ▼]             │
│ APP: [ILS RWY 07 ▼]            │
│                                 │
│ [지도에서 미리보기] [FMS 로드]   │
└─────────────────────────────────┘
```

#### 3.3.3 비행 궤적 표시
- 최근 N분간 위치를 지도에 라인으로 표시
- 스테이션별 색상 구분 (SIM-01=빨강, SIM-02=파랑 ...)
- 고도/속도에 따른 색상 그라디언트 옵션

#### 3.3.4 확장 텔레메트리
- 엔진 상세: CHT, EGT, 오일압력/온도
- 항법: 무선주파수 (NAV1/NAV2/COM1/COM2)
- 오토파일럿: 모드, 설정고도/속도/방위
- 트림: 피치/롤/요 트림 위치

---

## 4. 데이터베이스 스키마

### 4.1 신규 테이블

```sql
-- 시뮬레이터 스테이션 등록
CREATE TABLE fcs_station (
  station_id VARCHAR(10) PRIMARY KEY,        -- 'SIM-01' ~ 'SIM-08'
  station_name VARCHAR(50),                  -- '1번 시뮬레이터'
  ip_address VARCHAR(45),
  pc_name VARCHAR(50),
  is_active BOOLEAN DEFAULT TRUE,
  last_seen DATETIME,
  current_user_id VARCHAR(50),               -- 현재 로그인된 학생
  current_user_name VARCHAR(50),
  created_at DATETIME DEFAULT NOW()
);

-- 명령 이력 (감사 로그)
CREATE TABLE fcs_command_log (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  cmd_id VARCHAR(50) NOT NULL,
  station_id VARCHAR(10),
  instructor_id VARCHAR(50),
  action VARCHAR(30) NOT NULL,               -- 'reposition','set_failure','load_fms' 등
  params JSON,
  status ENUM('sent','acked','failed') DEFAULT 'sent',
  created_at DATETIME DEFAULT NOW(),
  acked_at DATETIME,
  INDEX idx_station (station_id),
  INDEX idx_created (created_at)
);

-- 세션 추적 (비행 기록 연동)
CREATE TABLE fcs_session (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  station_id VARCHAR(10) NOT NULL,
  user_id VARCHAR(50),
  session_uuid VARCHAR(50),                  -- flight_sim.session_uuid 연동
  course_id INT,                             -- edu_course 연동
  subject_code VARCHAR(20),                  -- edu_subject_code 연동
  started_at DATETIME DEFAULT NOW(),
  ended_at DATETIME,
  INDEX idx_station_active (station_id, ended_at)
);
```

### 4.2 기존 테이블 수정

```sql
-- flight_sim에 스테이션 ID 추가
ALTER TABLE flight_sim ADD COLUMN station_id VARCHAR(10) DEFAULT NULL;
```

---

## 5. API 설계

### 5.1 REST Endpoints

| Method | Path | 설명 |
|--------|------|------|
| GET | `/api/fcs/stations` | 전체 스테이션 목록 + 현재 상태 |
| POST | `/api/fcs/stations/{id}/assign` | 스테이션에 학생 배정 |
| GET | `/api/fcs/stations/{id}/telemetry` | 최신 텔레메트리 스냅샷 |
| POST | `/api/fcs/command` | 명령 전송 (REST 방식) |
| GET | `/api/fcs/command-log` | 명령 이력 조회 |
| POST | `/api/fcs/session/start` | 세션 시작 |
| POST | `/api/fcs/session/end` | 세션 종료 |

### 5.2 WebSocket Endpoints

| Path | 대상 | 설명 |
|------|------|------|
| `/ws/fcs/station` | 플러그인 (8대) | 텔레메트리 전송, 명령 수신 |
| `/ws/fcs/instructor` | 교관 브라우저 | 집계된 텔레메트리 수신, 명령 전송 |

### 5.3 Nginx 추가 설정

```nginx
# Flight Control WebSocket
location /ws/fcs/ {
    proxy_pass http://127.0.0.1:8002;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_read_timeout 86400;
}

# Flight Control REST API
location /api/fcs/ {
    proxy_pass http://127.0.0.1:8002;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

---

## 6. 주요 파일 목록

### 6.1 신규 파일

| 파일 | 위치 | 설명 |
|------|------|------|
| `AQup_FlightControl.py` | PythonPlugins/ | X-Plane 플러그인 - WS 클라이언트, 텔레메트리, 명령 수신 |
| `fcs_ws_hub.py` | dashboard/ | FastAPI WebSocket 허브 |
| `fcs.html` | dashboard/templates/ | 교관 제어 패널 (메인 페이지) |
| `fcs-overlay.js` | aqup-map/static/js/ | AeroMap 항공기 오버레이 레이어 |
| `fcs.css` | dashboard/static/css/ | 제어 패널 스타일 |

### 6.2 수정 파일

| 파일 | 수정 내용 |
|------|----------|
| `PI_AQup_Toolkit.py` | FlightControl 모듈 등록 |
| `AQup_Toolkit_Settings.json` | station_id 설정 추가 |
| `app.py` (dashboard) | WS 라우트 마운트, FCS REST API 추가 |
| `dashboardSidebar.jsp` | Flight Control 메뉴 추가 (교관 전용) |

---

## 7. 기술 리스크 및 대응

| 리스크 | 영향 | 대응 방안 |
|--------|------|----------|
| XPPython3에서 WebSocket (asyncio + 게임루프 충돌) | 높음 | 별도 스레드 + thread-safe Queue로 해결. 실패 시 HTTP 폴링으로 대체 |
| 위치 이동 시 물리 글리치 | 중간 | override → 좌표설정 → 1프레임 대기 → override 해제 순서 준수 |
| 네트워크 지연 (서버가 외부에 있는 경우) | 중간 | 학교 LAB 내부 네트워크 최적화. 필요시 로컬 서버 구축 |
| 헬리콥터 FMS 제한 (R22 등) | 낮음 | GPS 직접 좌표 입력 방식으로 우회 |
| 8대 동시 WebSocket 부하 | 낮음 | 2Hz × 8 = 16 msg/sec → FastAPI 충분히 처리 가능 |

---

## 8. 일정 계획

| 단계 | 기간 | 산출물 | 우선순위 |
|------|------|--------|---------|
| **Phase 1** 실시간 모니터링 | 4~5주 | 8대 항공기 지도 표시, 텔레메트리 대시보드 | ★★★ |
| **Phase 2** 항공기 제어 | 3~4주 | 위치이동, 고장설정, 시간변경, 일시정지 | ★★☆ |
| **Phase 3** FMS/비행계획 | 3~4주 | 절차 FMS 로드, 비행궤적, 확장 텔레메트리 | ★☆☆ |
| **총계** | **10~13주** | **완전한 Flight Control System** | |

---

## 9. 향후 확장 계획

- **멀티교관**: 여러 교관이 동시 접속하여 스테이션 분담 모니터링
- **녹화/재생**: 비행 텔레메트리 녹화 후 디브리핑 시 재생
- **자동 평가**: AI 기반 비행 자세/절차 준수 자동 채점
- **음성 통신**: WebRTC 기반 교관-학생 인터콤 시스템
- **VR 지원**: X-Plane VR 모드에서의 추가 인터페이스

---

*본 계획서는 AQup 비행훈련관리시스템의 Flight Control 모듈 구현을 위한 기술 설계 문서입니다.*
