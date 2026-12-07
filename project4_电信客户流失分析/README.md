# 电信客户流失分析

基于 Kaggle 公开数据集 [Telco Customer Churn](https://www.kaggle.com/datasets/blastchar/telco-customer-churn) 的流失分析项目。

## 数据

- 来源：Kaggle `blastchar/telco-customer-churn`（许可证：copyright-authors）
- 规模：7,043 个电信客户 / 21 个字段
- 目标变量：`Churn`（是否流失，整体流失率 26.54%）

## 运行方式

```bash
pip install pandas numpy scikit-learn
python analysis.py
```

## 核心结论

1. **流失归因**：「按月合同 + 电子支票支付」的客户流失率高达 53.7%，是两年期合同客户（2.8%）的近 20 倍。
2. **网龄效应**：首年（0—12 月）客户流失率 47.4%，随网龄增长显著下降（4 年以上仅 9.5%）。
3. **模型**：逻辑回归（标准化后收敛），测试集 AUC 0.843；网龄为最大保护因素、月费为最大风险因素。
4. **业务建议**：对新客户引导年付 / 自动扣款，首年定向关怀。

## 数据清洗要点

`TotalCharges` 字段含 11 个空字符串，排查后确认为 `tenure=0`（当月新客户）导致的结构性缺失，按业务口径填 0 而非删除。
