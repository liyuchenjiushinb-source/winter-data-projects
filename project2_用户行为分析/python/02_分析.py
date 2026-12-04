# -*- coding: utf-8 -*-
"""
项目二：用户行为分析 —— 五项任务全流程
运行：python 02_分析.py
覆盖：①用户活跃度 ②新老用户 ③用户留存 ④用户行为统计 ⑤业务结论报告
产出：output/ 下 5 张图表 + 4 份结果 CSV + 关键指标.json
"""
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DATA, OUT = BASE / "data", BASE / "output"
OUT.mkdir(exist_ok=True)
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "SimSun"]
plt.rcParams["axes.unicode_minus"] = False
C1, C2 = "#7c3aed", "#059669"

users = pd.read_csv(DATA / "users.csv", parse_dates=["register_date"])
events = pd.read_csv(DATA / "events.csv", parse_dates=["event_time"])
events["date"] = events["event_time"].dt.date
events["month"] = events["event_time"].dt.to_period("M").astype(str)
users["注册月"] = users["register_date"].dt.to_period("M").astype(str)
df = events.merge(users[["user_id", "register_date", "注册月"]], on="user_id")
df["注册后天数"] = (pd.to_datetime(df["date"]) - df["register_date"]).dt.days

summary = {}
summary["数据口径"] = {
    "用户数": int(len(users)), "事件数": int(len(events)),
    "统计区间": f"{events.date.min()} ~ {events.date.max()}",
    "注册区间": f"{users.register_date.min().date()} ~ {users.register_date.max().date()}",
}

# ---------- 任务 1：用户活跃度分析 ----------
daily = df.groupby("date").agg(活跃用户=("user_id", "nunique"), 事件数=("event_id", "count")).reset_index()
daily["日期"] = pd.to_datetime(daily["date"])
dau_mean = float(daily["活跃用户"].mean())
dau_max = int(daily["活跃用户"].max())
wau = df.groupby(df["event_time"].dt.to_period("W"))["user_id"].nunique().mean()
mau = df.groupby("month")["user_id"].nunique().mean()
user_days = df.groupby("user_id")["date"].nunique()
events_per_user_day = len(df) / user_days.sum()
daily.to_csv(OUT / "01_日活跃度.csv", index=False, encoding="utf-8-sig")
summary["任务1_活跃度"] = {
    "日均DAU": round(dau_mean, 1), "DAU峰值": dau_max,
    "平均WAU": round(float(wau), 1), "平均MAU": round(float(mau), 1),
    "DAU_MAU粘性": round(dau_mean / mau * 100, 1),
    "人均活跃天数": round(float(user_days.mean()), 1),
    "活跃日人均事件数": round(float(events_per_user_day), 1),
    "最近30日DAU": round(float(daily.tail(30)["活跃用户"].mean()), 1),
}

fig, ax = plt.subplots(figsize=(11, 4.5))
ax.plot(daily["日期"], daily["活跃用户"], lw=1, color=C1)
ax.plot(daily["日期"], daily["活跃用户"].rolling(7).mean(), lw=2, color=C2, label="7日移动平均")
ax.set_title("日活跃用户数（DAU）趋势"); ax.set_ylabel("活跃用户数"); ax.legend()
fig.tight_layout(); fig.savefig(OUT / "图1_DAU趋势.png", dpi=150); plt.close(fig)

# ---------- 任务 2：新老用户分析 ----------
df["用户阶段"] = np.where(df["注册后天数"] <= 30, "新用户(注册30天内)", "老用户(注册30天以上)")
stage = (df.groupby("用户阶段").agg(事件数=("event_id", "count"), 活跃用户=("user_id", "nunique"),
                                     活跃天数=("date", "nunique")).round(1))
stage["人均事件"] = (stage["事件数"] / stage["活跃用户"]).round(1)
active_days_by_stage = df.groupby(["用户阶段", "user_id"])["date"].nunique().groupby(level=0).mean().round(1)
stage["人均活跃天数"] = active_days_by_stage
stage.to_csv(OUT / "02_新老用户对比.csv", encoding="utf-8-sig")
new_users_m = users.groupby("注册月").size()
summary["任务2_新老用户"] = {
    "对比表": stage.reset_index().to_dict("records"),
    "注册用户数_按月份": {k: int(v) for k, v in new_users_m.items()},
    "新用户事件占比": round(float(stage.loc["新用户(注册30天内)", "事件数"] / len(df) * 100), 1),
}

# ---------- 任务 3：用户留存分析（D1/D7/D14/D30 当日活跃留存） ----------
active_sets = df.groupby("user_id")["date"].apply(set).to_dict()
reg_map = users.set_index("user_id")["register_date"].to_dict()
END = events["date"].max()
offsets = [1, 7, 14, 30]
retention_rows = []
for reg_m in sorted(users["注册月"].unique()):
    cohort = users[users["注册月"] == reg_m]["user_id"].tolist()
    row = {"注册队列": reg_m, "用户数": len(cohort)}
    for d in offsets:
        valid = [u for u in cohort if pd.Timestamp(reg_map[u]) + pd.Timedelta(days=d) <= pd.Timestamp(END)]
        if valid:
            kept = sum(1 for u in valid if (pd.Timestamp(reg_map[u]) + pd.Timedelta(days=d)).date() in active_sets.get(u, set()))
            row[f"D{d}留存率"] = round(kept / len(valid) * 100, 1)
            row[f"D{d}样本"] = len(valid)
        else:
            row[f"D{d}留存率"] = None
            row[f"D{d}样本"] = 0
    retention_rows.append(row)
