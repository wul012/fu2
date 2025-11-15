"""
方向分类集成（Ensemble）训练：
- 基模型：Logistic Regression，特征为收益率的滞后与滚动均值
- horizons = [5, 7, 10]
- 标签阈值 label_thr = 0.001
- 切分：时间顺序 60%/20%/20%
- 基模型内调参：C ∈ {0.5, 1.0, 2.0}，penalty ∈ {'l1','l2'}，class_weight='balanced'
- 阈值：在验证集上按“平衡准确率”优先（balanced accuracy），其次F1，搜索 thr ∈ {0.4, 0.5, 0.6, 0.7}
- 集成：对验证与测试的各模型概率做日期对齐后平均，再在验证集上调阈值，输出测试集指标
- 保存：保存每个子模型及集成配置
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
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, balanced_accuracy_score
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
    return (X.iloc[:i_train_end], y.iloc[:i_train_end],
            X.iloc[i_train_end:i_val_end], y.iloc[i_train_end:i_val_end],
            X.iloc[i_val_end:], y.iloc[i_val_end:])


def tune_threshold_balanced(y_true, y_prob, cand=(0.4,0.5,0.6,0.7)):
    best = None
    for t in cand:
        y_pred = (y_prob >= t).astype(int)
        bacc = balanced_accuracy_score(y_true, y_pred)
        f1 = f1_score(y_true, y_pred, zero_division=0)
        item = (bacc, f1, t)
        if best is None or item > best:
            best = item
    return {'bacc': best[0], 'f1': best[1], 'thr': best[2]}


def train_single(h, label_thr=0.001):
    X, y = build_features(SYMBOLS, TARGET, horizon=h, label_thr=label_thr)
    if X is None or len(y) < 150:
        print(f"[h={h}] 样本不足: {0 if X is None else len(y)}")
        return None

    Xtr, ytr, Xva, yva, Xte, yte = split_time_series(X, y)

    best_cfg = None
    best_val = None
    grid_C = [0.5, 1.0, 2.0]
    grid_penalty = ['l1', 'l2']

    for C in grid_C:
        for pen in grid_penalty:
            try:
                scaler = StandardScaler()
                Xtr_s = scaler.fit_transform(Xtr)
                Xva_s = scaler.transform(Xva)
                Xte_s = scaler.transform(Xte)

                model = LogisticRegression(solver='liblinear', max_iter=1000, class_weight='balanced', C=C, penalty=pen)
                model.fit(Xtr_s, ytr)

                p_val = model.predict_proba(Xva_s)[:,1]
                tuned = tune_threshold_balanced(yva, p_val)
                val_item = (tuned['bacc'], tuned['f1'])

                if best_val is None or val_item > best_val:
                    best_val = val_item
                    best_cfg = {
                        'C': C, 'penalty': pen,
                        'scaler': scaler,
                        'model': model,
                        'thr': tuned['thr'],
                        'val_bacc': tuned['bacc'],
                        'val_f1': tuned['f1'],
                        'p_val': p_val,
                        'y_val': yva.copy(),
                        'Xte_s': Xte_s, 'y_te': yte.copy(),
                        'val_index': Xva.index,
                        'test_index': Xte.index
                    }
            except Exception as e:
                # 某些组合可能因数据问题失败
                continue

    if not best_cfg:
        print(f"[h={h}] 未找到有效配置")
        return None

    # 计算测试集概率
    p_test = best_cfg['model'].predict_proba(best_cfg['Xte_s'])[:,1]
    return {
        'horizon': h,
        'thr_label': label_thr,
        'C': best_cfg['C'],
        'penalty': best_cfg['penalty'],
        'decision_thr': best_cfg['thr'],
        'val_index': best_cfg['val_index'],
        'test_index': best_cfg['test_index'],
        'p_val': pd.Series(best_cfg['p_val'], index=best_cfg['val_index']),
        'y_val': best_cfg['y_val'],
        'p_test': pd.Series(p_test, index=best_cfg['test_index']),
        'y_test': best_cfg['y_te'],
        'scaler': best_cfg['scaler'],
        'model': best_cfg['model']
    }


def ensemble_and_report(models):
    # 对齐验证集索引
    val_idx = set(models[0]['val_index'])
    test_idx = set(models[0]['test_index'])
    for m in models[1:]:
        val_idx &= set(m['val_index'])
        test_idx &= set(m['test_index'])
    val_idx = sorted(list(val_idx))
    test_idx = sorted(list(test_idx))
    if not val_idx or not test_idx:
        print('❌ 集合后无交集样本')
        return

    # 平均概率
    p_val_stack = np.vstack([m['p_val'].reindex(val_idx).values for m in models])
    p_val_mean = p_val_stack.mean(axis=0)
    y_val = models[0]['y_val'].reindex(val_idx)

    tuned = tune_threshold_balanced(y_val, p_val_mean, cand=(0.4,0.5,0.6,0.7))

    p_test_stack = np.vstack([m['p_test'].reindex(test_idx).values for m in models])
    p_test_mean = p_test_stack.mean(axis=0)
    y_test = models[0]['y_test'].reindex(test_idx)

    y_pred = (p_test_mean >= tuned['thr']).astype(int)

    acc = accuracy_score(y_test, y_pred)
    prec = precision_score(y_test, y_pred, zero_division=0)
    rec = recall_score(y_test, y_pred, zero_division=0)
    f1 = f1_score(y_test, y_pred, zero_division=0)
    bacc = balanced_accuracy_score(y_test, y_pred)

    print('\n' + '='*70)
    print(' 集成模型（测试集）')
    print('='*70)
    print(f"  Acc={acc:.2%} | BalancedAcc={bacc:.2%} | Prec={prec:.2%} | Rec={rec:.2%} | F1={f1:.2%} | thr*={tuned['thr']}")

    # 保存
    save_path = f"models/direction_ensemble_logreg.joblib"
    payload = {
        'models': [
            {
                'horizon': m['horizon'],
                'label_threshold': m['thr_label'],
                'C': m['C'], 'penalty': m['penalty'],
                'decision_threshold': m['decision_thr']
            } for m in models
        ],
        'ensemble': {
            'threshold': tuned['thr'],
            'metrics': {
                'accuracy': acc,
                'balanced_accuracy': bacc,
                'precision': prec,
                'recall': rec,
                'f1': f1
            }
        }
    }
    joblib.dump(payload, save_path)
    print(f"\n✅ 集成配置已保存: {save_path}")


def main():
    horizons = [5, 7, 10]
    label_thr = 0.001
    trained = []
    for h in horizons:
        res = train_single(h, label_thr)
        if res:
            print(f"[h={h}] 最优：C={res['C']}, penalty={res['penalty']}, thr*={res['decision_thr']}")
            trained.append(res)

    if len(trained) >= 2:
        ensemble_and_report(trained)
    else:
        print('❌ 基模型数量不足，无法集成')


if __name__ == '__main__':
    main()
