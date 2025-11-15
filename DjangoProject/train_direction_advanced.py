"""
高级方向（二分类）训练与搜索：
- 特征：收益率为基础（ret）+ 滞后(lags) + 均值(ma) + 波动率(std) + 滚动和(sum)
- 数据切分：按时间顺序 60% 训练 / 20% 验证 / 20% 测试
- 参数搜索：horizon ∈ {5,7,10}, label_threshold ∈ {0.0005, 0.001, 0.0015}
- 模型：LogisticRegression(class_weight=balanced) 与 GradientBoostingClassifier
- 决策阈值：在验证集上网格 [0.3,0.4,0.5,0.6,0.7] 调优，目标优先最大化 Accuracy，次优 F1
- 输出：每个组合的测试集 Acc/Prec/Rec/F1；保存最优模型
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
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score
from api.data_cleaning import align_multiple_series
import joblib

# 设置输出编码
if sys.platform == 'win32':
    os.system('chcp 65001 >nul 2>&1')
    sys.stdout.reconfigure(encoding='utf-8')

SYMBOLS = ['USDCNY=X', 'DX-Y.NYB', 'GC=F', 'CL=F', 'EURUSD=X']
TARGET = 'USDCNY=X'
RANDOM_STATE = 42


def build_ret_features(symbols, target_symbol, start_date='2024-01-01', lags=(1,2,5), windows=(5,10)):
    df = align_multiple_series(symbols, start_date=start_date)
    if df.empty:
        print('❌ 对齐数据为空')
        return pd.DataFrame(), None

    ret = df.pct_change()
    feat_df = pd.DataFrame(index=df.index)

    for col in ret.columns:
        # 滞后
        for lag in lags:
            feat_df[f"{col}_ret_lag{lag}"] = ret[col].shift(lag)
        # 均值/波动率/滚动和（在收益率上）
        for w in windows:
            r = ret[col]
            feat_df[f"{col}_ret_ma{w}"] = r.rolling(w).mean()
            feat_df[f"{col}_ret_std{w}"] = r.rolling(w).std()
            feat_df[f"{col}_ret_sum{w}"] = r.rolling(w).sum()

    # 交叉关系（少量）：目标与美元指数的差异强度
    if 'DX-Y.NYB' in ret.columns:
        feat_df['spread_target_dx_ma5'] = (ret[target_symbol] - ret['DX-Y.NYB']).rolling(5).mean()
        feat_df['spread_target_dx_std5'] = (ret[target_symbol] - ret['DX-Y.NYB']).rolling(5).std()

    # 目标未来收益率（用于打标签）
    feat_df['target_price'] = df[target_symbol]
    return feat_df, df


def make_labels(prices: pd.Series, horizon: int, thr: float):
    future = prices.shift(-horizon)
    fut_ret = (future / prices - 1.0)
    y = pd.Series(np.nan, index=prices.index)
    y[fut_ret > thr] = 1
    y[fut_ret < -thr] = 0
    return y


def split_time_series(X: pd.DataFrame, y: pd.Series, train_ratio=0.6, val_ratio=0.2):
    n = len(y)
    i_train_end = int(n * train_ratio)
    i_val_end = int(n * (train_ratio + val_ratio))

    X_train, y_train = X.iloc[:i_train_end], y.iloc[:i_train_end]
    X_val, y_val = X.iloc[i_train_end:i_val_end], y.iloc[i_train_end:i_val_end]
    X_test, y_test = X.iloc[i_val_end:], y.iloc[i_val_end:]
    return X_train, y_train, X_val, y_val, X_test, y_test


def eval_threshold(y_true, y_prob, thresholds, prefer='acc'):
    best = None
    for t in thresholds:
        y_pred = (y_prob >= t).astype(int)
        acc = accuracy_score(y_true, y_pred)
        prec = precision_score(y_true, y_pred, zero_division=0)
        rec = recall_score(y_true, y_pred, zero_division=0)
        f1 = f1_score(y_true, y_pred, zero_division=0)
        item = {'thr': t, 'acc': acc, 'prec': prec, 'rec': rec, 'f1': f1}
        if best is None:
            best = item
        else:
            key = 'acc' if prefer == 'acc' else 'f1'
            if item[key] > best[key] or (item[key] == best[key] and item['f1'] > best['f1']):
                best = item
    return best


def train_and_eval(model_name, model, X_train, y_train, X_val, y_val, X_test, y_test):
    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_val_s = scaler.transform(X_val)
    X_test_s = scaler.transform(X_test)

    model.fit(X_train_s, y_train)
    # 概率
    if hasattr(model, 'predict_proba'):
        p_val = model.predict_proba(X_val_s)[:, 1]
        p_test = model.predict_proba(X_test_s)[:, 1]
    else:
        # GBC 有 predict_proba; 若无则退化为决策函数sigmoid
        if hasattr(model, 'decision_function'):
            from scipy.special import expit
            p_val = expit(model.decision_function(X_val_s))
            p_test = expit(model.decision_function(X_test_s))
        else:
            # 兜底（不应触发）
            p_val = model.predict(X_val_s)
            p_test = model.predict(X_test_s)

    best = eval_threshold(y_val, p_val, thresholds=[0.3, 0.4, 0.5, 0.6, 0.7], prefer='acc')
    thr = best['thr']

    y_pred_test = (p_test >= thr).astype(int)
    acc = accuracy_score(y_test, y_pred_test)
    prec = precision_score(y_test, y_pred_test, zero_division=0)
    rec = recall_score(y_test, y_pred_test, zero_division=0)
    f1 = f1_score(y_test, y_pred_test, zero_division=0)

    return {
        'model': model_name,
        'threshold': float(thr),
        'acc': float(acc),
        'prec': float(prec),
        'rec': float(rec),
        'f1': float(f1),
        'scaler': scaler,
        'trained_model': model
    }


def search_and_train():
    lags = (1, 2, 5)
    windows = (5, 10)
    horizons = [5, 7, 10]
    label_thresholds = [0.0005, 0.001, 0.0015]

    feat_df, raw_df = build_ret_features(SYMBOLS, TARGET, lags=lags, windows=windows)
    if feat_df.empty:
        return

    results = []
    for h in horizons:
        for thr in label_thresholds:
            y = make_labels(feat_df['target_price'], h, thr)
            df = feat_df.drop(columns=['target_price']).copy()
            df['target'] = y
            df = df.dropna()

            X = df.drop(columns=['target'])
            y = df['target'].astype(int)
            if len(y) < 120:
                print(f"[h={h}, thr={thr}] 样本不足: {len(y)}，跳过")
                continue

            X_train, y_train, X_val, y_val, X_test, y_test = split_time_series(X, y)

            # 两个模型
            configs = [
                ('logreg', LogisticRegression(solver='liblinear', max_iter=1000, class_weight='balanced', random_state=RANDOM_STATE)),
                ('gbc', GradientBoostingClassifier(n_estimators=400, learning_rate=0.05, max_depth=2, random_state=RANDOM_STATE))
            ]

            for name, clf in configs:
                res = train_and_eval(name, clf, X_train, y_train, X_val, y_val, X_test, y_test)
                res.update({'horizon': h, 'label_thr': float(thr), 'samples': int(len(y)), 'features': int(X.shape[1])})
                results.append(res)
                print(f"[h={h}, thr={thr}, {name}] -> Test Acc={res['acc']:.2%}, F1={res['f1']:.2%}, thr*={res['threshold']}")

    if not results:
        print('❌ 无有效结果')
        return

    # 选择最佳：先按 Acc，再按 F1
    sorted_res = sorted(results, key=lambda r: (r['acc'], r['f1']))
    best = sorted_res[-1]

    print('\n' + '='*70)
    print(' 最佳配置（测试集）')
    print('='*70)
    print(f"  model = {best['model']}")
    print(f"  horizon = {best['horizon']} | label_threshold = {best['label_thr']}")
    print(f"  decision_threshold* = {best['threshold']}")
    print(f"  samples = {best['samples']} | features = {best['features']}")
    print(f"  Acc = {best['acc']:.2%} | Prec = {best['prec']:.2%} | Rec = {best['rec']:.2%} | F1 = {best['f1']:.2%}")

    # 重新在 train+val 上拟合，再评估 test 并保存
    # 重新构建对应数据
    y_all = make_labels(feat_df['target_price'], best['horizon'], best['label_thr'])
    df_all = feat_df.drop(columns=['target_price']).copy()
    df_all['target'] = y_all
    df_all = df_all.dropna()
    X_all = df_all.drop(columns=['target'])
    y_all = df_all['target'].astype(int)

    # 切分；合并 train+val 再训练
    X_tr, y_tr, X_val, y_val, X_te, y_te = split_time_series(X_all, y_all)
    X_trv = pd.concat([X_tr, X_val])
    y_trv = pd.concat([y_tr, y_val])

    # 选择模型
    if best['model'] == 'logreg':
        final_model = LogisticRegression(solver='liblinear', max_iter=1000, class_weight='balanced', random_state=RANDOM_STATE)
    else:
        final_model = GradientBoostingClassifier(n_estimators=400, learning_rate=0.05, max_depth=2, random_state=RANDOM_STATE)

    scaler = StandardScaler()
    X_trv_s = scaler.fit_transform(X_trv)
    X_te_s = scaler.transform(X_te)

    final_model.fit(X_trv_s, y_trv)

    if hasattr(final_model, 'predict_proba'):
        p_te = final_model.predict_proba(X_te_s)[:, 1]
    else:
        if hasattr(final_model, 'decision_function'):
            from scipy.special import expit
            p_te = expit(final_model.decision_function(X_te_s))
        else:
            p_te = final_model.predict(X_te_s)

    y_pred_te = (p_te >= best['threshold']).astype(int)
    acc = accuracy_score(y_te, y_pred_te)
    prec = precision_score(y_te, y_pred_te, zero_division=0)
    rec = recall_score(y_te, y_pred_te, zero_division=0)
    f1 = f1_score(y_te, y_pred_te, zero_division=0)

    print('\n' + '='*70)
    print(' 最终测试评估（Train+Val 复训）')
    print('='*70)
    print(f"  Acc = {acc:.2%} | Prec = {prec:.2%} | Rec = {rec:.2%} | F1 = {f1:.2%}")

    save_name = f"models/direction_{best['model']}_h{best['horizon']}_lbl{best['label_thr']}_thr{best['threshold']}.joblib".replace(' ', '')
    payload = {
        'model': final_model,
        'scaler': scaler,
        'feature_names': list(X_all.columns),
        'horizon': best['horizon'],
        'label_threshold': best['label_thr'],
        'decision_threshold': best['threshold'],
        'metrics': {
            'accuracy': acc,
            'precision': prec,
            'recall': rec,
            'f1': f1
        }
    }
    joblib.dump(payload, save_name)
    print(f"\n✅ 最优模型已保存: {save_name}")


if __name__ == '__main__':
    search_and_train()
