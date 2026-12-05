-- ============================================================
-- 项目三：银行零售信贷风险分析 —— 分析查询（MySQL 8）
-- 每组查询都与 python/02_分析.py 的输出对应，可互相核对
-- ============================================================
USE bank_risk;

-- ------------------------------------------------------------
-- 1. 总体不良率与不良金额率
--    不良率 = 不良客户数 / 客户数；不良金额率 = 不良客户余额 / 总余额
-- ------------------------------------------------------------
SELECT
    COUNT(*)                                            AS 客户数,
    SUM(serious_delinquency)                            AS 不良客户数,
    ROUND(SUM(serious_delinquency) / COUNT(*) * 100, 2) AS 不良率,
    SUM(loan_balance)                                   AS 贷款余额,
    SUM(loan_balance * serious_delinquency)             AS 坏账金额,
    ROUND(SUM(loan_balance * serious_delinquency) / SUM(loan_balance) * 100, 2) AS 不良金额率
FROM credit_customers;

-- ------------------------------------------------------------
-- 2. 各产品不良率（对应图1左）
-- ------------------------------------------------------------
SELECT
    loan_type                                AS 产品,
    COUNT(*)                                 AS 客户数,
    SUM(serious_delinquency)                 AS 不良数,
    ROUND(AVG(serious_delinquency) * 100, 2) AS 不良率,
    ROUND(AVG(loan_balance), 0)              AS 平均余额
FROM credit_customers
GROUP BY loan_type
ORDER BY 不良率 DESC;

-- ------------------------------------------------------------
-- 3. 各职业不良率（对应图1右）
-- ------------------------------------------------------------
SELECT
    occupation                               AS 职业,
    COUNT(*)                                 AS 客户数,
    ROUND(AVG(serious_delinquency) * 100, 2) AS 不良率,
    ROUND(AVG(monthly_income), 0)            AS 平均月收入
FROM credit_customers
GROUP BY occupation
ORDER BY 不良率 DESC;

-- ------------------------------------------------------------
-- 4. 各城市不良率 + 窗口函数排名
--    注意：城市间差异很小（IV 仅 0.003），不足以作为风控变量
-- ------------------------------------------------------------
SELECT
    city                                     AS 城市,
    COUNT(*)                                 AS 客户数,
    ROUND(AVG(serious_delinquency) * 100, 2) AS 不良率,
    RANK() OVER (ORDER BY AVG(serious_delinquency) DESC) AS 不良率排名,
    ROUND(AVG(serious_delinquency) * 100
          - (SELECT AVG(serious_delinquency) * 100 FROM credit_customers), 2) AS 高于整体
FROM credit_customers
GROUP BY city
ORDER BY 不良率 DESC;

-- ------------------------------------------------------------
-- 5. 负债率分档（业务阈值 0.65 / 0.85，对应图6红线）
-- ------------------------------------------------------------
SELECT
    CASE
        WHEN debt_ratio < 0.30 THEN '1. <30%'
        WHEN debt_ratio < 0.50 THEN '2. 30%-50%'
        WHEN debt_ratio < 0.65 THEN '3. 50%-65%'
        WHEN debt_ratio < 0.85 THEN '4. 65%-85%'
        WHEN debt_ratio < 1.20 THEN '5. 85%-120%'
        ELSE '6. >120%'
    END                                      AS 负债率档,
    COUNT(*)                                 AS 客户数,
    ROUND(AVG(serious_delinquency) * 100, 2) AS 不良率
FROM credit_customers
GROUP BY 负债率档
ORDER BY 负债率档;

