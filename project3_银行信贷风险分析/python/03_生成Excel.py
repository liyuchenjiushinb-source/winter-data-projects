# -*- coding: utf-8 -*-
"""
项目三：生成 Excel 练习工作簿
运行：python 03_生成Excel.py
产出：银行信贷分析_Excel练习.xlsx
包含：说明、客户明细(5000行)、评分分层、公式练习区、透视表素材、图表
"""
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

BASE = Path(__file__).resolve().parent.parent
DATA, OUT = BASE / "data", BASE / "output"
XLSX = BASE / "银行信贷分析_Excel练习.xlsx"

df = pd.read_csv(DATA / "credit_customers.csv", parse_dates=["open_date"])
sc = pd.read_csv(OUT / "06_客户评分结果.csv")
detail = df.merge(sc[["customer_id", "score", "grade"]], on="customer_id")
detail = detail.sample(5000, random_state=42).sort_values("customer_id").reset_index(drop=True)
lay = pd.read_csv(OUT / "03_评分分层.csv")

HDR = PatternFill("solid", fgColor="1D4ED8")
SUB = PatternFill("solid", fgColor="EFF6FF")
WARN = PatternFill("solid", fgColor="FEF3C7")
WHITE = Font(color="FFFFFF", bold=True, name="微软雅黑", size=11)
BODY = Font(name="微软雅黑", size=10)
BOLD = Font(name="微软雅黑", size=10, bold=True)
THIN = Side(style="thin", color="D1D5DB")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

wb = Workbook()

# ---------------- Sheet 1 说明 ----------------
ws = wb.active
ws.title = "0-说明"
ws["A1"] = "银行零售信贷风险分析 · Excel 练习工作簿"
ws["A1"].font = Font(name="微软雅黑", size=16, bold=True, color="1D4ED8")
notes = [
    "",
    "数据说明",
    "· 15000 位零售信贷客户，此处抽取 5000 行用于 Excel 练习（固定随机种子）。",
    "· 目标字段 serious_delinquency：未来 12 个月是否发生 90 天以上逾期（1=是）。",
    "· 全部为模拟数据，用于练习，不是真实客户信息。",
    "",
    "练习顺序（建议 2—3 小时）",
    "1. 在「1-客户明细」里用筛选看：经营贷 vs 房贷的不良率差异。",
    "2. 到「3-公式练习」，自己先写公式，再和 B 列答案对照。",
    "3. 到「4-透视表素材」，插入数据透视表：行=loan_type，值=不良率、平均余额。",
    "4. 到「2-评分分层」，用图表看 E 档为什么坏账最多。",
    "",
    "对应 Python 结果",
    "· 完整指标在 output/关键指标.json",
    "· 分层结果在 output/03_评分分层.csv",
    "· 报告在 分析报告.html",
]
for i, t in enumerate(notes, start=2):
    ws.cell(row=i, column=1, value=t).font = BOLD if t in ("数据说明", "练习顺序（建议 2—3 小时）", "对应 Python 结果") else BODY
ws.column_dimensions["A"].width = 100

# ---------------- Sheet 2 客户明细 ----------------
ws = wb.create_sheet("1-客户明细")
cols = ["customer_id", "open_date", "city", "occupation", "age", "monthly_income",
        "loan_type", "credit_limit", "loan_balance", "debt_ratio",
        "revolving_utilization", "late_30_59", "late_60_89", "late_90",
        "dependents", "real_estate_loans", "account_age_months",
        "serious_delinquency", "score", "grade"]
headers = ["客户号", "开户日期", "城市", "职业", "年龄", "月收入", "贷款产品",
           "授信额度", "贷款余额", "负债率", "信用卡使用率", "逾期30-59天",
           "逾期60-89天", "逾期90天+", "家属人数", "有房贷", "账龄(月)",
           "未来是否违约", "评分", "风险等级"]
ws.append(headers)
for c in range(1, len(headers) + 1):
    cell = ws.cell(row=1, column=c)
    cell.fill, cell.font, cell.alignment, cell.border = HDR, WHITE, Alignment(horizontal="center"), BORDER

