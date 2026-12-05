-- ============================================================
-- 项目三：银行零售信贷风险分析 —— 建表与导入（MySQL 8）
-- 使用前把 @data_dir 改成你本机 CSV 所在目录（Windows 用正斜杠）
-- 数据文件：data/credit_customers.csv
-- ============================================================

CREATE DATABASE IF NOT EXISTS bank_risk
  DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE bank_risk;

DROP TABLE IF EXISTS credit_customers;
CREATE TABLE credit_customers (
  customer_id            VARCHAR(12)  NOT NULL COMMENT '客户号',
  open_date              DATE         NOT NULL COMMENT '开户日期',
  city                   VARCHAR(20)  NOT NULL COMMENT '城市',
  occupation             VARCHAR(20)  NOT NULL COMMENT '职业',
  age                    TINYINT      NOT NULL COMMENT '年龄',
  monthly_income         INT          NOT NULL COMMENT '月收入（元）',
  loan_type              VARCHAR(20)  NOT NULL COMMENT '贷款产品',
  credit_limit           INT          NOT NULL COMMENT '授信额度（元）',
  loan_balance           INT          NOT NULL COMMENT '当前贷款余额（元）',
  debt_ratio             DECIMAL(6,3) NOT NULL COMMENT '月负债/月收入',
  revolving_utilization  DECIMAL(6,3) NOT NULL COMMENT '信用卡使用率',
  late_30_59             TINYINT      NOT NULL COMMENT '逾期30-59天次数',
  late_60_89             TINYINT      NOT NULL COMMENT '逾期60-89天次数',
  late_90                TINYINT      NOT NULL COMMENT '逾期90天以上次数',
  dependents             TINYINT      NOT NULL COMMENT '家属人数',
  real_estate_loans      TINYINT      NOT NULL COMMENT '是否有房产贷款 0/1',
  account_age_months     SMALLINT     NOT NULL COMMENT '开户至今月数',
  serious_delinquency    TINYINT      NOT NULL COMMENT '目标：未来12个月是否严重逾期 0/1',
  PRIMARY KEY (customer_id),
  KEY idx_loan_type (loan_type),
  KEY idx_city (city),
  KEY idx_open_date (open_date),
  KEY idx_target (serious_delinquency)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='零售信贷客户表';

-- ------------------------------------------------------------
-- 导入 CSV（先确认 local_infile 已开启）
--   SHOW VARIABLES LIKE 'local_infile';
--   SET GLOBAL local_infile = 1;
-- ------------------------------------------------------------
SET @data_dir = 'C:/Users/lsy/WorkBuddy/2026-12-03-20-48-45/寒假数据分析实战/project3_银行信贷风险分析/data';

LOAD DATA LOCAL INFILE CONCAT(@data_dir, '/credit_customers.csv')
INTO TABLE credit_customers
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(@customer_id, @open_date, city, occupation, age, monthly_income, loan_type,
 credit_limit, loan_balance, debt_ratio, revolving_utilization,
 late_30_59, late_60_89, late_90, dependents, real_estate_loans,
 account_age_months, serious_delinquency)
SET customer_id = TRIM(@customer_id),
    open_date   = STR_TO_DATE(TRIM(@open_date), '%Y-%m-%d');

-- 校验：应为 15000
SELECT COUNT(*) AS 导入行数 FROM credit_customers;

-- ------------------------------------------------------------
-- 评分结果表（由 python/02_分析.py 产出 06_客户评分结果.csv）
-- ------------------------------------------------------------
DROP TABLE IF EXISTS credit_scores;
CREATE TABLE credit_scores (
  customer_id  VARCHAR(12) NOT NULL,
  score        SMALLINT    NOT NULL COMMENT '评分 300-850',
  grade        VARCHAR(20) NOT NULL COMMENT '风险等级 A-E',
  pred_pd      DECIMAL(8,6) NOT NULL COMMENT '预测违约概率',
  loan_balance INT         NOT NULL,
  actual_bad   TINYINT     NOT NULL,
  PRIMARY KEY (customer_id),
  KEY idx_score (score),
  KEY idx_grade (grade)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='评分卡结果表';

LOAD DATA LOCAL INFILE CONCAT(@data_dir, '/../output/06_客户评分结果.csv')
INTO TABLE credit_scores
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(@customer_id, score, grade, pred_pd, loan_balance, actual_bad)
SET customer_id = TRIM(@customer_id);