-- ------------------------------------------------------------
-- 6. 信用卡使用率分档（阈值 0.70 / 0.85，对应图6蓝线）
-- ------------------------------------------------------------
SELECT
    CASE
        WHEN revolving_utilization < 0.30 THEN '1. <30%'
        WHEN revolving_utilization < 0.50 THEN '2. 30%-50%'
        WHEN revolving_utilization < 0.70 THEN '3. 50%-70%'
        WHEN revolving_utilization < 0.85 THEN '4. 70%-85%'
        WHEN revolving_utilization < 1.00 THEN '5. 85%-100%'
        ELSE '6. >100%（超额度）'
    END                                      AS 使用率档,
    COUNT(*)                                 AS 客户数,
    ROUND(AVG(serious_delinquency) * 100, 2) AS 不良率
FROM credit_customers
GROUP BY 使用率档
ORDER BY 使用率档;

-- ------------------------------------------------------------
-- 7. 收入分档（验证“收入越高越安全”是否成立）
-- ------------------------------------------------------------
SELECT
    CASE
        WHEN monthly_income < 5000  THEN '1. <5千'
        WHEN monthly_income < 8000  THEN '2. 5-8千'
        WHEN monthly_income < 12000 THEN '3. 8千-1.2万'
        WHEN monthly_income < 20000 THEN '4. 1.2-2万'
        ELSE '5. >2万'
    END                                      AS 收入档,
    COUNT(*)                                 AS 客户数,
    ROUND(AVG(serious_delinquency) * 100, 2) AS 不良率
FROM credit_customers
GROUP BY 收入档
ORDER BY 收入档;

-- ------------------------------------------------------------
-- 8. 账龄分档（对应图5左：暴露时间越长，不良率越高）
-- ------------------------------------------------------------
SELECT
    CASE
        WHEN account_age_months <= 12  THEN '1. 1年以内'
        WHEN account_age_months <= 24  THEN '2. 1-2年'
        WHEN account_age_months <= 36  THEN '3. 2-3年'
        WHEN account_age_months <= 60  THEN '4. 3-5年'
        ELSE '5. 5年以上'
    END                                      AS 账龄档,
    COUNT(*)                                 AS 客户数,
    ROUND(AVG(serious_delinquency) * 100, 2) AS 不良率,
    ROUND(AVG(account_age_months), 0)        AS 平均账龄月
FROM credit_customers
GROUP BY 账龄档
ORDER BY 账龄档;

-- ------------------------------------------------------------
-- 9. 开户批次（Vintage）：老批次暴露时间长，不良率高属正常
-- ------------------------------------------------------------
SELECT
    YEAR(open_date)                          AS 开户年份,
    COUNT(*)                                 AS 客户数,
    ROUND(AVG(serious_delinquency) * 100, 2) AS 不良率,
    ROUND(AVG(account_age_months), 0)        AS 平均账龄月
FROM credit_customers
GROUP BY YEAR(open_date)
ORDER BY 开户年份;

-- ------------------------------------------------------------
-- 10. 产品 × 负债率 交叉分析（找“高风险组合”）
-- ------------------------------------------------------------
SELECT
    loan_type                                AS 产品,
    CASE WHEN debt_ratio >= 0.65 THEN '高负债' ELSE '正常负债' END AS 负债档,
    COUNT(*)                                 AS 客户数,
    ROUND(AVG(serious_delinquency) * 100, 2) AS 不良率
FROM credit_customers
GROUP BY loan_type, 负债档
ORDER BY 不良率 DESC;

-- ------------------------------------------------------------
-- 11. 评分卡分层汇总（对应图3右、图4）
--     坏账金额占比 = 本档坏账 / 全部坏账；Lift = 本档不良率 / 整体不良率
-- ------------------------------------------------------------
WITH total AS (
    SELECT SUM(loan_balance * actual_bad) AS all_bad,
           AVG(actual_bad)                AS all_rate
    FROM credit_scores
)
SELECT
    s.grade                                                   AS 风险等级,
    COUNT(*)                                                  AS 客户数,
    ROUND(COUNT(*) / (SELECT COUNT(*) FROM credit_scores) * 100, 1) AS 人数占比,
    ROUND(AVG(s.actual_bad) * 100, 2)                         AS 不良率,
    SUM(s.loan_balance * s.actual_bad)                        AS 坏账金额,
    ROUND(SUM(s.loan_balance * s.actual_bad) / t.all_bad * 100, 1) AS 坏账金额占比,
    ROUND(AVG(s.actual_bad) / t.all_rate, 2)                  AS Lift