for r in detail[cols].itertuples(index=False):
    row = []
    for v in r:
        if isinstance(v, pd.Timestamp):
            v = v.strftime("%Y-%m-%d")
        row.append(v)
    ws.append(row)

ws.freeze_panes = "A2"
ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{len(detail)+1}"
widths = [12, 12, 9, 13, 7, 10, 11, 11, 11, 9, 13, 13, 13, 11, 10, 8, 10, 12, 8, 13]
for i, w in enumerate(widths, start=1):
    ws.column_dimensions[get_column_letter(i)].width = w
for row in ws.iter_rows(min_row=2, max_row=len(detail) + 1, min_col=1, max_col=len(headers)):
    for cell in row:
        cell.font = BODY
        cell.border = BORDER

# ---------------- Sheet 3 评分分层 ----------------
ws = wb.create_sheet("2-评分分层")
ws["A1"] = "评分卡分层结果：20% 的高风险客户贡献了超过一半坏账"
ws["A1"].font = Font(name="微软雅黑", size=13, bold=True, color="1D4ED8")
head = ["风险等级", "客户数", "人数占比", "不良数", "不良率(%)", "贷款余额", "坏账金额", "坏账金额占比", "Lift"]
ws.append([])
ws.append(head)
for c in range(1, len(head) + 1):
    cell = ws.cell(row=3, column=c)
    cell.fill, cell.font, cell.alignment, cell.border = HDR, WHITE, Alignment(horizontal="center"), BORDER

for i, r in lay.iterrows():
    ws.append([r["grade"], int(r["客户数"]), float(r["人数占比"]), int(r["不良数"]),
               float(r["不良率"]), float(r["贷款余额"]), float(r["坏账金额"]),
               float(r["坏账金额占比"]), float(r["Lift"])])

for row in ws.iter_rows(min_row=4, max_row=3 + len(lay), min_col=1, max_col=len(head)):
    for cell in row:
        cell.font, cell.border = BODY, BORDER
        if cell.column in (2, 3, 4, 5, 6, 7, 8, 9):
            cell.number_format = "#,##0.00" if cell.column in (3, 5, 8, 9) else "#,##0"

for i, w in enumerate([14, 10, 10, 10, 11, 16, 15, 14, 8], start=1):
    ws.column_dimensions[get_column_letter(i)].width = w

chart = BarChart()
chart.type = "col"
chart.title = "各评分档不良率（%）"
chart.y_axis.title = "不良率（%）"
chart.x_axis.title = "风险等级"
data = Reference(ws, min_col=5, min_row=3, max_row=3 + len(lay))
cats = Reference(ws, min_col=1, min_row=4, max_row=3 + len(lay))
chart.add_data(data, titles_from_data=True)
chart.set_categories(cats)
chart.height, chart.width = 7.5, 13
ws.add_chart(chart, "A13")

# ---------------- Sheet 4 公式练习 ----------------
ws = wb.create_sheet("3-公式练习")
ws["A1"] = "公式练习：先在 C 列自己写，再对照 B 列答案"
ws["A1"].font = Font(name="微软雅黑", size=13, bold=True, color="1D4ED8")
ws.append([])
ws.append(["题目", "参考答案（公式）", "自己写"])
for c in range(1, 4):
    cell = ws.cell(row=3, column=c)
    cell.fill, cell.font, cell.alignment, cell.border = HDR, WHITE, Alignment(horizontal="center"), BORDER

