# -*- coding: utf-8 -*-
"""
项目一：电商销售数据分析 —— 五项任务全流程
运行：python 02_分析.py
覆盖：①商品销售额统计 ②月度销售趋势 ③商品销量排名 ④用户消费分析 ⑤销售数据可视化
产出：output/ 下 5 张图表 + 5 份结果 CSV + 关键指标.json
"""
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DATA, OUT = BASE / "data", BASE / "output"
OUT.mkdir(exist_ok=True)
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "SimSun"]
plt.rcParams["axes.unicode_minus"] = False
C1, C2 = "#2563eb", "#f59e0b"

products = pd.read_csv(DATA / "products.csv")
users = pd.read_csv(DATA / "users.csv")
orders = pd.read_csv(DATA / "orders.csv", parse_dates=["order_date"])
items = pd.read_csv(DATA / "order_items.csv")

# 只统计已完成订单；销售额 = 数量 × 单价 × 折扣
df = (orders[orders["status"] == "已完成"]
      .merge(items, on="order_id")
      .merge(products, on="product_id")
      .merge(users[["user_id", "register_date", "city", "user_level"]], on="user_id"))
df["revenue"] = (df["quantity"] * df["unit_price"] * df["discount"]).round(2)
df["month"] = df["order_date"].dt.to_period("M").astype(str)

summary = {}
summary["数据口径"] = {
    "订单总数": int(len(orders)),
    "已完成订单数": int((orders["status"] == "已完成").sum()),
    "明细行数": int(len(df)),
    "统计区间": f"{orders.order_date.min().date()} ~ {orders.order_date.max().date()}",
}

# ---------- 任务 1：商品销售额统计 ----------
cat = (df.groupby("category").agg(销售额=("revenue", "sum"), 销量=("quantity", "sum"),
                                  订单数=("order_id", "nunique"))
       .sort_values("销售额", ascending=False).round(2))
cat["占比"] = (cat["销售额"] / cat["销售额"].sum() * 100).round(1)
cat.to_csv(OUT / "01_品类销售额.csv", encoding="utf-8-sig")
total_rev = float(df["revenue"].sum())
order_cnt = int(df["order_id"].nunique())
summary["任务1_销售额"] = {
    "总销售额": round(total_rev, 2), "已完成订单数": order_cnt,
    "客单价": round(total_rev / order_cnt, 2),
    "第一品类": cat.index[0], "第一品类占比": float(cat.iloc[0]["占比"]),
    "品类表": cat.reset_index().to_dict("records"),
}

fig, ax = plt.subplots(figsize=(9, 5))
ax.bar(cat.index, cat["销售额"] / 10000, color=C1)
ax.set_title("各品类销售额（万元）"); ax.set_ylabel("销售额（万元）")
ax.tick_params(axis="x", rotation=20)
for i, v in enumerate(cat["销售额"] / 10000):
    ax.text(i, v, f"{v:.1f}", ha="center", va="bottom", fontsize=9)
fig.tight_layout(); fig.savefig(OUT / "图1_品类销售额.png", dpi=150); plt.close(fig)

# ---------- 任务 2：月度销售趋势 ----------
monthly = (df.groupby("month").agg(销售额=("revenue", "sum"), 订单数=("order_id", "nunique"))
           .sort_index().round(2))
monthly["环比增长率"] = (monthly["销售额"].pct_change() * 100).round(1)
monthly.to_csv(OUT / "02_月度销售趋势.csv", encoding="utf-8-sig")
peak_m = monthly["销售额"].idxmax()
low_m = monthly["销售额"].idxmin()
summary["任务2_月度趋势"] = {
    "峰值月份": peak_m, "峰值销售额": round(float(monthly.loc[peak_m, "销售额"]), 2),
    "谷值月份": low_m, "谷值销售额": round(float(monthly.loc[low_m, "销售额"]), 2),
    "峰谷倍数": round(float(monthly.loc[peak_m, "销售额"] / monthly.loc[low_m, "销售额"]), 2),
    "月度表": monthly.reset_index().to_dict("records"),
}

fig, ax1 = plt.subplots(figsize=(10, 5))
ax1.plot(monthly.index, monthly["销售额"] / 10000, marker="o", color=C1, lw=2, label="销售额")
ax1.set_ylabel("销售额（万元）", color=C1); ax1.tick_params(axis="y", labelcolor=C1)
ax2 = ax1.twinx()
ax2.bar(monthly.index, monthly["订单数"], alpha=0.25, color=C2, label="订单数")
ax2.set_ylabel("订单数", color=C2); ax2.tick_params(axis="y", labelcolor=C2)
ax1.set_title("月度销售趋势：销售额 vs 订单量"); ax1.tick_params(axis="x", rotation=30)
fig.tight_layout(); fig.savefig(OUT / "图2_月度销售趋势.png", dpi=150); plt.close(fig)

