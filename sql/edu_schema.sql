-- =============================================
-- AQup 교육과정 관리 DB 스키마
-- 생성일: 2026-03-23
-- =============================================

-- 1. 과목 코드 (고정 마스터)
CREATE TABLE IF NOT EXISTS edu_course_code (
  course_code VARCHAR(20) PRIMARY KEY,
  course_name VARCHAR(100) NOT NULL,
  course_name_en VARCHAR(100),
  category ENUM('Helicopter','Airplane') NOT NULL
);

-- 2. 주차별 커리큘럼 (고정 마스터)
CREATE TABLE IF NOT EXISTS edu_subject_code (
  subject_code VARCHAR(20) PRIMARY KEY,
  course_code VARCHAR(20) NOT NULL,
  week_no INT NOT NULL,
  subject_name VARCHAR(200) NOT NULL,
  subject_name_en VARCHAR(200),
  lesson_type ENUM('theory','sim','exam','mixed') DEFAULT 'theory',
  description TEXT,
  sort_order INT,
  FOREIGN KEY (course_code) REFERENCES edu_course_code(course_code)
);

-- 3. 개설 과목 (학기/차수마다 생성)
CREATE TABLE IF NOT EXISTS edu_course (
  course_id INT AUTO_INCREMENT PRIMARY KEY,
  com_code VARCHAR(20),
  course_type ENUM('school','org') DEFAULT 'school',
  course_code VARCHAR(20) NOT NULL,
  year INT NOT NULL,
  semester INT,                          -- 학교: 학기 (1, 2)
  batch_no INT,                          -- 기관: 차수
  instructor_id VARCHAR(50),
  status ENUM('active','closed') DEFAULT 'active',
  created_at DATETIME DEFAULT NOW(),
  FOREIGN KEY (course_code) REFERENCES edu_course_code(course_code)
);

-- 4. 수강 등록 (교관 배정 또는 학생 직접 신청)
CREATE TABLE IF NOT EXISTS edu_enrollment (
  id INT AUTO_INCREMENT PRIMARY KEY,
  course_id INT NOT NULL,
  student_id VARCHAR(50) NOT NULL,
  enrolled_by ENUM('instructor','student') DEFAULT 'student',
  enrolled_at DATETIME DEFAULT NOW(),
  UNIQUE KEY uq_enrollment (course_id, student_id),
  FOREIGN KEY (course_id) REFERENCES edu_course(course_id)
);

-- 5. 비행 기록 ↔ 교육 연결 (X-Plane flight_sim 연동)
CREATE TABLE IF NOT EXISTS edu_flight_log (
  id INT AUTO_INCREMENT PRIMARY KEY,
  session_uuid VARCHAR(50),
  course_id INT,
  subject_code VARCHAR(20),
  student_id VARCHAR(50),
  instructor_id VARCHAR(50),
  flight_date DATE,
  duration_min FLOAT,
  instructor_comment TEXT,
  created_at DATETIME DEFAULT NOW(),
  FOREIGN KEY (course_id) REFERENCES edu_course(course_id),
  FOREIGN KEY (subject_code) REFERENCES edu_subject_code(subject_code)
);


-- =============================================
-- 초기 데이터: 과목 코드
-- =============================================
INSERT INTO edu_course_code VALUES
('HFS1', '헬리콥터 모의비행 I',   'Helicopter Flight Sim I',        'Helicopter'),
('HFS2', '헬리콥터 모의비행 II',  'Helicopter Flight Sim II',       'Helicopter'),
('HFS3', '헬리콥터 모의비행 III', 'Helicopter Flight Sim III',      'Helicopter'),
('HIR1', '헬리콥터 계기비행 I',   'Helicopter Instrument Flying I', 'Helicopter');


