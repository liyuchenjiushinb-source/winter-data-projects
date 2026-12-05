# -*- coding: utf-8 -*-
"""
项目三：银行零售信贷风险分析 —— 数据生成
运行：python 01_生成数据.py
产出：data/credit_customers.csv、data/credit.db（表 credit_customers）

设计说明（重要）：
1. 目标变量 serious_delinquency 定义为「未来 12 个月内是否发生 90 天以上逾期」。
2. late_30_59 / late_60_89 / late_90 是「观察期内已发生的逾期次数」，属于结果类字段。
   它们与目标高度相关，但由同一个潜在风险因子驱动、并非直接决定目标——
   这正是真实风控建模里最典型的「标签泄漏」陷阱，报告里会专门讲。
3. 所有特征都带业务方向：负债率高、信用卡刷爆、收入低、年轻、无房产 → 风险高。
"""
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data"
DATA.mkdir(exist_ok=True)
rng = np.random.default_rng(42)

N = 15000
AS_OF = pd.Timestamp("2026-11-30")

CITIES = ["石家庄", "邢台", "保定", "唐山", "邯郸", "沧州"]
CITY_P = [0.28, 0.18, 0.15, 0.14, 0.13, 0.12]
OCCS = ["企业职员", "个体经营", "公务员/事业", "自由职业", "教师/医生"]
OCC_P = [0.38, 0.22, 0.12, 0.15, 0.13]
LOANS = ["消费贷", "经营贷", "房贷", "信用卡分期"]
LOAN_P = [0.42, 0.24, 0.18, 0.16]

age = np.clip(rng.normal(38, 9, N), 21, 68).round().astype(int)
city = rng.choice(CITIES, N, p=CITY_P)
occupation = rng.choice(OCCS, N, p=OCC_P)
loan_type = rng.choice(LOANS, N, p=LOAN_P)

# 收入：对数正态；个体经营波动更大
income = rng.lognormal(np.log(8000), 0.45, N)
income *= np.where(occupation == "个体经营", rng.lognormal(0, 0.3, N), 1.0)
monthly_income = (np.clip(income, 2500, 40000) / 100).round() * 100

# 授信额度：收入的 1.2—3.5 倍
credit_limit = (np.clip(monthly_income * rng.uniform(1.2, 3.5, N), 5000, 200000) / 1000).round() * 1000

# 当前贷款余额：额度的 beta 分布
loan_balance = (credit_limit * rng.beta(2, 2.6, N) / 100).round() * 100

debt_ratio = np.clip(rng.beta(2, 2.2, N) * 1.15 + 0.04, 0.03, 1.6).round(3)
revolving = np.clip(rng.beta(1.8, 2.0, N) * 1.15, 0.0, 1.3).round(3)
dependents = rng.choice([0, 1, 2, 3, 4, 5], N, p=[0.27, 0.34, 0.23, 0.10, 0.04, 0.02])
real_estate = rng.choice([0, 1], N, p=[0.62, 0.38])
account_age = rng.integers(3, 121, N)
open_date = AS_OF - pd.to_timedelta(account_age * 30 + rng.integers(0, 30, N), unit="D")

# ---------- 潜在风险因子 ----------
# 业务方向：负债率高/刷爆卡/收入低/年轻/多家属/无房产 → 风险上升
z = (-0.55
     + 1.25 * (debt_ratio > 0.65)
     + 1.15 * (revolving > 0.85)
     - 0.000045 * (monthly_income - 8000)
     - 0.013 * (age - 38)
     + 0.28 * (dependents >= 3)
     - 0.32 * real_estate
     + np.where(loan_type == "经营贷", 0.38, 0)
     + np.where(loan_type == "信用卡分期", 0.25, 0)
     + np.where(loan_type == "房贷", -0.45, 0)
     + np.where(occupation == "自由职业", 0.22, 0)
     + np.where(occupation == "公务员/事业", -0.30, 0)
     + rng.normal(0, 0.58, N))

# 观察期内的逾期行为（与 z 相关，但不完全决定未来违约）
late_30_59 = np.clip(rng.poisson(np.exp(-1.10 + 0.55 * z), N), 0, 8)
late_60_89 = np.clip(rng.poisson(np.exp(-2.50 + 0.60 * z), N), 0, 5)
late_90 = np.clip(rng.poisson(np.exp(-3.40 + 0.65 * z), N), 0, 4)

# 未来 12 个月是否严重逾期（曾逾期 90 天以上的客户再犯概率显著更高）
logit = -3.45 + 1.00 * z + 0.30 * late_30_59 + 0.55 * np.minimum(late_90, 2)
p_bad = 1 / (1 + np.exp(-logit))
serious = rng.binomial(1, p_bad)

df = pd.DataFrame({
    "customer_id": [f"C{i:06d}" for i in range(1, N + 1)],
    "open_date": open_date.strftime("%Y-%m-%d"),
    "city": city,
    "occupation": occupation,
    "age": age,
    "monthly_income": monthly_income.astype(int),
    "loan_type": loan_type,
    "credit_limit": credit_limit.astype(int),
    "loan_balance": loan_balance.astype(int),
    "debt_ratio": debt_ratio,
    "revolving_utilization": revolving,
    "late_30_59": late_30_59.astype(int),
    "late_60_89": late_60_89.astype(int),
    "late_90": late_90.astype(int),
    "dependents": dependents.astype(int),
    "real_estate_loans": real_estate.astype(int),
    "account_age_months": account_age.astype(int),
    "serious_delinquency": serious.astype(int),
})

df.to_csv(DATA / "credit_customers.csv", index=False, encoding="utf-8-sig")

con = sqlite3.connect(DATA / "credit.db")
df.to_sql("credit_customers", con, if_exists="replace", index=False)
con.close()

bad_rate = df["serious_delinquency"].mean() * 100
print(f"客户数：{len(df):,}")
print(f"整体不良率：{bad_rate:.2f}%")
print(f"逾期30-59天均值：{df.late_30_59.mean():.3f}")
print(f"逾期60-89天均值：{df.late_60_89.mean():.3f}")
print(f"逾期90天以上均值：{df.late_90.mean():.3f}")
print(f"平均月收入：{df.monthly_income.mean():.0f} 元")
print(f"平均负债率：{df.debt_ratio.mean():.3f}")
print(f"平均授信额度：{df.credit_limit.mean():.0f} 元")
print(f"开户日期区间：{df.open_date.min()} ~ {df.open_date.max()}")
print("\n各产品不良率：")
print(df.groupby("loan_type")["serious_delinquency"].agg(["mean", "size"]).assign(
    不良率=lambda x: (x["mean"] * 100).round(2))[["size", "不良率"]].to_string())
print("\n各城市不良率：")
print(df.groupby("city")["serious_delinquency"].agg(["mean", "size"]).assign(
    不良率=lambda x: (x["mean"] * 100).round(2))[["size", "不良率"]].to_string())