# ---------- 任务 3：商品销量排名 ----------
rank_sales = (df.groupby(["product_id", "product_name", "category"])
              .agg(销量=("quantity", "sum"), 销售额=("revenue", "sum"), 下单次数=("order_id", "nunique"))
              .sort_values("销量", ascending=False).round(2))
rank_sales.to_csv(OUT / "03_商品销量排名.csv", encoding="utf-8-sig")
top10 = rank_sales.head(10)
summary["任务3_销量排名"] = {
    "销量第一": top10.index[0][1], "销量第一_件数": int(top10.iloc[0]["销量"]),
    "前十占销量比": round(float(top10["销量"].sum() / df["quantity"].sum() * 100), 1),
    "前十": [{"商品": i[1], "品类": i[2], "销量": int(r["销量"]), "销售额": round(float(r["销售额"]), 2)}
             for i, r in top10.iterrows()],
}

fig, ax = plt.subplots(figsize=(9, 6))
ax.barh(top10.index.get_level_values(1)[::-1], top10["销量"][::-1], color=C2)
ax.set_title("商品销量 TOP10"); ax.set_xlabel("销量（件）")
fig.tight_layout(); fig.savefig(OUT / "图3_商品销量TOP10.png", dpi=150); plt.close(fig)

# ---------- 任务 4：用户消费分析 ----------
user_spend = (df.groupby("user_id").agg(消费金额=("revenue", "sum"), 订单数=("order_id", "nunique"),
                                        购买件数=("quantity", "sum"), 最近购买=("order_date", "max"))
              .sort_values("消费金额", ascending=False).round(2))
user_spend.to_csv(OUT / "04_用户消费分析.csv", encoding="utf-8-sig")
buyers = len(user_spend)
repeat_rate = float((user_spend["订单数"] >= 2).mean() * 100)
# 新用户：下单日与注册日在同一个月；老用户：之后
df["注册月"] = pd.to_datetime(df["register_date"]).dt.to_period("M").astype(str)
new_rev = float(df.loc[df["month"] == df["注册月"], "revenue"].sum())
summary["任务4_用户消费"] = {
    "购买用户数": buyers, "复购率": round(repeat_rate, 1),
    "人均消费": round(float(user_spend["消费金额"].mean()), 2),
    "消费中位数": round(float(user_spend["消费金额"].median()), 2),
    "消费P90": round(float(user_spend["消费金额"].quantile(0.9)), 2),
    "新用户首月贡献占比": round(new_rev / total_rev * 100, 1),
    "头部10%用户贡献占比": round(float(user_spend.head(max(1, buyers // 10))["消费金额"].sum() / total_rev * 100), 1),
    "消费TOP5": [{"用户": i, "消费": round(float(r["消费金额"]), 2), "订单数": int(r["订单数"])}
                 for i, r in user_spend.head(5).iterrows()],
}

fig, ax = plt.subplots(figsize=(9, 5))
ax.hist(user_spend["消费金额"], bins=40, color=C1, edgecolor="white")
ax.axvline(user_spend["消费金额"].median(), color=C2, ls="--", lw=2, label="中位数")
ax.set_title("用户消费金额分布（右偏：少数高价值用户拉高均值）")
ax.set_xlabel("累计消费金额（元）"); ax.set_ylabel("用户数"); ax.legend()
fig.tight_layout(); fig.savefig(OUT / "图4_用户消费分布.png", dpi=150); plt.close(fig)

# ---------- 任务 5：可视化补充（渠道 + 订单状态） ----------
ch = orders.groupby("channel").size().sort_values(ascending=False)
st = orders["status"].value_counts()
fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
axes[0].bar(ch.index, ch.values, color=C1); axes[0].set_title("下单渠道分布")
axes[1].pie(st.values, labels=st.index, autopct="%1.1f%%", colors=["#2563eb", "#f59e0b", "#94a3b8"])
axes[1].set_title("订单状态占比")
fig.tight_layout(); fig.savefig(OUT / "图5_渠道与订单状态.png", dpi=150); plt.close(fig)

summary["任务5_渠道状态"] = {
    "渠道": ch.to_dict(), "状态": st.to_dict(),
    "取消率": round(float(st.get("已取消", 0) / len(orders) * 100), 1),
    "退款率": round(float(st.get("退款", 0) / len(orders) * 100), 1),
}

with open(OUT / "关键指标.json", "w", encoding="utf-8") as f:
    json.dump(summary, f, ensure_ascii=False, indent=2)
print(json.dumps(summary, ensure_ascii=False, indent=2))
