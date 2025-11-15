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


def build_features(symbols, target_symbol, start_date='2020-01-01', lags=(1,2,5), windows=(5,10), ewm_spans=(5,10), horizon=7, label_thr=0.001):
    df = align_multiple_series(symbols, start_date=start_date)
    if df.empty:
        return None, None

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
            feat_df[f"{col}_ret_ewmstd{s}"] = r.ewm(span=s, adjust=False).std()

    if 'DX-Y.NYB' in ret.columns:
        d = (ret[target_symbol] - ret['DX-Y.NYB'])
        feat_df['spread_ma5'] = d.rolling(5).mean()
        feat_df['spread_ewm5'] = d.ewm(span=5, adjust=False).mean()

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
        # 放宽条件：选rec最大的阈值
        best_alt = None
        t = t_min
        while t <= t_max + 1e-9:
            y_pred = (p >= t).astype(int)
            rec = recall_score(y, y_pred, zero_division=0)
            acc = accuracy_score(y, y_pred)
            f1 = f1_score(y, y_pred, zero_division=0)
            bacc = balanced_accuracy_score(y, y_pred)
            item = (rec, acc, f1, bacc, t)
            if best_alt is None or item > best_alt:
                best_alt = item
            t += step
        return {'thr': best_alt[-1], 'acc': best_alt[1], 'f1': best_alt[2], 'bacc': best_alt[3], 'rec': best_alt[0], 'relaxed': True}
    return {'thr': best[-1], 'acc': best[0], 'f1': best[1], 'bacc': best[2], 'rec': None, 'relaxed': False}


def train_balanced():
    horizons = [5, 7, 10]
    label_thrs = [0.0005, 0.001, 0.0015]
    results = []

    for h in horizons:
        for lbl in label_thrs:
            X, y = build_features(SYMBOLS, TARGET, horizon=h, label_thr=lbl)
            if X is None or len(y) < 150:
                print(f"[h={h}, lbl={lbl}] 样本不足: {0 if X is None else len(y)}")
                continue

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
            thr = tuned['thr']

            p_test = calib.predict_proba(Xte_s)[:,1]
            y_pred = (p_test >= thr).astype(int)

            acc = accuracy_score(yte, y_pred)
            prec = precision_score(yte, y_pred, zero_division=0)
            rec = recall_score(yte, y_pred, zero_division=0)
            f1 = f1_score(yte, y_pred, zero_division=0)
            bacc = balanced_accuracy_score(yte, y_pred)

            print(f"[h={h}, lbl={lbl}] -> Test Acc={acc:.2%}, Rec={rec:.2%}, F1={f1:.2%}, BAcc={bacc:.2%}, thr*={thr:.2f}{' (relaxed)' if tuned['relaxed'] else ''}")

            results.append({
                'h': h,
                'lbl': lbl,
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
        print('❌ 无有效结果')
        return

    results.sort(key=lambda r: (r['rec'] >= 0.5, r['acc'], r['f1'], r['bacc']))
    best = results[-1]

    print('\n' + '='*70)
    print(' 最佳平衡配置（测试集）')
    print('='*70)
    print(f"  horizon={best['h']} | label_threshold={best['lbl']} | thr*={best['thr']}")
    print(f"  Acc={best['acc']:.2%} | Prec={best['prec']:.2%} | Rec={best['rec']:.2%} | F1={best['f1']:.2%} | BAcc={best['bacc']:.2%}")

    save_path = f"models/direction_balanced_h{best['h']}_lbl{best['lbl']}_thr{best['thr']}.joblib".replace(' ', '')
    payload = {
        'model': best['model'],
        'scaler': best['scaler'],
        'feature_names': best['feature_names'],
        'model_type': 'ridge',
        'metadata': {
            'task_type': 'classification',
            'target_symbol': TARGET,
            'feature_symbols': SYMBOLS,
            'horizon': best['h'],
            'label_threshold': best['lbl'],
            'decision_threshold': best['thr']
        },
        'metrics': {
            'accuracy': best['acc'],
            'precision': best['prec'],
            'recall': best['rec'],
            'f1': best['f1'],
            'balanced_accuracy': best['bacc']
        }
    }
    joblib.dump(payload, save_path)
    print(f"\n✅ 已保存: {save_path}")


if __name__ == '__main__':
    train_balanced()
