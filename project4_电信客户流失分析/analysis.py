# -*- coding: utf-8 -*-
"""
Telco Customer Churn 流失分析（快速版）
数据来源：Kaggle - blastchar/telco-customer-churn
目标：识别电信客户流失的驱动因素，构建流失预测模型，输出可干预的业务建议
"""
import pandas as pd
import numpy as np

pd.set_option('display.width', 200)
pd.set_option('display.max_columns', 50)

df = pd.read_csv('WA_Fn-UseC_-Telco-Customer-Churn.csv')
print('原始数据形状:', df.shape, '| 流失率:', round((df['Churn']=='Yes').mean()*100, 2), '%')
print('='*70)

# ============ 一、数据清洗 ============
print('\n【一、数据清洗】')

# 1. TotalCharges 空格 -> 这些是 tenure=0 的新客户，累计消费为 0
df['TotalCharges'] = pd.to_numeric(df['TotalCharges'], errors='coerce')
print('1. TotalCharges 空字符串 -> NaN:', df['TotalCharges'].isnull().sum(), '个（均为 tenure=0 新客户）')
# 因为 tenure=0 时 TotalCharges 尚未产生，用 0 填充是业务上正确的
df['TotalCharges'] = df['TotalCharges'].fillna(0)
print('   填充为 0（新客户累计消费为 0，业务合理）')

# 2. customerID 是唯一标识，不入模，但保留
# 3. SeniorCitizen 转为类别（0/1）
df['SeniorCitizen'] = df['SeniorCitizen'].map({0: 'No', 1: 'Yes'})

# 4. 检查是否有重复
print('2. 重复记录:', df.duplicated(subset='customerID').sum())

# ============ 二、探索性分析：流失归因 ============
print('\n【二、流失归因分析】')

def churn_rate(col):
    """按某个分类字段分组，输出各组的流失率"""
    g = df.groupby(col)['Churn'].apply(lambda x: (x=='Yes').mean()*100).round(1).sort_values(ascending=False)
    return g

print('\n-- 合同类型（Contract）与流失率 --')
print(churn_rate('Contract'))

print('\n-- 支付方式（PaymentMethod）与流失率 --')
print(churn_rate('PaymentMethod'))

print('\n-- 是否电子账单（PaperlessBilling）与流失率 --')
print(churn_rate('PaperlessBilling'))

print('\n-- 网龄（tenure）分层与流失率 --')
df['tenure_bin'] = pd.cut(df['tenure'], bins=[-1, 12, 24, 48, 100], labels=['0-12月', '13-24月', '25-48月', '49月+'])
print(churn_rate('tenure_bin'))

# 关键交叉：合同类型 x 支付方式的流失率
print('\n-- 交叉洞察：按月付费 + 电子支票 是最危险组合 --')
df['contract_pay'] = df['Contract'] + ' / ' + df['PaymentMethod']
cross = df.groupby('contract_pay')['Churn'].agg(['count', lambda x: (x=='Yes').mean()*100]).round(1)
cross.columns = ['人数', '流失率%']
print(cross.sort_values('流失率%', ascending=False).head(6))

# 月度费用与流失的关系
print('\n-- 月度费用（MonthlyCharges）与流失 --')
df['charge_bin'] = pd.qcut(df['MonthlyCharges'], 4, labels=['Q1最低', 'Q2', 'Q3', 'Q4最高'])
print(churn_rate('charge_bin'))

# ============ 三、建模：逻辑回归 ============
print('\n【三、逻辑回归建模】')

# 特征工程：全部用数值编码
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, confusion_matrix, classification_report

# 选特征（去掉 id、目标列、以及临时分箱列）
feature_cols = ['gender', 'SeniorCitizen', 'Partner', 'Dependents', 'tenure',
                'PhoneService', 'MultipleLines', 'InternetService', 'OnlineSecurity',
                'OnlineBackup', 'DeviceProtection', 'TechSupport', 'StreamingTV',
                'StreamingMovies', 'Contract', 'PaperlessBilling', 'PaymentMethod',
                'MonthlyCharges', 'TotalCharges']

X = df[feature_cols].copy()
y = (df['Churn'] == 'Yes').astype(int)

# 对分类变量做标签编码
cat_cols = X.select_dtypes(include='object').columns
for c in cat_cols:
    X[c] = LabelEncoder().fit_transform(X[c])

# 划分训练/测试集
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.3, random_state=42, stratify=y)

# 数值特征标准化（让逻辑回归稳定收敛，系数可比较）
scaler = StandardScaler()
X_train = scaler.fit_transform(X_train)
X_test = scaler.transform(X_test)

# 训练逻辑回归
lr = LogisticRegression(max_iter=2000, random_state=42)
lr.fit(X_train, y_train)

y_prob = lr.predict_proba(X_test)[:, 1]
y_pred = lr.predict(X_test)

auc = roc_auc_score(y_test, y_prob)
cm = confusion_matrix(y_test, y_pred)
print('测试集 AUC: %.3f' % auc)
print('混淆矩阵 (TN, FP / FN, TP):')
print(cm)
tn, fp, fn, tp = cm.ravel()
print('召回率(抓到真流失): %.1f%%' % (tp/(tp+fn)*100))
print('精确率(报流失里的真流失): %.1f%%' % (tp/(tp+fp)*100))

# 特征重要性：看系数最大的正/负向特征
coef = pd.Series(lr.coef_[0], index=X.columns).sort_values(ascending=False)
print('\n-- 促使流失的因素（系数为正）Top 5 --')
print(coef.head(5).round(3))
print('\n-- 抑制流失的因素（系数为负）Top 5 --')
print(coef.tail(5).round(3))

# ============ 四、汇总关键结论 ============
print('\n【四、关键结论】')
print('1. 流失率最高群体：按月合同 + 电子支票支付')
print('2. 网龄越短流失率越高，首年（0-12月）是流失高发期')
print('3. 模型 AUC %.3f，能有效识别流失高风险客户' % auc)
print('4. 可干预建议：对新客户引导年付/自动扣款、首年定向关怀')
