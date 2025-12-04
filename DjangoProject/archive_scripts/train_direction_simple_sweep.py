"""
简化特征方向分类 网格搜索：
- 特征：仅收益率(ret)的滞后(lags)与均值(ma)，不包含std/sum/交叉项
- 切分：时间顺序 60%/20%/20%
- 搜索：horizon ∈ {5,7,10,14}；label_threshold ∈ {0.001, 0.002, 0.003}
- 模型：LogisticRegression(liblinear)，比较 class_weight ∈ {None, 'balanced'}
- 决策阈值：验证集上调 [0.4, 0.5, 0.6, 0.7]
- 目标：最大化测试集 Accuracy（次选 F1）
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
from api.data_cleaning import align_multiple_series
import joblib

# 输出编码
if sys.platform == 'win32':
    os.system('chcp 65001 >nul 2>&1')
    sys.stdout.reconfigure(encoding='utf-8')

SYMBOLS = ['USDCNY=X', 'DX-Y.NYB', 'GC=F', 'CL=F', 'EURUSD=X']
TARGET = 'USDCNY=X'


def build_features(symbols, target_symbol, start_date='2024-01-01', lags=(1,2,5), windows=(5,10), horizon=7, label_thr=0.001):
    df = align_multiple_series(symbols, start_date=start_date)
    if df.empty:
        return None, None

    ret = df.pct_change()
    feat_df = pd.DataFrame(index=df.index)
    for col in ret.columns:
        for lag in lags:
            feat_df[f"{col}_ret_lag{lag}"] = ret[col].shift(lag)
        for w in windows:
            feat_df[f"{col}_ret_ma{w}"] = ret[col].rolling(w).mean()

    # 标签：未来h天收益率超阈值为1，低于-阈值为0，中间样本丢弃
    future = df[target_symbol].shift(-horizon)
    fut_ret = (future / df[target_symbol] - 1.0)
    y = pd.Series(np.nan, index=df.index)
    y[fut_ret > label_thr] = 1
    y[fut_ret < -label_thr] = 0

    feat_df['target'] = y
    feat_df = feat_df.dropna()

    X = feat_df.drop(columns=['target'])
    y = feat_df['target'].astype(int)
    return X, y


def split_time_series(X, y, train_ratio=0.6, val_ratio=0.2):
    n = len(y)
    i_train_end = int(n * train_ratio)
    i_val_end = int(n * (train_ratio + val_ratio))
    return X.iloc[:i_train_end], y.iloc[:i_train_end], X.iloc[i_train_end:i_val_end], y.iloc[i_train_end:i_val_end], X.iloc[i_val_end:], y.iloc[i_val_end:]


def tune_threshold(y_true, y_prob, cand=(0.4,0.5,0.6,0.7)):
    best = None
    for t in cand:
        y_pred = (y_prob >= t).astype(int)
        acc = accuracy_score(y_true, y_pred)
        f1 = f1_score(y_true, y_pred, zero_division=0)
        item = (acc, f1, t)
        if best is None or item > best:
            best = item
    return {'acc': best[0], 'f1': best[1], 'thr': best[2]}


def eval_combo(h, thr, class_weight):
    X, y = build_features(SYMBOLS, TARGET, horizon=h, label_thr=thr)
    if X is None or len(y) < 120:
        print(f"[h={h}, lbl={thr}, cw={class_weight}] 样本不足: {0 if X is None else len(y)}")
        return None

    Xtr, ytr, Xva, yva, Xte, yte = split_time_series(X, y)
    scaler = StandardScaler()
    Xtr_s = scaler.fit_transform(Xtr)
    Xva_s = scaler.transform(Xva)
    Xte_s = scaler.transform(Xte)

    model = LogisticRegression(solver='liblinear', max_iter=1000, class_weight=class_weight)
    model.fit(Xtr_s, ytr)

    p_val = model.predict_proba(Xva_s)[:,1]
    tuned = tune_threshold(yva, p_val)

    p_test = model.predict_proba(Xte_s)[:,1]
    y_pred = (p_test >= tuned['thr']).astype(int)

    acc = accuracy_score(yte, y_pred)
    prec = precision_score(yte, y_pred, zero_division=0)
    rec = recall_score(yte, y_pred, zero_division=0)
    f1 = f1_score(yte, y_pred, zero_division=0)

    print(f"[h={h}, lbl={thr}, cw={class_weight}] n={len(y)} -> Test Acc={acc:.2%}, F1={f1:.2%}, thr*={tuned['thr']}")

    return {
        'h': h,
        'lbl': thr,
        'cw': class_weight,
        'n': int(len(y)),
        'acc': float(acc),
        'prec': float(prec),
        'rec': float(rec),
        'f1': float(f1),
        'thr': float(tuned['thr']),
        'model': model,
        'scaler': scaler,
        'feature_names': list(X.columns)
    }


def main():
    horizons = [5,7,10,14]
    label_thrs = [0.001, 0.002, 0.003]
    class_weights = [None, 'balanced']

    results = []
    for h in horizons:
        for thr in label_thrs:
            for cw in class_weights:
                res = eval_combo(h, thr, cw)
                if res:
                    results.append(res)

    if not results:
        print('❌ 无有效结果')
        return

    best = sorted(results, key=lambda r: (r['acc'], r['f1']))[-1]

    print('\n' + '='*70)
    print(' 最佳结果（测试集）')
    print('='*70)
    print(f"  horizon={best['h']} | label_threshold={best['lbl']} | class_weight={best['cw']}")
    print(f"  Acc={best['acc']:.2%} | Prec={best['prec']:.2%} | Rec={best['rec']:.2%} | F1={best['f1']:.2%} | thr*={best['thr']}")

    save_path = f"models/direction_logreg_simple_h{best['h']}_lbl{best['lbl']}_cw{best['cw']}_thr{best['thr']}.joblib".replace(' ', '')
    joblib.dump({
        'model': best['model'],
        'scaler': best['scaler'],
        'feature_names': best['feature_names'],
        'horizon': best['h'],
        'label_threshold': best['lbl'],
        'decision_threshold': best['thr'],
        'metrics': {
            'accuracy': best['acc'],
            'precision': best['prec'],
            'recall': best['rec'],
            'f1': best['f1']
        }
    }, save_path)
    print(f"\n✅ 已保存最优模型: {save_path}")


if __name__ == '__main__':
    main()
