-- 项目一：电商销售数据分析 —— MySQL 分析查询（MySQL 8.0+，支持 CTE）
USE ecommerce;

-- 统一口径：只算"已完成"订单；销售额 = 数量 × 单价 × 折扣
-- 下面的 WITH 片段建议每段单独选中执行，对照 Python 结果核对。

-- 【任务1-1】总销售额、订单数、客单价
SELECT SUM(oi.quantity * oi.unit_price * oi.discount) AS 总销售额,
       COUNT(DISTINCT o.order_id) AS 订单数,
       ROUND(SUM(oi.quantity * oi.unit_price * oi.discount) / COUNT(DISTINCT o.order_id), 2) AS 客单价
FROM orders o JOIN order_items oi ON o.order_id = oi.order_id
WHERE o.status = '已完成';

-- 【任务1-2】各品类销售额、销量、占比（业务解读：高客单品类与高销量品类不同）
SELECT p.category,
       ROUND(SUM(oi.quantity * oi.unit_price * oi.discount), 2) AS 销售额,
       SUM(oi.quantity) AS 销量,
       ROUND(SUM(oi.quantity * oi.unit_price * oi.discount) /
             (SELECT SUM(oi2.quantity * oi2.unit_price * oi2.discount)
              FROM orders o2 JOIN order_items oi2 ON o2.order_id = oi2.order_id
              WHERE o2.status = '已完成') * 100, 1) AS 占比
FROM orders o
JOIN order_items oi ON o.order_id = oi.order_id
JOIN products p ON oi.product_id = p.product_id
WHERE o.status = '已完成'
GROUP BY p.category
ORDER BY 销售额 DESC;

-- 【任务2-1】月度销售趋势（含环比，MySQL 8 窗口函数）
WITH m AS (
  SELECT DATE_FORMAT(o.order_date, '%Y-%m') AS 月份,
         ROUND(SUM(oi.quantity * oi.unit_price * oi.discount), 2) AS 销售额,
         COUNT(DISTINCT o.order_id) AS 订单数
  FROM orders o JOIN order_items oi ON o.order_id = oi.order_id
  WHERE o.status = '已完成'
  GROUP BY DATE_FORMAT(o.order_date, '%Y-%m')
)
SELECT 月份, 销售额, 订单数,
       ROUND((销售额 - LAG(销售额) OVER (ORDER BY 月份)) /
             LAG(销售额) OVER (ORDER BY 月份) * 100, 1) AS 环比增长率
FROM m ORDER BY 月份;

-- 【任务3-1】商品销量 TOP10
SELECT p.product_name, p.category, SUM(oi.quantity) AS 销量,
       ROUND(SUM(oi.quantity * oi.unit_price * oi.discount), 2) AS 销售额
FROM orders o
JOIN order_items oi ON o.order_id = oi.order_id
JOIN products p ON oi.product_id = p.product_id
WHERE o.status = '已完成'
GROUP BY p.product_id, p.product_name, p.category
ORDER BY 销量 DESC LIMIT 10;

-- 【任务3-2】销量排名 vs 销售额排名：找出"卖得多但不赚钱"的商品
WITH r AS (
  SELECT p.product_name,
         SUM(oi.quantity) AS 销量,
         ROUND(SUM(oi.quantity * oi.unit_price * oi.discount), 2) AS 销售额,
         RANK() OVER (ORDER BY SUM(oi.quantity) DESC) AS 销量排名,
         RANK() OVER (ORDER BY SUM(oi.quantity * oi.unit_price * oi.discount) DESC) AS 销售额排名
  FROM orders o JOIN order_items oi ON o.order_id = oi.order_id
  JOIN products p ON oi.product_id = p.product_id
  WHERE o.status = '已完成'
  GROUP BY p.product_id, p.product_name
)
SELECT * FROM r WHERE 销量排名 <= 10 AND 销售额排名 > 10;

-- 【任务4-1】用户消费分布：复购率、人均、中位数、P90
WITH u AS (
  SELECT o.user_id,
         ROUND(SUM(oi.quantity * oi.unit_price * oi.discount), 2) AS 消费金额,
         COUNT(DISTINCT o.order_id) AS 订单数
  FROM orders o JOIN order_items oi ON o.order_id = oi.order_id
  WHERE o.status = '已完成'
  GROUP BY o.user_id
)
SELECT COUNT(*) AS 购买用户数,
       ROUND(AVG(消费金额), 2) AS 人均消费,
       ROUND(SUM(CASE WHEN 订单数 >= 2 THEN 1 ELSE 0 END) / COUNT(*) * 100, 1) AS 复购率,
       ROUND(SUM(消费金额) * 0.1, 2) AS 头部10%用户消费额参考
FROM u;

-- 【任务4-2】消费 TOP10 用户（RFM 的 M 维度）
SELECT o.user_id, u.city, u.user_level,
       ROUND(SUM(oi.quantity * oi.unit_price * oi.discount), 2) AS 累计消费,
       COUNT(DISTINCT o.order_id) AS 订单数,
       MAX(o.order_date) AS 最近购买
FROM orders o
JOIN order_items oi ON o.order_id = oi.order_id
JOIN users u ON o.user_id = u.user_id
WHERE o.status = '已完成'
GROUP BY o.user_id, u.city, u.user_level
ORDER BY 累计消费 DESC LIMIT 10;

-- 【任务5-1】渠道分布与订单状态（数据质量-check）
SELECT channel, COUNT(*) AS 订单数,
       ROUND(COUNT(*) / (SELECT COUNT(*) FROM orders) * 100, 1) AS 占比
FROM orders GROUP BY channel ORDER BY 订单数 DESC;

SELECT status, COUNT(*) AS 订单数,
       ROUND(COUNT(*) / (SELECT COUNT(*) FROM orders) * 100, 1) AS 占比
FROM orders GROUP BY status ORDER BY 订单数 DESC;

-- 【数据质量】检查异常：折扣异常、订单无明细、注册晚于下单
SELECT '无明细订单' AS 检查项, COUNT(*) AS 数量 FROM orders o
  LEFT JOIN order_items oi ON o.order_id = oi.order_id WHERE oi.order_id IS NULL
UNION ALL
SELECT '折扣<0或>1', COUNT(*) FROM order_items WHERE discount <= 0 OR discount > 1
UNION ALL
SELECT '下单早于注册', COUNT(*) FROM orders o JOIN users u ON o.user_id = u.user_id
  WHERE o.order_date < u.register_date;
