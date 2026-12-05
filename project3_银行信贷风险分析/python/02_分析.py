# -*- coding: utf-8 -*-
"""
项目三：银行零售信贷风险分析 —— 全流程
运行：python 02_分析.py
产出：output/ 下 6 张图表 + 6 份结果 CSV + 关键指标.json

方法：WOE 分箱 + 逻辑回归评分卡（纯 numpy 实现，不依赖 sklearn）
注意：late_60_89 / late_90 属于结果类字段，建模时剔除，避免标签泄漏。
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent.parent
DATA, OUT = BASE / "data", BASE / "output"
OUT.mkdir(exist_ok=True)
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "SimSun"]
plt.rcParams["axes.unicode_minus"] = False
C1, C2, C3 = "#1d4ed8", "#dc2626", "#0f766e"

df = pd.read_csv(DATA / "credit_customers.csv", parse_dates=["open_date"])
df["y"] = df["serious_delinquency"]
N = len(df)
bad_total = int(df["y"].sum())
bad_rate = bad_total / N
outstanding = float(df["loan_balance"].sum())
bad_amount = float((df["loan_balance"] * df["y"]).sum())

summary = {}
summary["0_数据口径"] = {
    "客户数": N,
    "不良客户数": bad_total,
    "整体不良率": round(bad_rate * 100, 2),
    "贷款余额合计": round(outstanding, 2),
    "坏账金额": round(bad_amount, 2),
    "不良金额率": round(bad_amount / outstanding * 100, 2),
    "开户日期区间": f"{df.open_date.min().date()} ~ {df.open_date.max().date()}",
    "平均月收入": round(float(df.monthly_income.mean()), 0),
    "平均负债率": round(float(df.debt_ratio.mean()), 3),
    "平均信用卡使用率": round(float(df.revolving_utilization.mean()), 3),
}

# ---------- 1. 维度不良率 ----------
def rate_table(col):
    t = df.groupby(col)["y"].agg(["count", "sum"])
    t.columns = ["客户数", "不良数"]
    t["不良率"] = (t["不良数"] / t["客户数"] * 100).round(2)
    return t.sort_values("不良率", ascending=False)

prod, occ, city = rate_table("loan_type"), rate_table("occupation"), rate_table("city")
prod.to_csv(OUT / "01_产品不良率.csv", encoding="utf-8-sig")
occ.to_csv(OUT / "01_职业不良率.csv", encoding="utf-8-sig")
city.to_csv(OUT / "01_城市不良率.csv", encoding="utf-8-sig")

summary["1_维度不良率"] = {
    "产品": {k: {"客户数": int(v["客户数"]), "不良率": float(v["不良率"])} for k, v in prod.iterrows()},
    "职业": {k: {"客户数": int(v["客户数"]), "不良率": float(v["不良率"])} for k, v in occ.iterrows()},
    "城市": {k: {"客户数": int(v["客户数"]), "不良率": float(v["不良率"])} for k, v in city.iterrows()},
    "最高产品": prod.index[0], "最高产品不良率": float(prod.iloc[0]["不良率"]),
    "最低产品": prod.index[-1], "最低产品不良率": float(prod.iloc[-1]["不良率"]),
    "产品极差倍数": round(float(prod.iloc[0]["不良率"] / prod.iloc[-1]["不良率"]), 2),
}

fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
axes[0].barh(prod.index[::-1], prod["不良率"][::-1], color=C1)
axes[0].axvline(bad_rate * 100, color=C2, ls="--", lw=1.5, label=f"整体 {bad_rate*100:.2f}%")
axes[0].set_title("各产品不良率"); axes[0].set_xlabel("不良率（%）"); axes[0].legend()
for i, v in enumerate(prod["不良率"][::-1]):
    axes[0].text(v, i, f" {v:.2f}%", va="center", fontsize=9)
axes[1].barh(occ.index[::-1], occ["不良率"][::-1], color=C3)
axes[1].axvline(bad_rate * 100, color=C2, ls="--", lw=1.5, label=f"整体 {bad_rate*100:.2f}%")
axes[1].set_title("各职业不良率"); axes[1].set_xlabel("不良率（%）"); axes[1].legend()
for i, v in enumerate(occ["不良率"][::-1]):
    axes[1].text(v, i, f" {v:.2f}%", va="center", fontsize=9)
fig.tight_layout(); fig.savefig(OUT / "图1_产品与职业不良率.png", dpi=150); plt.close(fig)

# ---------- 2. WOE 分箱 + IV ----------
NUM = ["age", "monthly_income", "credit_limit", "loan_balance",
       "debt_ratio", "revolving_utilization", "account_age_months"]
CAT = ["city", "occupation", "loan_type", "dependents", "real_estate_loans", "late_30_59"]
FEATURES = NUM + CAT

# 业务阈值分箱：等频分箱会把「负债率 0.65」「使用率 0.85」这类风险拐点抹平
BINS = {
    "age": [0, 25, 30, 35, 45, 55, 100],
    "monthly_income": [0, 5000, 8000, 12000, 20000, 1e9],
    "credit_limit": [0, 10000, 20000, 40000, 80000, 1e9],
    "loan_balance": [0, 5000, 15000, 30000, 60000, 1e9],
    "debt_ratio": [0, 0.3, 0.5, 0.65, 0.85, 1.2, 2.0],
    "revolving_utilization": [0, 0.3, 0.5, 0.7, 0.85, 1.0, 1.5],
    "account_age_months": [0, 12, 24, 48, 84, 200],
}

def woe_table(col, is_cat):
    if is_cat:
        key = df[col].astype(str)
    elif col in BINS:
        key = pd.cut(df[col], BINS[col], include_lowest=True)
    else:
        key = pd.qcut(df[col], 5, duplicates="drop")
    g = df.groupby(key, observed=True)["y"].agg(["count", "sum"])
    g.columns = ["客户数", "不良数"]
    g["好客户数"] = g["客户数"] - g["不良数"]
    # 平滑，避免某箱 0 不良导致 WOE 无穷
    g["不良数_p"] = g["不良数"].clip(lower=0.5)
    g["好客户数_p"] = g["好客户数"].clip(lower=0.5)
    g["不良率"] = (g["不良数"] / g["客户数"] * 100).round(2)
    bad_pct = g["不良数_p"] / g["不良数_p"].sum()
    good_pct = g["好客户数_p"] / g["好客户数_p"].sum()
    g["WOE"] = np.log(good_pct / bad_pct).round(4)
    g["IV贡献"] = ((good_pct - bad_pct) * g["WOE"]).round(4)
    return key, g

woe_maps, iv_rows, detail_rows = {}, [], []
for col in FEATURES:
    is_cat = col in CAT
    key, g = woe_table(col, is_cat)
    woe_maps[col] = g["WOE"]
    df[col + "_woe"] = key.map(g["WOE"]).astype(float)
    iv = float(g["IV贡献"].sum())
    iv_rows.append({"变量": col, "类型": "类别" if is_cat else "连续",
                    "IV": round(iv, 4), "分箱数": len(g)})
    for idx, r in g.iterrows():
        detail_rows.append({"变量": col, "分箱": str(idx), "客户数": int(r["客户数"]),
                            "不良率": float(r["不良率"]), "WOE": float(r["WOE"]),
                            "IV贡献": float(r["IV贡献"])})

iv_df = pd.DataFrame(iv_rows).sort_values("IV", ascending=False).reset_index(drop=True)
iv_df.to_csv(OUT / "02_变量IV.csv", index=False, encoding="utf-8-sig")
pd.DataFrame(detail_rows).to_csv(OUT / "05_评分卡分箱明细.csv", index=False, encoding="utf-8-sig")
summary["2_变量IV"] = {
    "变量IV": iv_df.to_dict("records"),
    "强变量数": int((iv_df["IV"] >= 0.1).sum()),
    "最强变量": iv_df.iloc[0]["变量"], "最强IV": float(iv_df.iloc[0]["IV"]),
}

fig, ax = plt.subplots(figsize=(9, 5.5))
d = iv_df.sort_values("IV")
colors = [C2 if v >= 0.1 else ("#f59e0b" if v >= 0.02 else "#94a3b8") for v in d["IV"]]
ax.barh(d["变量"], d["IV"], color=colors)
ax.axvline(0.1, color=C1, ls="--", lw=1.2, label="IV=0.1（强预测力）")
ax.set_title("变量预测力排序（IV 值）"); ax.set_xlabel("IV")
for i, v in enumerate(d["IV"]):
    ax.text(v, i, f" {v:.3f}", va="center", fontsize=9)
ax.legend()
fig.tight_layout(); fig.savefig(OUT / "图2_变量IV排序.png", dpi=150); plt.close(fig)

# ---------- 3. 逻辑回归评分卡（纯 numpy） ----------
def sigmoid(x):
    return 1 / (1 + np.exp(-np.clip(x, -30, 30)))

def fit_logistic(X, y, lr=0.5, epochs=6000, l2=1e-3):
    n, p = X.shape
    w, b = np.zeros(p), 0.0
    for _ in range(epochs):
        pred = sigmoid(X @ w + b)
        w -= lr * (X.T @ (pred - y) / n + l2 * w)
        b -= lr * float(np.mean(pred - y))
    return w, b

def auc_score(y, score):
    order = np.argsort(score, kind="mergesort")
    ranks = np.empty(len(score), dtype=float)
    ranks[order] = np.arange(1, len(score) + 1)
    n1, n0 = int(y.sum()), int(len(y) - y.sum())
    return float((ranks[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))

rng = np.random.default_rng(7)
idx = rng.permutation(N)
cut = int(N * 0.7)
tr, te = idx[:cut], idx[cut:]
X = df[[c + "_woe" for c in FEATURES]].values
y = df["y"].values.astype(float)

w, b = fit_logistic(X[tr], y[tr])
p_tr = sigmoid(X[tr] @ w + b)
p_te = sigmoid(X[te] @ w + b)
auc_tr, auc_te = auc_score(y[tr], p_tr), auc_score(y[te], p_te)

# 评分映射：600 分对应好坏比 50:1，PDO=20
factor = 20 / np.log(2)
offset = 600 - factor * np.log(50)
p_all = sigmoid(X @ w + b)
score = np.clip(offset + factor * np.log((1 - p_all) / np.clip(p_all, 1e-6, 1 - 1e-6)), 300, 850)
df["p_bad"] = p_all
df["score"] = score.round(0)

df["grade"] = pd.qcut(df["score"], 5, labels=["E（高风险）", "D", "C", "B", "A（低风险）"])

summary["3_模型"] = {
    "训练集AUC": round(auc_tr, 4), "测试集AUC": round(auc_te, 4),
    "训练集样本": int(len(tr)), "测试集样本": int(len(te)),
    "特征数": len(FEATURES), "移除的泄漏字段": ["late_60_89", "late_90"],
    "评分区间": [int(df.score.min()), int(df.score.max())],
    "逻辑回归系数": {f: round(float(wi), 4) for f, wi in zip(FEATURES, w)},
    "截距": round(float(b), 4),
}

# 泄漏对照实验：把 late_90 放回特征，AUC 会虚高多少？
_, g90 = woe_table("late_90", True)
df["late_90_woe"] = df["late_90"].astype(str).map(g90["WOE"]).astype(float)
X_leak = df[[c + "_woe" for c in FEATURES] + ["late_90_woe"]].values
w_leak, b_leak = fit_logistic(X_leak[tr], y[tr])
auc_leak = auc_score(y[te], sigmoid(X_leak[te] @ w_leak + b_leak))
summary["3_模型"]["加入late_90后的测试AUC"] = round(auc_leak, 4)
summary["3_模型"]["泄漏带来的AUC虚高"] = round(auc_leak - auc_te, 4)

# ---------- 4. 分层结果 ----------
lay = df.groupby("grade", observed=True).apply(
    lambda g: pd.Series({
        "客户数": len(g),
        "不良数": int(g["y"].sum()),
        "不良率": round(g["y"].mean() * 100, 2),
        "贷款余额": round(g["loan_balance"].sum(), 2),
        "坏账金额": round((g["loan_balance"] * g["y"]).sum(), 2),
        "平均评分": round(g["score"].mean(), 0),
    }), include_groups=False).reset_index()

lay["人数占比"] = (lay["客户数"] / N * 100).round(1)
lay["余额占比"] = (lay["贷款余额"] / outstanding * 100).round(1)
lay["坏账金额占比"] = (lay["坏账金额"] / bad_amount * 100).round(1)
lay["Lift"] = (lay["不良率"] / (bad_rate * 100)).round(2)

# 累计捕获率（从高风险到低风险）
lay["累计坏账捕获率"] = lay["坏账金额占比"].cumsum().round(1)
lay["累计人数占比"] = lay["人数占比"].cumsum().round(1)
lay.to_csv(OUT / "03_评分分层.csv", index=False, encoding="utf-8-sig")

high = lay[lay["grade"] == "E（高风险）"].iloc[0]
top2 = lay[lay["grade"].isin(["E（高风险）", "D"])]
summary["4_分层"] = {
    "分层表": lay.to_dict("records"),
    "最高风险档": "E（高风险）",
    "最高档人数占比": float(high["人数占比"]),
    "最高档坏账金额占比": float(high["坏账金额占比"]),
    "最高档不良率": float(high["不良率"]),
    "最高档Lift": float(high["Lift"]),
    "最差两档人数占比": round(float(top2["人数占比"].sum()), 1),
    "最差两档坏账金额占比": round(float(top2["坏账金额占比"].sum()), 1),
    "最低风险档不良率": float(lay[lay["grade"] == "A（低风险）"].iloc[0]["不良率"]),
}

fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.8))
axes[0].hist(df["score"], bins=50, color=C1, edgecolor="white")
axes[0].set_title("客户评分分布"); axes[0].set_xlabel("评分"); axes[0].set_ylabel("客户数")
lv = lay["grade"].astype(str).tolist()
axes[1].bar(lv, lay["不良率"], color=["#991b1b", "#dc2626", "#f59e0b", "#65a30d", "#15803d"])
axes[1].axhline(bad_rate * 100, color="#334155", ls="--", lw=1.2, label=f"整体 {bad_rate*100:.2f}%")
axes[1].set_title("各评分档不良率"); axes[1].set_ylabel("不良率（%）")
axes[1].tick_params(axis="x", rotation=15); axes[1].legend()
for i, v in enumerate(lay["不良率"]):
    axes[1].text(i, v, f"{v:.1f}%", ha="center", va="bottom", fontsize=9)
fig.tight_layout(); fig.savefig(OUT / "图3_评分分布与分档不良率.png", dpi=150); plt.close(fig)

fig, ax1 = plt.subplots(figsize=(9.5, 5))
x = np.arange(len(lay))
ax1.bar(x - 0.2, lay["人数占比"], width=0.4, color="#93c5fd", label="人数占比")
ax1.bar(x + 0.2, lay["坏账金额占比"], width=0.4, color=C2, label="坏账金额占比")
ax1.set_xticks(x); ax1.set_xticklabels(lv, rotation=12)
ax1.set_ylabel("占比（%）"); ax1.set_title("最高风险档：人少、坏账多")
for i in range(len(lay)):
    ax1.text(i - 0.2, lay["人数占比"][i], f"{lay['人数占比'][i]:.0f}%", ha="center", va="bottom", fontsize=8.5)
    ax1.text(i + 0.2, lay["坏账金额占比"][i], f"{lay['坏账金额占比'][i]:.0f}%", ha="center", va="bottom", fontsize=8.5)
ax2 = ax1.twinx()
ax2.plot(x, lay["累计坏账捕获率"], color="#111827", marker="o", lw=2, label="累计捕获率")
ax2.set_ylabel("累计坏账捕获率（%）"); ax2.set_ylim(0, 105)
handles = [Patch(color="#93c5fd", label="人数占比"),
           Patch(color=C2, label="坏账金额占比"),
           Line2D([0], [0], color="#111827", marker="o", lw=2, label="累计捕获率")]
ax1.legend(handles=handles, loc="upper right", fontsize=9)
fig.tight_layout(); fig.savefig(OUT / "图4_分档坏账占比与捕获率.png", dpi=150); plt.close(fig)

# ---------- 5. 账龄与开户批次 ----------
df["age_band"] = pd.cut(df["account_age_months"], [0, 12, 24, 36, 60, 120],
                        labels=["3-12月", "13-24月", "25-36月", "37-60月", "61-120月"])
age_tab = df.groupby("age_band", observed=True)["y"].agg(["count", "sum"])
age_tab.columns = ["客户数", "不良数"]
age_tab["不良率"] = (age_tab["不良数"] / age_tab["客户数"] * 100).round(2)
age_tab.to_csv(OUT / "04_账龄分析.csv", encoding="utf-8-sig")

df["open_year"] = df["open_date"].dt.year
yr_tab = df.groupby("open_year")["y"].agg(["count", "sum"])
yr_tab.columns = ["客户数", "不良数"]
yr_tab["不良率"] = (yr_tab["不良数"] / yr_tab["客户数"] * 100).round(2)
yr_tab["平均账龄"] = df.groupby("open_year")["account_age_months"].mean().round(0)
yr_tab.to_csv(OUT / "04_开户批次分析.csv", encoding="utf-8-sig")

summary["5_账龄与批次"] = {
    "账龄表": [{"账龄": str(i), "客户数": int(r["客户数"]), "不良率": float(r["不良率"])}
               for i, r in age_tab.iterrows()],
    "开户年份表": [{"年份": int(i), "客户数": int(r["客户数"]), "不良率": float(r["不良率"]),
                    "平均账龄": float(r["平均账龄"])} for i, r in yr_tab.iterrows()],
    "账龄最长组不良率": float(age_tab.iloc[-1]["不良率"]),
    "账龄最短组不良率": float(age_tab.iloc[0]["不良率"]),
}

fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.6))
axes[0].plot([str(i) for i in age_tab.index], age_tab["不良率"], marker="o", color=C1, lw=2)
axes[0].axhline(bad_rate * 100, color=C2, ls="--", lw=1.2, label=f"整体 {bad_rate*100:.2f}%")
axes[0].set_title("账龄与不良率：先升后降（暴露 + 筛选效应）"); axes[0].set_ylabel("不良率（%）")
axes[0].tick_params(axis="x", rotation=15); axes[0].legend()
for i, v in enumerate(age_tab["不良率"]):
    axes[0].text(i, v, f"{v:.1f}%", ha="center", va="bottom", fontsize=9)
axes[1].bar([str(i) for i in yr_tab.index], yr_tab["不良率"], color=C3)
axes[1].axhline(bad_rate * 100, color=C2, ls="--", lw=1.2, label=f"整体 {bad_rate*100:.2f}%")
axes[1].set_title("各开户批次不良率"); axes[1].set_ylabel("不良率（%）")
axes[1].tick_params(axis="x", rotation=45); axes[1].legend()
fig.tight_layout(); fig.savefig(OUT / "图5_账龄与开户批次.png", dpi=150); plt.close(fig)

# ---------- 6. 关键变量与不良率关系 ----------
def band_rate(col, bins=5, labels=None):
    b = pd.qcut(df[col], bins, duplicates="drop")
    t = df.groupby(b, observed=True)["y"].agg(["count", "mean"])
    t["不良率"] = (t["mean"] * 100).round(2)
    return t

dr = band_rate("debt_ratio")
ru = band_rate("revolving_utilization")
inc = band_rate("monthly_income")

fig, ax = plt.subplots(figsize=(9.5, 5))
ax.plot(range(len(dr)), dr["不良率"], marker="o", color=C2, lw=2, label="负债率分箱")
ax.plot(range(len(ru)), ru["不良率"], marker="s", color=C1, lw=2, label="信用卡使用率分箱")
ax.plot(range(len(inc)), inc["不良率"], marker="^", color=C3, lw=2, label="月收入分箱（低→高）")
ax.set_xticks(range(max(len(dr), len(ru), len(inc))))
ax.set_xticklabels([f"第{i+1}档" for i in range(max(len(dr), len(ru), len(inc)))])
ax.set_title("三个核心变量：分箱越靠右，不良率怎么变")
ax.set_ylabel("不良率（%）"); ax.legend(); ax.grid(alpha=0.25)
fig.tight_layout(); fig.savefig(OUT / "图6_核心变量与不良率.png", dpi=150); plt.close(fig)

summary["6_核心变量"] = {
    "负债率分箱": [{"区间": str(i), "不良率": float(r["不良率"])} for i, r in dr.iterrows()],
    "信用卡使用率分箱": [{"区间": str(i), "不良率": float(r["不良率"])} for i, r in ru.iterrows()],
    "收入分箱": [{"区间": str(i), "不良率": float(r["不良率"])} for i, r in inc.iterrows()],
    "负债率最高档不良率": float(dr.iloc[-1]["不良率"]),
    "负债率最低档不良率": float(dr.iloc[0]["不良率"]),
    "使用率最高档不良率": float(ru.iloc[-1]["不良率"]),
    "使用率最低档不良率": float(ru.iloc[0]["不良率"]),
}

# 客户级评分结果，便于 Excel / SQL 复核
df[["customer_id", "score", "grade", "p_bad", "loan_balance", "y"]].rename(
    columns={"p_bad": "预测违约概率", "y": "实际违约"}).to_csv(
    OUT / "06_客户评分结果.csv", index=False, encoding="utf-8-sig")

with open(OUT / "关键指标.json", "w", encoding="utf-8") as f:
    json.dump(summary, f, ensure_ascii=False, indent=2)

print(json.dumps({
    "整体不良率": summary["0_数据口径"]["整体不良率"],
    "测试AUC": summary["3_模型"]["测试集AUC"],
    "最强变量": summary["2_变量IV"]["最强变量"],
    "最强IV": summary["2_变量IV"]["最强IV"],
    "E档人数占比": summary["4_分层"]["最高档人数占比"],
    "E档坏账占比": summary["4_分层"]["最高档坏账金额占比"],
    "E档Lift": summary["4_分层"]["最高档Lift"],
    "最差两档坏账占比": summary["4_分层"]["最差两档坏账金额占比"],
}, ensure_ascii=False, indent=2))
print("\n分层表：")
print(lay[["grade", "客户数", "人数占比", "不良率", "坏账金额占比", "Lift", "累计坏账捕获率"]].to_string(index=False))
