-- AQup Flight Control System - Database Schema
-- Run: mysql -u root -p'DBxowjd!!22' aqup < fcs_schema.sql

CREATE TABLE IF NOT EXISTS fcs_station (
  station_id VARCHAR(10) PRIMARY KEY,
  station_name VARCHAR(50),
  ip_address VARCHAR(45),
  pc_name VARCHAR(50),
  is_active BOOLEAN DEFAULT TRUE,
  last_seen DATETIME,
  current_user_id VARCHAR(50),
  current_user_name VARCHAR(50),
  created_at DATETIME DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS fcs_command_log (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  cmd_id VARCHAR(50) NOT NULL,
  station_id VARCHAR(10),
  instructor_id VARCHAR(50),
  action VARCHAR(30) NOT NULL,
  params JSON,
  status ENUM('sent','acked','failed') DEFAULT 'sent',
  created_at DATETIME DEFAULT NOW(),
  acked_at DATETIME,
  INDEX idx_station (station_id),
  INDEX idx_created (created_at)
);

CREATE TABLE IF NOT EXISTS fcs_session (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  station_id VARCHAR(10) NOT NULL,
  user_id VARCHAR(50),
  session_uuid VARCHAR(50),
  course_id INT,
  subject_code VARCHAR(20),
  started_at DATETIME DEFAULT NOW(),
  ended_at DATETIME,
  INDEX idx_station_active (station_id, ended_at)
);

-- Initial station data (8 simulators)
INSERT IGNORE INTO fcs_station (station_id, station_name) VALUES
('SIM-01', '1번 시뮬레이터'),
('SIM-02', '2번 시뮬레이터'),
('SIM-03', '3번 시뮬레이터'),
('SIM-04', '4번 시뮬레이터'),
('SIM-05', '5번 시뮬레이터'),
('SIM-06', '6번 시뮬레이터'),
('SIM-07', '7번 시뮬레이터'),
('SIM-08', '8번 시뮬레이터');
