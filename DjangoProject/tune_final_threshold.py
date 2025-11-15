"""
微调最终模型阈值：
- 读取 models/direction_final.joblib（方案B）
- 重建特征（2020-01-01 起，h=10，label_thr=0.0015）并按时间 60/20/20 切分
- 使用已保存的 scaler 与校准后的模型计算验证/测试概率
- 在验证集上扫描阈值 [0.40, 0.60] 步长 0.01，优先满足 Recall≥0.70，否则≥0.60，否则≥0.50；在满足约束中最大化 Accuracy，其次 F1
- 用所选阈值评估测试集并保存新模型为 models/direction_final_tuned.joblib
"""
import os
import sys
import django

# Django 环境
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'DjangoProject.settings')
django.setup()

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, balanced_accuracy_score
import joblib
from api.data_cleaning import align_multiple_series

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


def pick_threshold(y_val, p_val):
    # 三档约束：0.70 -> 0.60 -> 0.50
    for rec_min in (0.70, 0.60, 0.50):
        best = None
        t = 0.40
        while t <= 0.60 + 1e-9:
            y_pred = (p_val >= t).astype(int)
            rec = recall_score(y_val, y_pred, zero_division=0)
            acc = accuracy_score(y_val, y_pred)
            f1 = f1_score(y_val, y_pred, zero_division=0)
            if rec >= rec_min:
                item = (acc, f1, t)
                if best is None or item > best:
                    best = item
            t += 0.01
        if best is not None:
            return best[2], rec_min
    # 找不到则回退为使 F1 最大的阈值
    best_any = None
    t = 0.40
    while t <= 0.60 + 1e-9:
        y_pred = (p_val >= t).astype(int)
        f1 = f1_score(y_val, y_pred, zero_division=0)
        acc = accuracy_score(y_val, y_pred)
        item = (f1, acc, t)
        if best_any is None or item > best_any:
            best_any = item
        t += 0.01
    return best_any[2], None


def main():
    # 读取已训练模型
    src_path = 'models/direction_final.joblib'
    if not os.path.exists(src_path):
        print('❌ 未找到已保存的最终模型: ', src_path)
        return
    payload = joblib.load(src_path)
    model = payload['model']
    scaler = payload['scaler']
    feat_names = payload['feature_names']
    old_thr = float(payload.get('metadata', {}).get('decision_threshold', 0.43))

    # 重建数据
    X, y = build_features()
    if X is None:
        print('❌ 特征构建失败')
        return
    # 按训练时的列顺序对齐
    X = X.reindex(columns=feat_names)

    Xtr, ytr, Xva, yva, Xte, yte = split_time_series(X, y)

    # 使用已保存的 scaler 变换
    Xva_s = scaler.transform(Xva)
    Xte_s = scaler.transform(Xte)

    # 验证集概率
    if hasattr(model, 'predict_proba'):
        p_val = model.predict_proba(Xva_s)[:,1]
        p_test = model.predict_proba(Xte_s)[:,1]
    else:
        # CalibratedClassifierCV 应该有 predict_proba；兜底
        from scipy.special import expit
        p_val = expit(model.decision_function(Xva_s))
        p_test = expit(model.decision_function(Xte_s))

    thr, target_rec = pick_threshold(yva, p_val)

    # 测试集评估
    y_pred = (p_test >= thr).astype(int)
    acc = accuracy_score(yte, y_pred)
    prec = precision_score(yte, y_pred, zero_division=0)
    rec = recall_score(yte, y_pred, zero_division=0)
    f1 = f1_score(yte, y_pred, zero_division=0)
    bacc = balanced_accuracy_score(yte, y_pred)

    print('\n' + '='*70)
    print(' 阈值微调完成（基于验证集）')
    print('='*70)
    print(f"  旧阈值: {old_thr:.2f} | 新阈值: {thr:.2f} | 目标Rec下限: {target_rec}")
    print(f"  测试集: Acc={acc:.2%} | Prec={prec:.2%} | Rec={rec:.2%} | F1={f1:.2%} | BAcc={bacc:.2%}")

    # 保存微调版本
    dst_path = 'models/direction_final_tuned.joblib'
    payload['metadata']['decision_threshold'] = float(thr)
    payload['metrics'] = {
        'accuracy': float(acc),
        'precision': float(prec),
        'recall': float(rec),
        'f1': float(f1),
        'balanced_accuracy': float(bacc)
    }
    joblib.dump(payload, dst_path)
    print(f"\n✅ 已保存微调模型: {dst_path}")


if __name__ == '__main__':
    main()
