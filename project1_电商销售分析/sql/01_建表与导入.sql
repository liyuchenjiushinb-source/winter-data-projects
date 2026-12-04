-- 项目一：电商销售数据分析 —— MySQL 建表与导入
-- 用法：先启动 MySQL，执行本脚本前把 @data_dir 改成你电脑上 data 文件夹的绝对路径。
-- 提示：LOAD DATA LOCAL INFILE 需要客户端开启局部导入：
--   mysql -u root -p --local-infile=1
--   SET GLOBAL local_infile = 1;

CREATE DATABASE IF NOT EXISTS ecommerce DEFAULT CHARSET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE ecommerce;

DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS users;

CREATE TABLE users (
  user_id       VARCHAR(16) PRIMARY KEY,
  gender        VARCHAR(8),
  age           INT,
  city          VARCHAR(32),
  register_date DATE,
  user_level    VARCHAR(16)
) ENGINE=InnoDB;

CREATE TABLE products (
  product_id   VARCHAR(16) PRIMARY KEY,
  product_name VARCHAR(64),
  category     VARCHAR(32),
  price        INT
) ENGINE=InnoDB;

CREATE TABLE orders (
  order_id   VARCHAR(24) PRIMARY KEY,
  user_id    VARCHAR(16),
  order_date DATE,
  status     VARCHAR(16),
  channel    VARCHAR(16),
  province   VARCHAR(32),
  FOREIGN KEY (user_id) REFERENCES users(user_id)
) ENGINE=InnoDB;

CREATE TABLE order_items (
  order_id   VARCHAR(24),
  product_id VARCHAR(16),
  quantity   INT,
  unit_price INT,
  discount   DECIMAL(4,2),
  FOREIGN KEY (order_id) REFERENCES orders(order_id),
  FOREIGN KEY (product_id) REFERENCES products(product_id)
) ENGINE=InnoDB;

-- 改成你自己的路径，注意 Windows 路径用正斜杠
SET @data_dir = 'C:/Users/lsy/WorkBuddy/2026-12-03-20-48-45/寒假数据分析实战/project1_电商销售分析/data/';

SET @sql = CONCAT('LOAD DATA LOCAL INFILE ''', @data_dir, 'users.csv'' INTO TABLE users
  CHARACTER SET utf8mb4 FIELDS TERMINATED BY '','' LINES TERMINATED BY ''\\n''
  IGNORE 1 LINES (user_id, gender, age, city, @reg, user_level) SET register_date = STR_TO_DATE(@reg, ''%Y-%m-%d'')');
PREPARE s1 FROM @sql; EXECUTE s1; DEALLOCATE PREPARE s1;

SET @sql = CONCAT('LOAD DATA LOCAL INFILE ''', @data_dir, 'products.csv'' INTO TABLE products
  CHARACTER SET utf8mb4 FIELDS TERMINATED BY '','' LINES TERMINATED BY ''\\n'' IGNORE 1 LINES');
PREPARE s2 FROM @sql; EXECUTE s2; DEALLOCATE PREPARE s2;

SET @sql = CONCAT('LOAD DATA LOCAL INFILE ''', @data_dir, 'orders.csv'' INTO TABLE orders
  CHARACTER SET utf8mb4 FIELDS TERMINATED BY '','' LINES TERMINATED BY ''\\n''
  IGNORE 1 LINES (order_id, user_id, @odate, status, channel, province) SET order_date = STR_TO_DATE(@odate, ''%Y-%m-%d'')');
PREPARE s3 FROM @sql; EXECUTE s3; DEALLOCATE PREPARE s3;

SET @sql = CONCAT('LOAD DATA LOCAL INFILE ''', @data_dir, 'order_items.csv'' INTO TABLE order_items
  CHARACTER SET utf8mb4 FIELDS TERMINATED BY '','' LINES TERMINATED BY ''\\n'' IGNORE 1 LINES');
PREPARE s4 FROM @sql; EXECUTE s4; DEALLOCATE PREPARE s4;

SELECT 'users' AS 表名, COUNT(*) AS 行数 FROM users
UNION ALL SELECT 'products', COUNT(*) FROM products
UNION ALL SELECT 'orders', COUNT(*) FROM orders
UNION ALL SELECT 'order_items', COUNT(*) FROM order_items;