-- =============================================
-- 초기 데이터: 헬리콥터 계기비행 I 커리큘럼 (강의계획서 기반)
-- =============================================
INSERT INTO edu_subject_code (subject_code, course_code, week_no, subject_name, subject_name_en, lesson_type, description, sort_order) VALUES
('HIR1-01', 'HIR1',  1, '교과목 소개 및 IFR 개요',                          'Course Introduction & IFR Overview',              'theory', '비행규칙, IFR 비행환경, 비행절차/규정, Brief→Fly→Debrief 구조 소개', 1),
('HIR1-02', 'HIR1',  2, '항공기상',                                         'Aviation Weather',                                'theory', '기상현상(안개, 착빙, 난류) + 기상관측/판독, 기상정보 활용', 2),
('HIR1-03', 'HIR1',  3, '계기비행 규정 및 절차',                            'IFR Regulations & Procedures',                    'theory', '항공법규/절차, IFR 비행계획(항로/고도), 공역분류(A/B/C/D/E)', 3),
('HIR1-04', 'HIR1',  4, '항공계기',                                         'Flight Instruments',                              'theory', '속도계, 고도계, 자세계, 선회경사계, 방향지시계, 승강계', 4),
('HIR1-05', 'HIR1',  5, '항행안전시설 I (NDB/VOR/DME) + Tracking',          'Navigation Aids I (NDB/VOR/DME) + Tracking',      'mixed',  'NDB/VOR/DME 원리·해석·활용, DME Arc, 위치판정(교차/방사)', 5),
('HIR1-06', 'HIR1',  6, '항행안전시설 II (RNAV/GPS/WAAS, PBN/RNP) + RNAV', 'Navigation Aids II (RNAV/GPS/PBN) + RNAV',        'mixed',  'RNAV 성능기반항행(PBN/RNP), GPS, WAAS/GBAS, ADS-B, FMS/자동비행', 6),
('HIR1-07', 'HIR1',  7, '항공도',                                           'Aeronautical Charts',                             'theory', '항공도(항로도/접근도/출발도/공항도) 해석·활용, Compass/방위측정', 7),
('HIR1-08', 'HIR1',  8, '중간고사',                                         'Midterm Exam',                                    'exam',   '이론/CBT: 1~3주(7문항), 실기: 비행절차/조작평가, FTD 2~7주', 8),
('HIR1-09', 'HIR1',  9, '계기비행 기본조작',                                'Basic Instrument Flight',                         'sim',    '직진수평/선회/상승/강하, Control & Performance, Primary/Supporting Method', 9),
('HIR1-10', 'HIR1', 10, '비정상자세 및 비상절차',                           'Unusual Attitudes & Emergency Procedures',        'sim',    '비정상자세 인식·회복, 실속회복, 엔진고장, 비상착륙, 비상장비', 10),
('HIR1-11', 'HIR1', 11, 'IFR 비행계획 + Preflight',                         'IFR Flight Planning + Preflight',                 'mixed',  'IFR 비행계획(항로/고도/연료/시간/장비), Preflight 점검(기상·NOTAM)', 11),
('HIR1-12', 'HIR1', 12, '출발절차 I',                                       'Departure Procedures I',                          'sim',    'IFR 이륙·출발절차, SID/출발절차, 순항(항로·고도변경)', 12),
('HIR1-13', 'HIR1', 13, '대기절차 II + ATC 통신',                           'Holding Procedures II + ATC Communications',      'sim',    'Holding 진입·체공·이탈, 속도/시간관리, ATC 통신·보고(Report)', 13),
('HIR1-14', 'HIR1', 14, '접근절차 III + 복행',                              'Approach Procedures III + Missed Approach',        'sim',    '정밀/비정밀접근, ILS/RNAV 접근, 복행(Missed Approach)', 14),
('HIR1-15', 'HIR1', 15, '기말고사',                                         'Final Exam',                                      'exam',   '이론/CBT: 9~14주, 실기: 비행절차/조작/판단/통신 종합평가', 15);


-- =============================================
-- 초기 데이터: 헬리콥터 모의비행 I 커리큘럼 (TrainingCourses.json 기반)
-- =============================================
INSERT INTO edu_subject_code (subject_code, course_code, week_no, subject_name, subject_name_en, lesson_type, description, sort_order) VALUES
('HFS1-01', 'HFS1',  1, '조종효과',           'Effective of Controls',          'sim',   '헬리콥터 조종간 입력에 대한 항공기 반응 이해', 1),
('HFS1-02', 'HFS1',  2, '제자리비행',         'Hovering',                       'sim',   '제자리비행 자세 유지, 고도/방향 제어', 2),
('HFS1-03', 'HFS1',  3, '지상활주',           'Ground Taxi',                    'sim',   '지상 이동, 방향제어, 속도조절', 3),
('HFS1-04', 'HFS1',  4, '공중정지선회',       'Hovering Turn',                  'sim',   '제자리비행 상태에서 좌/우 선회', 4),
('HFS1-05', 'HFS1',  5, '공중활주',           'Air Taxi',                       'sim',   '저고도 이동비행', 5),
('HFS1-06', 'HFS1',  6, '이륙 및 상승',       'Takeoff & Climb',               'sim',   '정상이륙, 상승절차', 6),
('HFS1-07', 'HFS1',  7, '수평비행',           'Straight & Level Flight',        'sim',   '일정 고도·속도 유지 비행', 7),
('HFS1-08', 'HFS1',  8, '중간평가',           'Midterm Evaluation',             'exam',  '1~7주 실기 종합 평가', 8),
('HFS1-09', 'HFS1',  9, '선회비행',           'Turning Flight',                 'sim',   '수평선회, 경사각 유지', 9),
('HFS1-10', 'HFS1', 10, '상승/하강 선회',     'Climbing/Descending Turn',       'sim',   '선회 중 고도변경', 10),
('HFS1-11', 'HFS1', 11, '하강 및 접근',       'Descent & Approach',             'sim',   '강하절차, 접근패턴', 11),
('HFS1-12', 'HFS1', 12, '정상접근 및 착륙',   'Normal Approach & Landing',      'sim',   '정상접근, 착륙절차', 12),
('HFS1-13', 'HFS1', 13, '비상절차',           'Emergency Procedures',           'sim',   '엔진고장, 자동활공', 13),
('HFS1-14', 'HFS1', 14, '종합비행',           'Comprehensive Flight',           'sim',   '전 과정 종합 연습', 14),
('HFS1-15', 'HFS1', 15, '실기평가',           'Practical Test',                 'exam',  '전 과정 종합 실기평가', 15);