FROM credit_scores s CROSS JOIN total t
GROUP BY s.grade, t.all_bad, t.all_rate
ORDER BY 不良率 DESC;

-- ------------------------------------------------------------
-- 12. 最差 10% 客户画像：和其余客户对比，看差异在哪
-- ------------------------------------------------------------
WITH ranked AS (
    SELECT c.*, s.score,
           NTILE(10) OVER (ORDER BY s.score) AS 十分位
    FROM credit_customers c
    JOIN credit_scores s ON s.customer_id = c.customer_id
)
SELECT
    CASE WHEN 十分位 = 1 THEN '最差10%' ELSE '其余90%' END AS 客群,
    COUNT(*)                                     AS 客户数,
    ROUND(AVG(age), 1)                           AS 平均年龄,
    ROUND(AVG(monthly_income), 0)                AS 平均月收入,
    ROUND(AVG(debt_ratio), 3)                    AS 平均负债率,
    ROUND(AVG(revolving_utilization), 3)         AS 平均使用率,
    ROUND(AVG(late_30_59), 2)                    AS 平均逾期次数,
    ROUND(AVG(real_estate_loans) * 100, 1)       AS 有房贷占比,
    ROUND(AVG(serious_delinquency) * 100, 2)     AS 不良率
FROM ranked
GROUP BY 客群;

-- ------------------------------------------------------------
-- 13. 可执行名单：高风险 + 高余额，优先降额/催收
--     业务资源有限时，先处理这批人
-- ------------------------------------------------------------
SELECT
    c.customer_id,
    c.city,
    c.loan_type,
    c.loan_balance,
    c.debt_ratio,
    c.revolving_utilization,
    c.late_30_59,
    s.score,
    ROUND(s.pred_pd * 100, 1) AS 预测违约概率
FROM credit_customers c
JOIN credit_scores s ON s.customer_id = c.customer_id
WHERE s.grade = 'E（高风险）'
  AND c.loan_balance >= 50000
ORDER BY c.loan_balance DESC
LIMIT 50;

-- ------------------------------------------------------------
-- 14. 标签泄漏演示：late_90 看起来“极准”，但它是结果不是原因
--     如果拿它做特征，模型上线后毫无预测价值
-- ------------------------------------------------------------
SELECT
    CASE WHEN late_90 >= 1 THEN '曾逾期90天以上' ELSE '无90天以上逾期' END AS 分组,
    COUNT(*)                                 AS 客户数,
    ROUND(AVG(serious_delinquency) * 100, 2) AS 未来不良率
FROM credit_customers
GROUP BY 分组;

-- ------------------------------------------------------------
-- 15. 单变量快速扫描：找出与不良率最相关的数值字段
--     （正式做法是算 IV，这里用相关系数快速看方向）
-- ------------------------------------------------------------
SELECT
    'debt_ratio'            AS 变量, ROUND(CORR(debt_ratio, serious_delinquency), 4)            AS 相关系数 FROM credit_customers
UNION ALL SELECT 'revolving_utilization', ROUND(CORR(revolving_utilization, serious_delinquency), 4) FROM credit_customers
UNION ALL SELECT 'late_30_59',            ROUND(CORR(late_30_59, serious_delinquency), 4)            FROM credit_customers
UNION ALL SELECT 'monthly_income',        ROUND(CORR(monthly_income, serious_delinquency), 4)        FROM credit_customers
UNION ALL SELECT 'age',                   ROUND(CORR(age, serious_delinquency), 4)                   FROM credit_customers
UNION ALL SELECT 'account_age_months',    ROUND(CORR(account_age_months, serious_delinquency), 4)    FROM credit_customers
ORDER BY ABS(相关系数) DESC;
