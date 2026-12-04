-- 项目二：用户行为分析 —— MySQL 建表与导入
-- 用法同项目一：mysql -u root -p --local-infile=1，并把 @data_dir 改为实际路径。

CREATE DATABASE IF NOT EXISTS user_behavior DEFAULT CHARSET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE user_behavior;

DROP TABLE IF EXISTS events;
DROP TABLE IF EXISTS users;

CREATE TABLE users (
  user_id      VARCHAR(16) PRIMARY KEY,
  register_date DATE,
  channel      VARCHAR(32),
  city         VARCHAR(32),
  first_device VARCHAR(16)
) ENGINE=InnoDB;

CREATE TABLE events (
  event_id   VARCHAR(24) PRIMARY KEY,
  user_id    VARCHAR(16),
  event_time DATETIME,
  event_type VARCHAR(24),
  session_id VARCHAR(48),
  device     VARCHAR(16),
  FOREIGN KEY (user_id) REFERENCES users(user_id)
) ENGINE=InnoDB;

CREATE INDEX idx_events_type_time ON events(event_type, event_time);
CREATE INDEX idx_events_user ON events(user_id, event_time);

SET @data_dir = 'C:/Users/lsy/WorkBuddy/2026-12-03-20-48-45/寒假数据分析实战/project2_用户行为分析/data/';

SET @sql = CONCAT('LOAD DATA LOCAL INFILE ''', @data_dir, 'users.csv'' INTO TABLE users
  CHARACTER SET utf8mb4 FIELDS TERMINATED BY '','' LINES TERMINATED BY ''\\n''
  IGNORE 1 LINES (user_id, @reg, channel, city, first_device) SET register_date = STR_TO_DATE(@reg, ''%Y-%m-%d'')');
PREPARE s1 FROM @sql; EXECUTE s1; DEALLOCATE PREPARE s1;

SET @sql = CONCAT('LOAD DATA LOCAL INFILE ''', @data_dir, 'events.csv'' INTO TABLE events
  CHARACTER SET utf8mb4 FIELDS TERMINATED BY '','' LINES TERMINATED BY ''\\n''
  IGNORE 1 LINES (event_id, user_id, @et, event_type, session_id, device)
  SET event_time = STR_TO_DATE(@et, ''%Y-%m-%d %H:%i:%s'')');
PREPARE s2 FROM @sql; EXECUTE s2; DEALLOCATE PREPARE s2;

SELECT 'users' AS 表名, COUNT(*) AS 行数 FROM users
UNION ALL SELECT 'events', COUNT(*) FROM events;
