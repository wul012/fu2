"""
固定选择方案B：
- horizon=10, label_threshold=0.0015
- 训练：LogisticRegression + 概率校准(sigmoid)
- 验证集阈值扫描：约束召回率>=50%，最大化 Accuracy 次选 F1
- 保存为最终模型：models/direction_final.joblib
"""
import os
import sys
import django

sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'DjangoProject.settings')
django.setup()

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, balanced_accuracy_score
from api.data_cleaning import align_multiple_series
import joblib

if sys.platform == 'win32':
    os.system('chcp 65001 >nul 2>&1')
    sys.stdout.reconfigure(encoding='utf-8')

SYMBOLS = ['USDCNY=X', 'DX-Y.NYB', 'GC=F', 'CL=F', 'EURUSD=X']
TARGET = 'USDCNY=X'
HORIZON = 10
LABEL_THR = 0.0015


def build_features(start_date='2020-01-01', lags=(1,2,5), windows=(5,10)):
    df = align_multiple_series(SYMBOLS, start_date=start_date)
    if df.empty:
        return None, None
    ret = df.pct_change()
    feat_df = pd.DataFrame(index=df.index)
    for col in ret.columns:
        for lag in lags:
            feat_df[f"{col}_ret_lag{lag}"] = ret[col].shift(lag)
        for w in windows:
            feat_df[f"{col}_ret_ma{w}"] = ret[col].rolling(w).mean()
    # 标签
    future = df[TARGET].shift(-HORIZON)
    fut_ret = (future / df[TARGET] - 1.0)
    y = pd.Series(np.nan, index=df.index)
    y[fut_ret > LABEL_THR] = 1
    y[fut_ret < -LABEL_THR] = 0
    feat_df['target'] = y
    feat_df = feat_df.dropna()
    X = feat_df.drop(columns=['target'])
    y = feat_df['target'].astype(int)
    return X, y


def split_time_series(X, y, train_ratio=0.6, val_ratio=0.2):
    n = len(y)
    i_train_end = int(n * train_ratio)
    i_val_end = int(n * (train_ratio + val_ratio))
    return (X.iloc[:i_train_end], y.iloc[:i_train_end],
            X.iloc[i_train_end:i_val_end], y.iloc[i_train_end:i_val_end],
            X.iloc[i_val_end:], y.iloc[i_val_end:])


def tune_threshold_with_recall(y, p, recall_min=0.5, t_min=0.3, t_max=0.7, step=0.01):
    best = None
    t = t_min
    while t <= t_max + 1e-9:
        y_pred = (p >= t).astype(int)
        rec = recall_score(y, y_pred, zero_division=0)
        acc = accuracy_score(y, y_pred)
        f1 = f1_score(y, y_pred, zero_division=0)
        if rec >= recall_min:
            item = (acc, f1, t)
            if best is None or item > best:
                best = item
        t += step
    if best is None:
        # 选rec最大的阈值
        best_alt = None
        t = t_min
        while t <= t_max + 1e-9:
            y_pred = (p >= t).astype(int)
            rec = recall_score(y, y_pred, zero_division=0)
            acc = accuracy_score(y, y_pred)
            f1 = f1_score(y, y_pred, zero_division=0)
            item = (rec, acc, f1, t)
            if best_alt is None or item > best_alt:
                best_alt = item
            t += step
        return best_alt[2]
    return best[2]


def main():
    print('='*70)
    print(' 方向分类（方案B）最终训练')
    print('='*70)
    X, y = build_features()
    if X is None:
        print('❌ 特征为空')
        return
    Xtr, ytr, Xva, yva, Xte, yte = split_time_series(X, y)
    scaler = StandardScaler()
    Xtr_s = scaler.fit_transform(Xtr)
    Xva_s = scaler.transform(Xva)
    Xte_s = scaler.transform(Xte)
    base = LogisticRegression(solver='liblinear', max_iter=1000, class_weight='balanced', C=1.0, penalty='l2')
    base.fit(Xtr_s, ytr)
    calib = CalibratedClassifierCV(base, method='sigmoid', cv='prefit')
    calib.fit(Xva_s, yva)
    p_val = calib.predict_proba(Xva_s)[:,1]
    thr = tune_threshold_with_recall(yva, p_val, recall_min=0.5)
    p_test = calib.predict_proba(Xte_s)[:,1]
    y_pred = (p_test >= thr).astype(int)
    acc = accuracy_score(yte, y_pred)
    prec = precision_score(yte, y_pred, zero_division=0)
    rec = recall_score(yte, y_pred, zero_division=0)
    f1 = f1_score(yte, y_pred, zero_division=0)
    bacc = balanced_accuracy_score(yte, y_pred)
    print(f"\n📊 测试集: Acc={acc:.2%}, Prec={prec:.2%}, Rec={rec:.2%}, F1={f1:.2%}, BAcc={bacc:.2%}, thr*={thr:.2f}")
    save_path = 'models/direction_final.joblib'
    joblib.dump({
        'model': calib,
        'scaler': scaler,
        'feature_names': list(X.columns),
        'metadata': {
            'task_type': 'classification',
            'target_symbol': TARGET,
            'feature_symbols': SYMBOLS,
            'horizon': HORIZON,
            'label_threshold': LABEL_THR,
            'decision_threshold': float(thr),
            'start_date': '2020-01-01'
        },
        'metrics': {
            'accuracy': float(acc),
            'precision': float(prec),
            'recall': float(rec),
            'f1': float(f1),
            'balanced_accuracy': float(bacc)
        }
    }, save_path)
    print(f"\n✅ 最终模型已保存: {save_path}")


if __name__ == '__main__':
    main()
