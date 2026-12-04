# -*- coding: utf-8 -*-
"""
项目二：用户行为分析 —— 模拟埋点事件数据生成器
运行：python 01_生成数据.py
产出：data/users.csv、data/events.csv、data/behavior.db
说明：模拟真实的留存衰减（新用户前 7 天活跃度最高，之后稳步下降）与
      转化漏斗（浏览 → 加购 → 结算 → 支付，逐层流失）。
"""
import csv
import math
import random
import sqlite3
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

random.seed(2028)
BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data"
DATA.mkdir(exist_ok=True)
END = date(2026, 11, 30)

# ---------- 1. 用户表：注册时间铺满 2026 年 1—11 月，便于做月度留存队列 ----------
CHANNELS = ["应用商店", "微信朋友圈", "抖音投放", "朋友推荐", "自然搜索"]
DEVICES = ["iOS", "Android", "Web"]
users = []
for i in range(1, 501):
    reg = date(2026, 1, 1) + timedelta(days=random.randint(0, 333))
    users.append({
        "user_id": f"U{i:04d}",
        "register_date": reg.isoformat(),
        "channel": random.choices(CHANNELS, weights=[3, 3, 2, 1, 1])[0],
        "city": random.choice(["石家庄", "北京", "天津", "保定", "邯郸", "太原"]),
        "first_device": random.choices(DEVICES, weights=[4, 5, 1])[0],
    })

# ---------- 2. 埋点事件表 ----------
# 活跃概率：注册当天最高，之后按指数衰减 + 一个长期忠诚用户底盘
def active_prob(days):
    return min(0.92, 0.58 * math.exp(-days / 16) + 0.07)

events = []
eid = 1
for u in users:
    reg = date.fromisoformat(u["register_date"])
    device = u["first_device"]
    day = reg
    while day <= END:
        d = (day - reg).days
        if random.random() < active_prob(d):
            session = f"S{u['user_id']}_{day.strftime('%m%d')}"
            # 每次活跃必然先登录
            events.append({
                "event_id": f"E{eid:07d}", "user_id": u["user_id"],
                "event_time": f"{day.isoformat()} {random.randint(7, 23):02d}:{random.randint(0, 59):02d}:00",
                "event_type": "login", "session_id": session, "device": device,
            })
            eid += 1
            # 浏览商品 1—5 次
            for _ in range(random.randint(1, 5)):
                events.append({
                    "event_id": f"E{eid:07d}", "user_id": u["user_id"],
                    "event_time": f"{day.isoformat()} {random.randint(8, 23):02d}:{random.randint(0, 59):02d}:00",
                    "event_type": "view_product", "session_id": session, "device": device,
                })
                eid += 1
            # 漏斗：浏览 → 加购 → 结算 → 支付
            if random.random() < 0.38:
                events.append({
                    "event_id": f"E{eid:07d}", "user_id": u["user_id"],
                    "event_time": f"{day.isoformat()} {random.randint(9, 23):02d}:{random.randint(0, 59):02d}:00",
                    "event_type": "add_to_cart", "session_id": session, "device": device,
                })
                eid += 1
                if random.random() < 0.50:
                    events.append({
                        "event_id": f"E{eid:07d}", "user_id": u["user_id"],
                        "event_time": f"{day.isoformat()} {random.randint(10, 23):02d}:{random.randint(0, 59):02d}:00",
                        "event_type": "checkout", "session_id": session, "device": device,
                    })
                    eid += 1
                    if random.random() < 0.62:
                        events.append({
                            "event_id": f"E{eid:07d}", "user_id": u["user_id"],
                            "event_time": f"{day.isoformat()} {random.randint(10, 23):02d}:{random.randint(0, 59):02d}:00",
                            "event_type": "purchase", "session_id": session, "device": device,
                        })
                        eid += 1
        day += timedelta(days=1)


def dump_csv(name, rows):
    path = DATA / name
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"  {path.name}: {len(rows)} 行")


print("正在写出 CSV：")
dump_csv("users.csv", users)
dump_csv("events.csv", events)

db_path = DATA / "behavior.db"
con = sqlite3.connect(db_path)
con.executescript("""
DROP TABLE IF EXISTS events; DROP TABLE IF EXISTS users;
CREATE TABLE users (user_id TEXT PRIMARY KEY, register_date TEXT, channel TEXT, city TEXT, first_device TEXT);
CREATE TABLE events (event_id TEXT PRIMARY KEY, user_id TEXT, event_time TEXT,
                     event_type TEXT, session_id TEXT, device TEXT);
""")
con.executemany("INSERT INTO users VALUES (?,?,?,?,?)",
                [tuple(u[c] for c in ["user_id", "register_date", "channel", "city", "first_device"]) for u in users])
cols = ["event_id", "user_id", "event_time", "event_type", "session_id", "device"]
con.executemany(f"INSERT INTO events ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                [tuple(e[c] for c in cols) for e in events])
con.commit()
con.close()
print(f"  {db_path.name}: 已建表并导入")
print("事件类型分布：", dict(Counter(e["event_type"] for e in events)))
