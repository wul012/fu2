"""
最终训练脚本：使用网格搜索的最佳配置
- 模型：Logistic Regression（class_weight=balanced）
- horizon = 7, threshold = 0.001
- 特征：仅收益率的滞后与滚动均值
- 输出：准确率/精确率/召回率/F1，并保存模型
"""
import os
import sys
import django

# 设置Django环境
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'DjangoProject.settings')
django.setup()

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score
from sklearn.model_selection import train_test_split
from api.data_cleaning import align_multiple_series
import joblib

# 设置输出编码
if sys.platform == 'win32':
    os.system('chcp 65001 >nul 2>&1')
    sys.stdout.reconfigure(encoding='utf-8')

SYMBOLS = ['USDCNY=X', 'DX-Y.NYB', 'GC=F', 'CL=F', 'EURUSD=X']
TARGET = 'USDCNY=X'
HORIZON = 7
THRESHOLD = 0.001


def build_features(symbols, target_symbol, start_date='2024-01-01', lags=(1,2,5), windows=(5,10), horizon=HORIZON, threshold=THRESHOLD):
    df = align_multiple_series(symbols, start_date=start_date)
    if df.empty:
        print('❌ 对齐数据为空')
        return None, None

    future = df[target_symbol].shift(-horizon)
    ret_future = (future / df[target_symbol] - 1.0)
    y = pd.Series(np.nan, index=df.index)
    y[ret_future > threshold] = 1
    y[ret_future < -threshold] = 0

    ret = df.pct_change()

    feat_df = pd.DataFrame(index=df.index)
    for col in ret.columns:
        for lag in lags:
            feat_df[f"{col}_ret_lag{lag}"] = ret[col].shift(lag)
        for w in windows:
            feat_df[f"{col}_ret_ma{w}"] = ret[col].rolling(w).mean()

    feat_df['target'] = y
    feat_df = feat_df.dropna()

    X = feat_df.drop(columns=['target'])
    y = feat_df['target'].astype(int)

    print(f"样本数: {len(y)}, 特征数: {X.shape[1]}, 正类占比: {y.mean():.2f}")
    return X, y


def main():
    print('='*70)
    print(' 最佳配置训练 (Logistic Regression)')
    print('='*70)

    X, y = build_features(SYMBOLS, TARGET)
    if X is None:
        return

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, shuffle=False)

    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_test_s = scaler.transform(X_test)

    model = LogisticRegression(solver='liblinear', max_iter=1000, class_weight='balanced')
    model.fit(X_train_s, y_train)
    y_pred = model.predict(X_test_s)

    acc = accuracy_score(y_test, y_pred)
    prec = precision_score(y_test, y_pred, zero_division=0)
    rec = recall_score(y_test, y_pred, zero_division=0)
    f1 = f1_score(y_test, y_pred, zero_division=0)

    print('\n📊 测试集指标:')
    print(f'  准确率: {acc:.2%}')
    print(f'  精确率: {prec:.2%}')
    print(f'  召回率: {rec:.2%}')
    print(f'  F1: {f1:.2%}')

    save_path = f'models/direction_logreg_h{HORIZON}_thr{THRESHOLD}.joblib'
    joblib.dump({'model': model, 'scaler': scaler, 'feature_names': list(X.columns), 'horizon': HORIZON, 'threshold': THRESHOLD}, save_path)
    print(f'\n✅ 模型已保存: {save_path}')


if __name__ == '__main__':
    main()
