# -*- coding: utf-8 -*-
"""
项目一：电商销售数据分析 —— 模拟业务数据生成器
运行：python 01_生成数据.py
产出：data/ 下的 4 个 CSV（UTF-8 BOM，Excel 可直接打开）+ ecommerce.db（SQLite）
说明：数据为模拟生成，但带有真实的业务规律：季节性大促、品类差异、新老用户差异。
      固定随机种子，保证每次生成结果一致，方便复现和核对。
"""
import csv
import random
import sqlite3
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

random.seed(42)
BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data"
DATA.mkdir(exist_ok=True)

# ---------- 1. 商品维表 ----------
CATEGORIES = {
    "手机数码": [("智能手机", 2999, 8999), ("蓝牙耳机", 199, 1299), ("智能手表", 599, 2599), ("充电宝", 79, 299)],
    "家用电器": [("电饭煲", 199, 899), ("扫地机器人", 999, 3999), ("空气炸锅", 299, 999), ("吹风机", 149, 699)],
    "服饰鞋包": [("运动鞋", 199, 899), ("羽绒服", 399, 1999), ("双肩包", 99, 599), ("牛仔裤", 129, 499)],
    "美妆个护": [("精华液", 199, 999), ("面膜套装", 89, 399), ("洗发水", 59, 199), ("口红", 99, 399)],
    "食品生鲜": [("坚果礼盒", 69, 299), ("咖啡豆", 59, 199), ("水果礼盒", 99, 399), ("零食大礼包", 49, 199)],
    "家居日用": [("四件套", 199, 899), ("收纳箱", 39, 199), ("台灯", 89, 399), ("保温杯", 69, 299)],
}
products = []
pid = 1
for cat, items in CATEGORIES.items():
    for name, low, high in items:
        # 每个品类 4 个商品，共 24 个 SKU；价格为区间内随机整数
        products.append({
            "product_id": f"P{pid:03d}",
            "product_name": f"{cat}-{name}-{pid:02d}",
            "category": cat,
            "price": random.randint(low, high),
        })
        pid += 1

# ---------- 2. 用户维表 ----------
CITIES = ["石家庄", "北京", "天津", "保定", "邯郸", "太原", "济南", "郑州"]
users = []
for i in range(1, 601):
    reg = date(2025, 1, 1) + timedelta(days=random.randint(0, 700))
    users.append({
        "user_id": f"U{i:04d}",
        "gender": random.choice(["男", "女"]),
        "age": random.randint(18, 55),
        "city": random.choice(CITIES),
        "register_date": reg.isoformat(),
        "user_level": random.choices(["普通", "银卡", "金卡"], weights=[7, 2, 1])[0],
    })

# ---------- 3. 订单表 + 订单明细表 ----------
# 业务规律：6 月 618、11 月双 11 放量；2 月春节淡季
MONTH_FACTOR = {1: 0.85, 2: 0.65, 3: 0.90, 4: 0.95, 5: 1.05, 6: 1.45,
                7: 0.95, 8: 1.00, 9: 1.05, 10: 1.10, 11: 1.70, 12: 1.25}
orders, order_items = [], []
oid = 1
start, end = date(2025, 12, 1), date(2026, 11, 30)
day = start
while day <= end:
    n = max(4, int(random.gauss(22, 5) * MONTH_FACTOR[day.month]))
    for _ in range(n):
        u = random.choice(users)
        # 用户注册前不能下单
        if date.fromisoformat(u["register_date"]) > day:
            continue
        status = random.choices(["已完成", "已取消", "退款"], weights=[86, 8, 6])[0]
        oid_str = f"O{oid:06d}"
        orders.append({
            "order_id": oid_str,
            "user_id": u["user_id"],
            "order_date": day.isoformat(),
            "status": status,
            "channel": random.choices(["APP", "小程序", "网页"], weights=[6, 3, 1])[0],
            "province": u["city"],
        })
        for _ in range(random.choices([1, 2, 3], weights=[7, 2, 1])[0]):
            p = random.choice(products)
            qty = random.choices([1, 2, 3, 4, 5], weights=[5, 3, 1, 0.5, 0.5])[0]
            disc = random.choices([1.0, 0.95, 0.9, 0.8], weights=[6, 2, 1.5, 0.5])[0]
            order_items.append({
                "order_id": oid_str,
                "product_id": p["product_id"],
                "quantity": qty,
                "unit_price": p["price"],
                "discount": disc,
            })
        oid += 1
    day += timedelta(days=1)


def dump_csv(name, rows):
    path = DATA / name
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"  {path.name}: {len(rows)} 行")


print("正在写出 CSV：")
dump_csv("products.csv", products)
dump_csv("users.csv", users)
dump_csv("orders.csv", orders)
dump_csv("order_items.csv", order_items)

# ---------- 4. 同步写入 SQLite，方便本地直接练 SQL ----------
db_path = DATA / "ecommerce.db"
con = sqlite3.connect(db_path)
con.executescript("""
DROP TABLE IF EXISTS order_items; DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS products;   DROP TABLE IF EXISTS users;
CREATE TABLE users (user_id TEXT PRIMARY KEY, gender TEXT, age INTEGER, city TEXT,
                    register_date TEXT, user_level TEXT);
CREATE TABLE products (product_id TEXT PRIMARY KEY, product_name TEXT, category TEXT, price INTEGER);
CREATE TABLE orders (order_id TEXT PRIMARY KEY, user_id TEXT, order_date TEXT,
                     status TEXT, channel TEXT, province TEXT);
CREATE TABLE order_items (order_id TEXT, product_id TEXT, quantity INTEGER,
                          unit_price INTEGER, discount REAL);
""")


def insert(table, rows):
    cols = list(rows[0].keys())
    sql = f"INSERT INTO {table} ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})"
    con.executemany(sql, [tuple(r[c] for c in cols) for r in rows])


insert("users", users)
insert("products", products)
insert("orders", orders)
insert("order_items", order_items)
con.commit()
con.close()
print(f"  {db_path.name}: 已建表并导入，共 {len(orders)} 笔订单、{len(order_items)} 条明细")
print("订单状态分布：", dict(Counter(o["status"] for o in orders)))
