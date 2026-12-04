-- 项目二：用户行为分析 —— MySQL 分析查询（MySQL 8.0+）
USE user_behavior;

-- 【任务1-1】DAU 趋势（最近 30 天）
SELECT DATE(event_time) AS 日期, COUNT(DISTINCT user_id) AS 活跃用户, COUNT(*) AS 事件数
FROM events
WHERE DATE(event_time) >= DATE_SUB(CURDATE(), INTERVAL 30 DAY)
GROUP BY DATE(event_time) ORDER BY 日期;

-- 【任务1-2】WAU / MAU / 粘性（DAU/MAU）
SELECT ROUND(AVG(dau), 1) AS 日均DAU, ROUND(AVG(wau), 1) AS 平均WAU, ROUND(AVG(mau), 1) AS 平均MAU,
       ROUND(AVG(dau) / AVG(mau) * 100, 1) AS 粘性百分比
FROM (
  SELECT d.d, d.c AS dau,
         (SELECT COUNT(DISTINCT e2.user_id) FROM events e2
          WHERE YEARWEEK(e2.event_time, 1) = YEARWEEK(d.d, 1)) AS wau,
         (SELECT COUNT(DISTINCT e3.user_id) FROM events e3
          WHERE DATE_FORMAT(e3.event_time, '%Y-%m') = DATE_FORMAT(d.d, '%Y-%m')) AS mau
  FROM (SELECT DATE(event_time) d, COUNT(DISTINCT user_id) c FROM events GROUP BY DATE(event_time)) d
) x;

-- 【任务2-1】新老用户对比（注册 30 天内 / 30 天以上）
SELECT CASE WHEN DATEDIFF(DATE(e.event_time), u.register_date) <= 30
            THEN '新用户(注册30天内)' ELSE '老用户(注册30天以上)' END AS 用户阶段,
       COUNT(DISTINCT e.user_id) AS 活跃用户数,
       COUNT(*) AS 事件数,
       ROUND(COUNT(*) / COUNT(DISTINCT e.user_id), 1) AS 人均事件数
FROM events e JOIN users u ON e.user_id = u.user_id
GROUP BY 用户阶段;

-- 【任务2-2】每月新增注册用户
SELECT DATE_FORMAT(register_date, '%Y-%m') AS 注册月, COUNT(*) AS 新增用户数
FROM users GROUP BY 注册月 ORDER BY 注册月;

-- 【任务3-1】留存队列（D1 / D7 / D14 / D30 当日活跃留存）
-- 关键：只统计已经"观察得到"该天的用户，否则会低估留存
WITH active AS (
  SELECT DISTINCT user_id, DATE(event_time) AS d FROM events
)
SELECT DATE_FORMAT(u.register_date, '%Y-%m') AS 注册队列,
       COUNT(DISTINCT u.user_id) AS 用户数,
       ROUND(SUM(CASE WHEN EXISTS (SELECT 1 FROM active a
             WHERE a.user_id = u.user_id AND a.d = DATE_ADD(u.register_date, INTERVAL 1 DAY))
             THEN 1 ELSE 0 END) /
             SUM(CASE WHEN u.register_date <= DATE_SUB(CURDATE(), INTERVAL 1 DAY) THEN 1 ELSE 0 END) * 100, 1) AS D1留存,
       ROUND(SUM(CASE WHEN EXISTS (SELECT 1 FROM active a
             WHERE a.user_id = u.user_id AND a.d = DATE_ADD(u.register_date, INTERVAL 7 DAY))
             THEN 1 ELSE 0 END) /
             SUM(CASE WHEN u.register_date <= DATE_SUB(CURDATE(), INTERVAL 7 DAY) THEN 1 ELSE 0 END) * 100, 1) AS D7留存,
       ROUND(SUM(CASE WHEN EXISTS (SELECT 1 FROM active a
             WHERE a.user_id = u.user_id AND a.d = DATE_ADD(u.register_date, INTERVAL 14 DAY))
             THEN 1 ELSE 0 END) /
             SUM(CASE WHEN u.register_date <= DATE_SUB(CURDATE(), INTERVAL 14 DAY) THEN 1 ELSE 0 END) * 100, 1) AS D14留存,
       ROUND(SUM(CASE WHEN EXISTS (SELECT 1 FROM active a
             WHERE a.user_id = u.user_id AND a.d = DATE_ADD(u.register_date, INTERVAL 30 DAY))
             THEN 1 ELSE 0 END) /
             SUM(CASE WHEN u.register_date <= DATE_SUB(CURDATE(), INTERVAL 30 DAY) THEN 1 ELSE 0 END) * 100, 1) AS D30留存
FROM users u GROUP BY 注册队列 ORDER BY 注册队列;

-- 【任务4-1】事件分布 + 高峰时段
SELECT event_type, COUNT(*) AS 事件数 FROM events GROUP BY event_type ORDER BY 事件数 DESC;
SELECT HOUR(event_time) AS 小时, COUNT(*) AS 事件数 FROM events GROUP BY 小时 ORDER BY 小时;

-- 【任务4-2】用户级漏斗（去重用户，跨天累计）
SELECT SUM(CASE WHEN event_type = 'view_product' THEN 1 ELSE 0 END) AS 浏览事件,
       COUNT(DISTINCT CASE WHEN event_type = 'view_product' THEN user_id END) AS 浏览用户,
       COUNT(DISTINCT CASE WHEN event_type = 'add_to_cart' THEN user_id END) AS 加购用户,
       COUNT(DISTINCT CASE WHEN event_type = 'checkout' THEN user_id END) AS 结算用户,
       COUNT(DISTINCT CASE WHEN event_type = 'purchase' THEN user_id END) AS 支付用户
FROM events;

-- 【任务4-3】会话级漏斗（同一次会话内的真实转化，面试重点）
WITH f AS (
  SELECT session_id,
         MAX(CASE WHEN event_type = 'view_product' THEN 1 ELSE 0 END) AS v,
         MAX(CASE WHEN event_type = 'add_to_cart' THEN 1 ELSE 0 END) AS c,
         MAX(CASE WHEN event_type = 'checkout' THEN 1 ELSE 0 END) AS o,
         MAX(CASE WHEN event_type = 'purchase' THEN 1 ELSE 0 END) AS p
  FROM events GROUP BY session_id
)
SELECT SUM(v) AS 有浏览的会话, SUM(c) AS 有加购的会话, SUM(o) AS 有结算的会话, SUM(p) AS 有支付的会话,
       ROUND(SUM(c) / SUM(v) * 100, 1) AS 浏览到加购,
       ROUND(SUM(o) / SUM(c) * 100, 1) AS 加购到结算,
       ROUND(SUM(p) / SUM(o) * 100, 1) AS 结算到支付,
       ROUND(SUM(p) / SUM(v) * 100, 1) AS 整体转化率
FROM f;

-- 【数据质量】事件时间是否越界、孤儿事件、会话数异常
SELECT '无对应用户的事件' AS 检查项, COUNT(*) AS 数量 FROM events e
  LEFT JOIN users u ON e.user_id = u.user_id WHERE u.user_id IS NULL
UNION ALL
SELECT '早于注册的事件', COUNT(*) FROM events e JOIN users u ON e.user_id = u.user_id
  WHERE e.event_time < u.register_date;
