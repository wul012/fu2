"""
方向（二分类）训练脚本：
- 只用收益率（return）派生特征，避免价格水平引入趋势性
- 目标：未来H天后的方向（上涨=1/下跌=0）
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
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score
from sklearn.model_selection import train_test_split
from api.data_cleaning import align_multiple_series
import joblib

# 设置输出编码
if sys.platform == 'win32':
    os.system('chcp 65001 >nul 2>&1')
    sys.stdout.reconfigure(encoding='utf-8')


def build_features(symbols, target_symbol, start_date='2024-01-01', lags=(1,2,5), windows=(5,10), horizon=5):
    df = align_multiple_series(symbols, start_date=start_date)
    if df.empty:
        print("❌ 对齐数据为空")
        return pd.DataFrame(), None

    # 构造目标（基于价格，预测H天后是否上涨）
    future = df[target_symbol].shift(-horizon)
    target = (future > df[target_symbol]).astype(int)

    # 计算收益率
    ret = df.pct_change().dropna()

    # 特征工程：只在收益率上做
    feats = []
    feat_df = pd.DataFrame(index=ret.index)

    for col in ret.columns:
        # 滞后
        for lag in lags:
            name = f"{col}_ret_lag{lag}"
            feat_df[name] = ret[col].shift(lag)
            feats.append(name)
        # 均值
        for w in windows:
            name = f"{col}_ret_ma{w}"
            feat_df[name] = ret[col].rolling(w).mean()
            feats.append(name)

    # 对齐目标
    feat_df['target'] = target
    feat_df = feat_df.dropna()

    X = feat_df.drop(columns=['target'])
    y = feat_df['target'].astype(int)

    return X, y


def train_and_eval(X, y, model_type='logreg', model_path='models/direction_logreg.joblib'):
    # 按时间顺序切分
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, shuffle=False)

    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_test_s  = scaler.transform(X_test)

    if model_type == 'logreg':
        model = LogisticRegression(solver='liblinear', max_iter=1000)
    else:
        model = RandomForestClassifier(n_estimators=300, max_depth=6, random_state=42)

    model.fit(X_train_s, y_train)
    y_pred = model.predict(X_test_s)

    acc = accuracy_score(y_test, y_pred)
    prec = precision_score(y_test, y_pred, zero_division=0)
    rec = recall_score(y_test, y_pred, zero_division=0)
    f1 = f1_score(y_test, y_pred, zero_division=0)

    print(f"\n📊 测试集指标 ({model_type}):")
    print(f"  准确率: {acc:.2%}")
    print(f"  精确率: {prec:.2%}")
    print(f"  召回率: {rec:.2%}")
    print(f"  F1: {f1:.2%}")

    # 保存
    joblib.dump({'model': model, 'scaler': scaler, 'feature_names': list(X.columns)}, model_path)
    print(f"✅ 模型已保存: {model_path}")

    # 返回重要性/系数
    if model_type == 'logreg':
        coefs = np.abs(model.coef_[0])
    else:
        coefs = model.feature_importances_
    top_idx = np.argsort(coefs)[-10:][::-1]
    print("\n🔝 Top 10 特征：")
    for i in top_idx:
        print(f"  {X.columns[i]:30s} : {coefs[i]:.6f}")


def main():
    print("="*70)
    print(" 二分类（方向）训练")
    print("="*70)

    symbols = ['USDCNY=X', 'DX-Y.NYB', 'GC=F', 'CL=F', 'EURUSD=X']
    target = 'USDCNY=X'
    horizon = 5

    X, y = build_features(symbols, target, start_date='2024-01-01', lags=(1,2,5), windows=(5,10), horizon=horizon)
    if X.empty:
        return

    print(f"样本数: {len(y)}, 特征数: {X.shape[1]}")

    # 逻辑回归
    train_and_eval(X, y, 'logreg', model_path='models/direction_logreg_h5.joblib')

    # 随机森林（对比）
    train_and_eval(X, y, 'rf', model_path='models/direction_rf_h5.joblib')


if __name__ == '__main__':
    main()