ret = pd.DataFrame(retention_rows)
ret.to_csv(OUT / "03_留存队列.csv", index=False, encoding="utf-8-sig")
average_ret = {f"D{d}": round(float(ret[f"D{d}留存率"].mean()), 1) for d in offsets}
summary["任务3_留存"] = {
    "平均留存率": average_ret,
    "首月队列": ret.iloc[0].to_dict(),
    "队列表": retention_rows,
    "D1到D30衰减": round(average_ret["D1"] - average_ret["D30"], 1),
}

fig, ax = plt.subplots(figsize=(10, 5))
x = np.arange(len(ret))
w = 0.2
for i, d in enumerate(offsets):
    ax.bar(x + i * w - 1.5 * w, ret[f"D{d}留存率"], width=w, label=f"D{d}留存")
ax.set_xticks(x); ax.set_xticklabels(ret["注册队列"], rotation=30)
ax.set_ylabel("留存率 (%)"); ax.set_title("按注册月份看用户留存（D1 / D7 / D14 / D30）")
ax.legend(); fig.tight_layout(); fig.savefig(OUT / "图2_留存队列.png", dpi=150); plt.close(fig)

# ---------- 任务 4：用户行为统计 + 转化漏斗 ----------
etype = df["event_type"].value_counts()
etype.to_csv(OUT / "04_事件类型统计.csv", encoding="utf-8-sig")
funnel_steps = ["view_product", "add_to_cart", "checkout", "purchase"]
funnel = [df[df["event_type"] == s]["user_id"].nunique() for s in funnel_steps]
funnel_rate = [100.0] + [round(funnel[i] / funnel[i - 1] * 100, 1) for i in range(1, 4)]
# 会话级漏斗：同一次会话内是否走到下一步（避免跨天重复事件把转化率抬高）
sess = df.groupby("session_id")["event_type"].apply(set)
sess_funnel = [int(sess.apply(lambda s: step in s).sum()) for step in funnel_steps]
sess_rate = [100.0] + [round(sess_funnel[i] / sess_funnel[i - 1] * 100, 1) for i in range(1, 4)]
hourly = df.groupby(df["event_time"].dt.hour).size()
device = df["device"].value_counts()
summary["任务4_行为统计"] = {
    "事件分布": etype.to_dict(),
    "漏斗人数": dict(zip(funnel_steps, funnel)),
    "漏斗转化率": dict(zip(funnel_steps, funnel_rate)),
    "会话级漏斗数": dict(zip(funnel_steps, sess_funnel)),
    "会话级转化率": dict(zip(funnel_steps, sess_rate)),
    "会话级浏览到支付转化率": round(sess_funnel[3] / sess_funnel[0] * 100, 1),
    "整体浏览到支付转化率": round(funnel[3] / funnel[0] * 100, 1),
    "高峰时段": int(hourly.idxmax()), "高峰事件数": int(hourly.max()),
    "设备分布": device.to_dict(),
    "人均会话数": round(float(df["session_id"].nunique() / len(users)), 1),
}

fig, axes = plt.subplots(1, 2, figsize=(12, 5))
labels = ["浏览商品", "加入购物车", "结算", "支付成功"]
colors = [C1, "#8b5cf6", C2, "#10b981"]
xpos = np.arange(4)
axes[0].bar(xpos - 0.18, funnel_rate, width=0.36, color=C1, label="用户级(跨天)")
axes[0].bar(xpos + 0.18, sess_rate, width=0.36, color=C2, label="会话级(同次)")
for i in range(4):
    axes[0].text(i - 0.18, funnel_rate[i], f"{funnel_rate[i]}%", ha="center", va="bottom", fontsize=8)
    axes[0].text(i + 0.18, sess_rate[i], f"{sess_rate[i]}%", ha="center", va="bottom", fontsize=8)
axes[0].set_xticks(xpos); axes[0].set_xticklabels(labels)
axes[0].set_title("漏斗转化率：用户级 vs 会话级"); axes[0].set_ylabel("相对上一步转化率 (%)")
axes[0].legend(); axes[0].set_ylim(0, 115)
axes[1].bar(hourly.index, hourly.values, color=C1)
axes[1].set_title("事件小时分布"); axes[1].set_xlabel("小时"); axes[1].set_ylabel("事件数")
fig.tight_layout(); fig.savefig(OUT / "图3_漏斗与时段.png", dpi=150); plt.close(fig)

fig, ax = plt.subplots(figsize=(7, 7))
ax.pie(etype.values, labels=[{"login": "登录", "view_product": "浏览商品", "add_to_cart": "加购",
                              "checkout": "结算", "purchase": "支付"}[k] for k in etype.index],
       autopct="%1.1f%%", colors=["#7c3aed", "#a78bfa", "#059669", "#34d399", "#fbbf24"])
ax.set_title("事件类型构成")
fig.tight_layout(); fig.savefig(OUT / "图4_事件构成.png", dpi=150); plt.close(fig)

# ---------- 任务 5：新老用户分阶段活跃曲线（业务解释用） ----------
curve = (df.groupby(["注册后天数", "用户阶段"])["user_id"].nunique().unstack(fill_value=0))
rolling_curve = curve.rolling(7, min_periods=1).mean()
fig, ax = plt.subplots(figsize=(10, 5))
for col in rolling_curve.columns:
    ax.plot(rolling_curve.index[:120], rolling_curve[col].values[:120], lw=2, label=col)
ax.set_title("注册后 120 天：两类阶段的活跃用户变化"); ax.set_xlabel("注册后天数")
ax.set_ylabel("活跃用户数（7日平滑）"); ax.legend()
fig.tight_layout(); fig.savefig(OUT / "图5_生命周期活跃曲线.png", dpi=150); plt.close(fig)

with open(OUT / "关键指标.json", "w", encoding="utf-8") as f:
    json.dump(summary, f, ensure_ascii=False, indent=2)
print(json.dumps(summary, ensure_ascii=False, indent=2))
