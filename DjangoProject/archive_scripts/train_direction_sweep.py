"""
方向（二分类）网格搜索：
- horizon ∈ {3,5,7}
- threshold ∈ {0.0, 0.0005, 0.001}
- 特征：仅基于收益率（ret）的滞后与均值，避免价格水平
- 模型：Logistic Regression（class_weight=balanced）
输出：每个组合的样本数、类占比、Acc/Prec/Recall/F1，并给出最佳方案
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

# 设置输出编码
if sys.platform == 'win32':
    os.system('chcp 65001 >nul 2>&1')
    sys.stdout.reconfigure(encoding='utf-8')


SYMBOLS = ['USDCNY=X', 'DX-Y.NYB', 'GC=F', 'CL=F', 'EURUSD=X']
TARGET = 'USDCNY=X'


def build_features(symbols, target_symbol, start_date='2024-01-01', lags=(1,2,5), windows=(5,10), horizon=5, threshold=0.0):
    """返回 X, y, meta(dict)
    y 定义：未来h天收益率 > threshold → 1；未来h天收益率 < -threshold → 0；介于阈值内的样本丢弃
    """
    df = align_multiple_series(symbols, start_date=start_date)
    if df.empty:
        return None, None, {'status': 'empty'}

    # 目标：未来h天收益率
    future = df[target_symbol].shift(-horizon)
    ret_future = (future / df[target_symbol] - 1.0)
    y = pd.Series(np.nan, index=df.index)
    y[ret_future > threshold] = 1
    y[ret_future < -threshold] = 0

    # 收益率
    ret = df.pct_change()

    feat_df = pd.DataFrame(index=df.index)
    for col in ret.columns:
        # 滞后
        for lag in lags:
            feat_df[f"{col}_ret_lag{lag}"] = ret[col].shift(lag)
        # 均值
        for w in windows:
            feat_df[f"{col}_ret_ma{w}"] = ret[col].rolling(w).mean()

    # 拼接目标并清理
    feat_df['target'] = y
    # 删除有缺失的样本（含阈值内的NaN标签）
    feat_df = feat_df.dropna()

    X = feat_df.drop(columns=['target'])
    y = feat_df['target'].astype(int)

    pos_ratio = y.mean() if len(y) else 0.0
    return X, y, {
        'status': 'ok',
        'samples': len(y),
        'features': X.shape[1],
        'pos_ratio': float(pos_ratio)
    }


def eval_config(h, thr):
    X, y, meta = build_features(SYMBOLS, TARGET, horizon=h, threshold=thr)
    if meta.get('status') != 'ok' or len(y) < 50:
        return {
            'horizon': h,
            'threshold': thr,
            'samples': meta.get('samples', 0),
            'features': meta.get('features', 0),
            'pos_ratio': meta.get('pos_ratio', 0.0),
            'acc': None, 'prec': None, 'rec': None, 'f1': None
        }

    # 时间顺序切分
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

    print(f"\n[h={h}, thr={thr}] -> n={meta['samples']}, feats={meta['features']}, pos_ratio={meta['pos_ratio']:.2f}")
    print(f"  Acc={acc:.2%}, Prec={prec:.2%}, Rec={rec:.2%}, F1={f1:.2%}")

    return {
        'horizon': h,
        'threshold': thr,
        'samples': meta['samples'],
        'features': meta['features'],
        'pos_ratio': meta['pos_ratio'],
        'acc': float(acc), 'prec': float(prec), 'rec': float(rec), 'f1': float(f1)
    }


def main():
    print("="*70)
    print(" 方向分类 网格搜索 (Logistic Regression)")
    print("="*70)

    horizons = [3, 5, 7]
    thresholds = [0.0, 0.0005, 0.001]

    results = []
    for h in horizons:
        for thr in thresholds:
            res = eval_config(h, thr)
            results.append(res)

    # 过滤有效结果并选择最佳（先按Acc，其次F1）
    valid = [r for r in results if r['acc'] is not None]
    if not valid:
        print("\n❌ 无有效结果")
        return

    best = sorted(valid, key=lambda r: (r['acc'], r['f1']))[-1]

    print("\n" + "="*70)
    print(" 最佳配置")
    print("="*70)
    print(f"  horizon = {best['horizon']}")
    print(f"  threshold = {best['threshold']}")
    print(f"  samples = {best['samples']}, features = {best['features']}, pos_ratio = {best['pos_ratio']:.2f}")
    print(f"  Acc = {best['acc']:.2%}, Prec = {best['prec']:.2%}, Rec = {best['rec']:.2%}, F1 = {best['f1']:.2%}")


if __name__ == '__main__':
    main()