D = "'1-客户明细'"
questions = [
    ("样本客户总数", f"=COUNTA({D}!A2:A5001)"),
    ("违约客户数", f"=SUM({D}!R2:R5001)"),
    ("整体不良率", f"=SUM({D}!R2:R5001)/COUNTA({D}!A2:A5001)"),
    ("经营贷客户数", f'=COUNTIF({D}!G2:G5001,"经营贷")'),
    ("经营贷不良率", f'=AVERAGEIF({D}!G2:G5001,"经营贷",{D}!R2:R5001)'),
    ("房贷不良率", f'=AVERAGEIF({D}!G2:G5001,"房贷",{D}!R2:R5001)'),
    ("负债率 > 65% 的客户数", f'=COUNTIF({D}!J2:J5001,">0.65")'),
    ("高负债客户不良率", f'=AVERAGEIF({D}!J2:J5001,">0.65",{D}!R2:R5001)'),
    ("负债率 ≤ 65% 的客户不良率", f'=AVERAGEIF({D}!J2:J5001,"<=0.65",{D}!R2:R5001)'),
    ("信用卡使用率 > 85% 的客户数", f'=COUNTIF({D}!K2:K5001,">0.85")'),
    ("使用率 > 85% 的客户不良率", f'=AVERAGEIF({D}!K2:K5001,">0.85",{D}!R2:R5001)'),
    ("石家庄客户平均月收入", f'=AVERAGEIF({D}!C2:C5001,"石家庄",{D}!F2:F5001)'),
    ("高负债 且 高使用率 的客户数", f'=COUNTIFS({D}!J2:J5001,">0.65",{D}!K2:K5001,">0.85")'),
    ("高负债 且 高使用率 的不良率", f'=AVERAGEIFS({D}!R2:R5001,{D}!J2:J5001,">0.65",{D}!K2:K5001,">0.85")'),
    ("房贷客户平均贷款余额", f'=AVERAGEIF({D}!G2:G5001,"房贷",{D}!I2:I5001)'),
    ("评分低于 550 的客户数", f'=COUNTIF({D}!S2:S5001,"<550")'),
    ("评分低于 550 的客户不良率", f'=AVERAGEIF({D}!S2:S5001,"<550",{D}!R2:R5001)'),
]
for i, (q, a) in enumerate(questions, start=4):
    ws.cell(row=i, column=1, value=q).font = BODY
    ws.cell(row=i, column=2, value=a).font = Font(name="Consolas", size=9.5)
    ws.cell(row=i, column=3, value=None).fill = WARN
    for c in range(1, 4):
        ws.cell(row=i, column=c).border = BORDER
        ws.cell(row=i, column=c).alignment = Alignment(vertical="center")

ws["A23"] = "提示：不良率 = 平均值（因为 0/1 字段的平均值就是占比）。这是 Excel 里做比率分析最实用的技巧。"
ws["A23"].font = Font(name="微软雅黑", size=10, italic=True, color="B45309")
ws.column_dimensions["A"].width = 34
ws.column_dimensions["B"].width = 66
ws.column_dimensions["C"].width = 30

# ---------------- Sheet 5 透视表素材 ----------------
ws = wb.create_sheet("4-透视表素材")
ws["A1"] = "透视表练习素材：选中 A3:D 区域 → 插入 → 数据透视表"
ws["A1"].font = Font(name="微软雅黑", size=13, bold=True, color="1D4ED8")
ws["A2"] = "建议：行=产品，列=负债档，值=客户数 / 不良率（双击字段改“平均值”）"
ws["A2"].font = Font(name="微软雅黑", size=10, color="6B7280")

ws.append([])
ws.append(["产品", "负债档", "客户数", "不良数"])
for c in range(1, 5):
    cell = ws.cell(row=4, column=c)
    cell.fill, cell.font, cell.alignment, cell.border = HDR, WHITE, Alignment(horizontal="center"), BORDER

pivot_src = detail.assign(
    负债档=lambda x: (x["debt_ratio"] > 0.65).map({True: "高负债(>65%)", False: "正常(≤65%)"})
).groupby(["loan_type", "负债档"]).agg(客户数=("customer_id", "size"),
                                     不良数=("serious_delinquency", "sum")).reset_index()

for r in pivot_src.itertuples(index=False):
    ws.append([r.loan_type, r.负债档, int(r.客户数), int(r.不良数)])
for row in ws.iter_rows(min_row=5, max_row=4 + len(pivot_src), min_col=1, max_col=4):
    for cell in row:
        cell.font, cell.border = BODY, BORDER
for i, w in enumerate([14, 16, 10, 10], start=1):
    ws.column_dimensions[get_column_letter(i)].width = w

wb.save(XLSX)
print(f"已生成：{XLSX}")
print(f"明细行数：{len(detail):,}｜分层档数：{len(lay)}｜公式题：{len(questions)}")
