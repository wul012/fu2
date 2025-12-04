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
import math
import joblib

if sys.platform == 'win32':
    os.system('chcp 65001 >nul 2>&1')
    sys.stdout.reconfigure(encoding='utf-8')

SYMBOLS = ['USDCNY=X', 'DX-Y.NYB', 'GC=F', 'CL=F', 'EURUSD=X']
TARGET = 'USDCNY=X'


def make_features(df, lags=(1,2,5), windows=(5,10), ewm_spans=(5,10)):
    ret = df.pct_change()
    feat_df = pd.DataFrame(index=df.index)
    for col in ret.columns:
        r = ret[col]
        for lag in lags:
            feat_df[f"{col}_ret_lag{lag}"] = r.shift(lag)
        for w in windows:
            feat_df[f"{col}_ret_ma{w}"] = r.rolling(w).mean()
        for s in ewm_spans:
            feat_df[f"{col}_ret_ewm{s}"] = r.ewm(span=s, adjust=False).mean()
    return feat_df, ret


def label_absolute(df_target, horizon, thr):
    future = df_target.shift(-horizon)
    fut_ret = (future / df_target - 1.0)
    y = pd.Series(np.nan, index=df_target.index)
    y[fut_ret > thr] = 1
    y[fut_ret < -thr] = 0
    return y


def label_adaptive(df_target, ret_target, horizon, k=0.75, vol_win=10):
    # 基于历史日收益率的滚动波动率估计，并按 sqrt(h) 放大
    vol = ret_target.rolling(vol_win).std()
    thr_t = k * vol * math.sqrt(horizon)
    future = df_target.shift(-horizon)
    fut_ret = (future / df_target - 1.0)
    y = pd.Series(np.nan, index=df_target.index)
    y[fut_ret > thr_t] = 1
    y[fut_ret < -thr_t] = 0
    return y


def split_time_series(X, y, train_ratio=0.6, val_ratio=0.2):
    n = len(y)
    i_train_end = int(n * train_ratio)
    i_val_end = int(n * (train_ratio + val_ratio))
    return (X.iloc[:i_train_end], y.iloc[:i_train_end],
            X.iloc[i_train_end:i_val_end], y.iloc[i_train_end:i_val_end],
            X.iloc[i_val_end:], y.iloc[i_val_end:])


def sweep_threshold_with_recall(y, p, recall_min=0.5, t_min=0.3, t_max=0.7, step=0.01):
    best = None
    t = t_min
    while t <= t_max + 1e-9:
        y_pred = (p >= t).astype(int)
        rec = recall_score(y, y_pred, zero_division=0)
        acc = accuracy_score(y, y_pred)
        f1 = f1_score(y, y_pred, zero_division=0)
        bacc = balanced_accuracy_score(y, y_pred)
        if rec >= recall_min:
            item = (acc, f1, bacc, t)
            if best is None or item > best:
                best = item
        t += step
    if best is None:
        return None
    return {'thr': best[-1], 'acc': best[0], 'f1': best[1], 'bacc': best[2]}


def train_and_select(mode='adaptive'):
    df = align_multiple_series(SYMBOLS, start_date='2024-01-01')
    if df.empty:
        print('❌ 对齐数据为空')
        return

    feat_df, ret_df = make_features(df)

    horizons = [5, 7, 10]
    abs_thrs = [0.0005, 0.001, 0.0015]
    k_list = [0.5, 0.75, 1.0]
    vol_win = 10

    results = []
    for h in horizons:
        if mode == 'absolute':
            label_specs = [('absolute', thr) for thr in abs_thrs]
        else:
            label_specs = [('adaptive', k) for k in k_list]

        for lt, val in label_specs:
            if lt == 'absolute':
                y = label_absolute(df[TARGET], h, val)
            else:
                y = label_adaptive(df[TARGET], ret_df[TARGET], h, k=val, vol_win=vol_win)

            Xy = feat_df.copy()
            Xy['target'] = y
            Xy = Xy.dropna()
            if len(Xy) < 150:
                print(f"[h={h}, {lt}={val}] 样本不足: {len(Xy)}")
                continue

            X = Xy.drop(columns=['target'])
            y = Xy['target'].astype(int)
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
            tuned = sweep_threshold_with_recall(yva, p_val, recall_min=0.5)
            if tuned is None:
                print(f"[h={h}, {lt}={val}] 无法满足召回≥50%，跳过")
                continue
            thr = tuned['thr']

            p_test = calib.predict_proba(Xte_s)[:,1]
            y_pred = (p_test >= thr).astype(int)

            acc = accuracy_score(yte, y_pred)
            prec = precision_score(yte, y_pred, zero_division=0)
            rec = recall_score(yte, y_pred, zero_division=0)
            f1 = f1_score(yte, y_pred, zero_division=0)
            bacc = balanced_accuracy_score(yte, y_pred)

            print(f"[h={h}, {lt}={val}] -> Test Acc={acc:.2%}, Rec={rec:.2%}, F1={f1:.2%}, BAcc={bacc:.2%}, thr*={thr:.2f}")

            results.append({
                'mode': lt,
                'val': float(val),
                'h': h,
                'thr': float(thr),
                'acc': float(acc),
                'prec': float(prec),
                'rec': float(rec),
                'f1': float(f1),
                'bacc': float(bacc),
                'model': calib,
                'scaler': scaler,
                'feature_names': list(X.columns)
            })

    if not results:
        print('❌ 无满足召回≥50%的有效结果')
        return

    # 选择规则：先确保rec>=0.5，再按 acc -> f1 -> bacc 排序
    results = [r for r in results if r['rec'] >= 0.5]
    if not results:
        print('❌ 无满足召回≥50%的有效结果（所有组合）')
        return
    results.sort(key=lambda r: (r['acc'], r['f1'], r['bacc']))
    best = results[-1]

    print('\n' + '='*70)
    print(' 最佳（满足召回≥50%）')
    print('='*70)
    print(f"  mode={best['mode']} | val={best['val']} | horizon={best['h']} | thr*={best['thr']}")
    print(f"  Acc={best['acc']:.2%} | Prec={best['prec']:.2%} | Rec={best['rec']:.2%} | F1={best['f1']:.2%} | BAcc={best['bacc']:.2%}")

    save_path = f"models/direction_balanced_{best['mode']}_h{best['h']}_val{best['val']}_thr{best['thr']}.joblib".replace(' ', '')
    joblib.dump({
        'model': best['model'],
        'scaler': best['scaler'],
        'feature_names': best['feature_names'],
        'metadata': {
            'task_type': 'classification',
            'target_symbol': TARGET,
            'feature_symbols': SYMBOLS,
            'horizon': best['h'],
            'label_mode': best['mode'],
            'label_value': best['val'],
            'decision_threshold': best['thr']
        },
        'metrics': {
            'accuracy': best['acc'],
            'precision': best['prec'],
            'recall': best['rec'],
            'f1': best['f1'],
            'balanced_accuracy': best['bacc']
        }
    }, save_path)
    print(f"\n✅ 已保存: {save_path}")


if __name__ == '__main__':
    # 优先跑自适应阈值模式
    train_and_select('adaptive')
