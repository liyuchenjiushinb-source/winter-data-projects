# -*- coding: utf-8 -*-
"""
项目一：生成 Excel 练习工作簿
运行：python 03_生成Excel.py
产出：电商销售分析_Excel练习.xlsx
说明：把 SQL/Python 的结果表写进 Excel，并留下公式区和图表，
      你可以自己再用「数据透视表」复现一遍，真正掌握 Excel 分析。
"""
import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DATA, OUT = BASE / "data", BASE / "output"

# 拼接带销售额的明细，供 Excel 透视表练习
orders = pd.read_csv(DATA / "orders.csv", parse_dates=["order_date"])
items = pd.read_csv(DATA / "order_items.csv")
products = pd.read_csv(DATA / "products.csv")
detail = (orders.merge(items, on="order_id").merge(products, on="product_id"))
detail = detail[detail["status"] == "已完成"].copy()
detail["销售额"] = (detail["quantity"] * detail["unit_price"] * detail["discount"]).round(2)
detail["月份"] = detail["order_date"].dt.to_period("M").astype(str)
cols = ["order_id", "order_date", "月份", "user_id", "channel", "product_id",
        "product_name", "category", "quantity", "unit_price", "discount", "销售额"]
detail = detail[cols].sort_values("order_date")

wb = Workbook()
ws = wb.active
ws.title = "使用说明"
ws["A1"] = "电商销售分析 · Excel 练习工作簿"
ws["A1"].font = Font(size=16, bold=True, color="2563EB")
notes = [
    "",
    "【已准备的数据】",
    "1. 销售明细：7655 行已完成订单明细，含销售额计算列。",
    "2. 品类销售额 / 月度趋势 / 销量排名 / 用户消费：已写入结果表。",
    "3. 练习区：留了 SUMIF / SUMIFS 公式示例，可自己拖公式复现。",
    "",
    "【建议你亲手做一遍数据透视表】",
    "步骤 1：选中「销售明细」全部数据 → 插入 → 数据透视表 → 新工作表。",
    "步骤 2：行=category，值=销售额（求和）、quantity（求和）→ 得到品类销售额。",
    "步骤 3：行=月份，值=销售额、order_id（计数）→ 得到月度趋势；右键可插入透视图。",
    "步骤 4：行=product_name，值=quantity（求和）→ 降序排列 = 商品销量排名。",
    "步骤 5：行=user_id，值=销售额（求和）→ 降序排列 = 高价值用户。",
    "",
    "【面试可讲的点】销量 TOP1 的商品 ≠ 销售额 TOP1：客单价才是关键。",
]
for i, t in enumerate(notes, start=2):
    ws[f"A{i}"] = t
ws.column_dimensions["A"].width = 95

# 写入明细
ws2 = wb.create_sheet("销售明细")
ws2.append(cols)
for row in detail.itertuples(index=False):
    ws2.append([getattr(row, c) for c in cols])
for c in range(1, len(cols) + 1):
    ws2.cell(1, c).fill = PatternFill("solid", fgColor="2563EB")
    ws2.cell(1, c).font = Font(color="FFFFFF", bold=True)
ws2.freeze_panes = "A2"
widths = [14, 12, 9, 10, 10, 11, 26, 12, 8, 10, 9, 12]
for i, w in enumerate(widths, 1):
    ws2.column_dimensions[get_column_letter(i)].width = w

# 结果表写入
for name, file in [("品类销售额", "01_品类销售额.csv"),
                   ("月度趋势", "02_月度销售趋势.csv"),
                   ("销量排名", "03_商品销量排名.csv"),
                   ("用户消费", "04_用户消费分析.csv")]:
    df = pd.read_csv(OUT / file)
    sh = wb.create_sheet(name)
    sh.append(list(df.columns))
    for r in df.itertuples(index=False):
        sh.append([None if pd.isna(v) else v for v in r])
    for c in range(1, len(df.columns) + 1):
        sh.cell(1, c).fill = PatternFill("solid", fgColor="059669")
        sh.cell(1, c).font = Font(color="FFFFFF", bold=True)
        sh.column_dimensions[get_column_letter(c)].width = 22

# 公式练习区：用 SUMIF / SUMIFS 从明细表中取数，和结果表核对
ws3 = wb.create_sheet("公式练习区")
ws3["A1"] = "用公式复现分析（改明细数据后结果会自动更新）"
ws3["A1"].font = Font(size=13, bold=True)
ws3.append(["品类", "销售额(SUMIF)", "结果表销售额", "差异"])
cats = pd.read_csv(OUT / "01_品类销售额.csv")["category"].tolist()
for i, c in enumerate(cats, start=3):
    ws3.cell(i, 1, c)
    ws3.cell(i, 2, f'=SUMIF(销售明细!$H:$H,A{i},销售明细!$L:$L)')
    ws3.cell(i, 3, f"=品类销售额!B{i-1}")
    ws3.cell(i, 4, f"=ROUND(B{i}-C{i},2)")
ws3.append([])
r0 = ws3.max_row + 1
ws3.cell(r0, 1, "月份")
ws3.cell(r0, 2, "销售额(SUMIFS)")
ws3.cell(r0, 3, "订单数")
months = pd.read_csv(OUT / "02_月度销售趋势.csv")["month"].tolist()
for i, m in enumerate(months, start=r0 + 1):
    ws3.cell(i, 1, m)
    ws3.cell(i, 2, f'=SUMIFS(销售明细!$L:$L,销售明细!$C:$C,A{i})')
    ws3.cell(i, 3, f'=SUMPRODUCT((销售明细!$C:$C=A{i})/COUNTIF(销售明细!$A:$A,销售明细!$A:$A))')
for col in "ABCD":
    ws3.column_dimensions[col].width = 24

# Excel 原生图表（打开即可见，也可自己改）
chart = BarChart()
chart.title = "品类销售额"
chart.y_axis.title = "销售额（元）"
data = Reference(wb["品类销售额"], min_col=2, min_row=1, max_row=7)
cats_ref = Reference(wb["品类销售额"], min_col=1, min_row=2, max_row=7)
chart.add_data(data, titles_from_data=True)
chart.set_categories(cats_ref)
chart.height, chart.width = 8, 16
ws3.add_chart(chart, "F2")

line = LineChart()
line.title = "月度销售额趋势"
line.y_axis.title = "销售额（元）"
d2 = Reference(wb["月度趋势"], min_col=2, min_row=1, max_row=13)
m2 = Reference(wb["月度趋势"], min_col=1, min_row=2, max_row=13)
line.add_data(d2, titles_from_data=True)
line.set_categories(m2)
line.height, line.width = 8, 16
ws3.add_chart(line, "F20")

path = BASE / "电商销售分析_Excel练习.xlsx"
wb.save(path)
print("已生成：", path)

# 重新打开校验图表与 sheet
chk = load_workbook(path)
print("工作表：", chk.sheetnames)
print("明细行数：", chk["销售明细"].max_row - 1)
