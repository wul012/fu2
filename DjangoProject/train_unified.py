"""
统一方向预测训练脚本
====================
此脚本整合了原有的多个训练脚本功能，通过配置化方式运行不同的训练方案。

用法:
    python train_unified.py                    # 使用默认配置
    python train_unified.py --config sweep     # 网格搜索模式
    python train_unified.py --config ensemble  # 集成学习模式
    python train_unified.py --horizon 7 --threshold 0.001  # 自定义参数
"""
import os
import sys
import argparse
import json
from datetime import datetime

# 设置Django环境
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'DjangoProject.settings')

import django
django.setup()

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, balanced_accuracy_score
from sklearn.model_selection import train_test_split
from api.data_cleaning import align_multiple_series
import joblib

# Windows 编码设置
if sys.platform == 'win32':
    os.system('chcp 65001 >nul 2>&1')
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')


# ==================== 预定义配置 ====================

CONFIGS = {
    'default': {
        'symbols': ['USDCNY=X', 'DX-Y.NYB', 'GC=F', 'CL=F', 'EURUSD=X'],
        'target': 'USDCNY=X',
        'start_date': '2024-01-01',
        'horizon': 7,
        'threshold': 0.001,
        'lags': (1, 2, 5),
        'windows': (5, 10),
        'model_type': 'logreg',
        'class_weight': 'balanced',
        'test_size': 0.2,
    },
    'sweep': {
        'symbols': ['USDCNY=X', 'DX-Y.NYB', 'GC=F', 'CL=F', 'EURUSD=X'],
        'target': 'USDCNY=X',
        'start_date': '2024-01-01',
        'horizons': [3, 5, 7],
        'thresholds': [0.0, 0.0005, 0.001],
        'lags': (1, 2, 5),
        'windows': (5, 10),
        'model_type': 'logreg',
        'class_weight': 'balanced',
        'mode': 'grid_search',
    },
    'ensemble': {
        'symbols': ['USDCNY=X', 'DX-Y.NYB', 'GC=F', 'CL=F', 'EURUSD=X'],
        'target': 'USDCNY=X',
        'start_date': '2024-01-01',
        'horizons': [5, 7, 10],
        'threshold': 0.001,
        'lags': (1, 2, 5),
        'windows': (5, 10),
        'model_type': 'logreg',
        'class_weight': 'balanced',
        'mode': 'ensemble',
    },
    'balanced': {
        'symbols': ['USDCNY=X', 'DX-Y.NYB', 'GC=F', 'CL=F', 'EURUSD=X'],
        'target': 'USDCNY=X',
        'start_date': '2020-01-01',
        'horizon': 7,
        'threshold': 0.001,
        'lags': (1, 2, 5),
        'windows': (5, 10),
        'ewm_spans': (5, 10),
        'model_type': 'logreg_calibrated',
        'class_weight': 'balanced',
        'test_size': 0.2,
        'val_size': 0.2,
    },
}


# ==================== 特征工程 ====================

def build_features(symbols, target_symbol, start_date='2024-01-01', 
                   lags=(1, 2, 5), windows=(5, 10), ewm_spans=None,
                   horizon=7, threshold=0.0):
    """
    构建特征矩阵和目标变量
    
    Args:
        symbols: 数据符号列表
        target_symbol: 目标符号
        start_date: 起始日期
        lags: 滞后期数
        windows: 滚动窗口大小
        ewm_spans: 指数加权移动平均的span（可选）
        horizon: 预测时间窗口
        threshold: 标签阈值
    
    Returns:
        X: 特征矩阵
        y: 目标变量
        meta: 元数据字典
    """
    df = align_multiple_series(symbols, start_date=start_date)
    if df.empty:
        return None, None, {'status': 'empty'}
    
    # 计算收益率
    ret = df.pct_change()
    
    # 构建特征
    feat_df = pd.DataFrame(index=df.index)
    
    for col in ret.columns:
        r = ret[col]
        # 滞后特征
        for lag in lags:
            feat_df[f"{col}_ret_lag{lag}"] = r.shift(lag)
        # 滚动均值
        for w in windows:
            feat_df[f"{col}_ret_ma{w}"] = r.rolling(w).mean()
        # 指数加权移动平均（可选）
        if ewm_spans:
            for s in ewm_spans:
                feat_df[f"{col}_ret_ewm{s}"] = r.ewm(span=s, adjust=False).mean()
                feat_df[f"{col}_ret_ewmstd{s}"] = r.ewm(span=s, adjust=False).std()
    
    # 添加价差特征（如果有美元指数）
    if 'DX-Y.NYB' in ret.columns and target_symbol in ret.columns:
        spread = ret[target_symbol] - ret['DX-Y.NYB']
        feat_df['spread_ma5'] = spread.rolling(5).mean()
        feat_df['spread_ewm5'] = spread.ewm(span=5, adjust=False).mean()
    
    # 构建目标变量
    future = df[target_symbol].shift(-horizon)
    ret_future = (future / df[target_symbol] - 1.0)
    
    y = pd.Series(np.nan, index=df.index)
    y[ret_future > threshold] = 1
    y[ret_future < -threshold] = 0
    
    feat_df['target'] = y
    feat_df = feat_df.dropna()
    
    X = feat_df.drop(columns=['target'])
    y = feat_df['target'].astype(int)
    
    meta = {
        'samples': len(y),
        'features': X.shape[1],
        'pos_ratio': y.mean(),
        'horizon': horizon,
        'threshold': threshold,
    }
    
    return X, y, meta


# ==================== 模型训练 ====================

def create_model(model_type='logreg', class_weight='balanced'):
    """创建模型实例"""
    if model_type == 'logreg':
        return LogisticRegression(
            solver='liblinear', 
            max_iter=1000,
            class_weight=class_weight
        )
    elif model_type == 'logreg_calibrated':
        base = LogisticRegression(
            solver='liblinear',
            max_iter=1000,
            class_weight=class_weight
        )
        return CalibratedClassifierCV(base, cv=3, method='isotonic')
    elif model_type == 'rf':
        return RandomForestClassifier(
            n_estimators=100,
            max_depth=10,
            class_weight=class_weight,
            random_state=42
        )
    else:
        raise ValueError(f"Unknown model type: {model_type}")


def train_single(X, y, config):
    """单次训练"""
    test_size = config.get('test_size', 0.2)
    model_type = config.get('model_type', 'logreg')
    class_weight = config.get('class_weight', 'balanced')
    
    # 按时间顺序切分
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=test_size, shuffle=False
    )
    
    # 标准化
    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_test_s = scaler.transform(X_test)
    
    # 训练
    model = create_model(model_type, class_weight)
    model.fit(X_train_s, y_train)
    
    # 预测
    y_pred = model.predict(X_test_s)
    
    # 评估
    metrics = {
        'accuracy': accuracy_score(y_test, y_pred),
        'precision': precision_score(y_test, y_pred, zero_division=0),
        'recall': recall_score(y_test, y_pred, zero_division=0),
        'f1': f1_score(y_test, y_pred, zero_division=0),
        'balanced_accuracy': balanced_accuracy_score(y_test, y_pred),
    }
    
    return model, scaler, metrics


def train_sweep(config):
    """网格搜索训练"""
    symbols = config['symbols']
    target = config['target']
    horizons = config.get('horizons', [5, 7])
    thresholds = config.get('thresholds', [0.0, 0.001])
    
    results = []
    best_result = None
    best_f1 = -1
    
    print("=" * 70)
    print(" 网格搜索训练")
    print("=" * 70)
    
    for horizon in horizons:
        for threshold in thresholds:
            X, y, meta = build_features(
                symbols, target,
                start_date=config.get('start_date', '2024-01-01'),
                lags=config.get('lags', (1, 2, 5)),
                windows=config.get('windows', (5, 10)),
                horizon=horizon,
                threshold=threshold
            )
            
            if X is None or len(y) < 50:
                print(f"horizon={horizon}, threshold={threshold}: 样本不足")
                continue
            
            cfg = {**config, 'horizon': horizon, 'threshold': threshold}
            model, scaler, metrics = train_single(X, y, cfg)
            
            result = {
                'horizon': horizon,
                'threshold': threshold,
                'samples': meta['samples'],
                'pos_ratio': meta['pos_ratio'],
                **metrics
            }
            results.append(result)
            
            print(f"H={horizon}, T={threshold:.4f} | "
                  f"Acc={metrics['accuracy']:.3f}, F1={metrics['f1']:.3f}, "
                  f"Prec={metrics['precision']:.3f}, Rec={metrics['recall']:.3f}")
            
            if metrics['f1'] > best_f1:
                best_f1 = metrics['f1']
                best_result = result
    
    print("\n" + "=" * 70)
    if best_result:
        print(f"最佳配置: H={best_result['horizon']}, T={best_result['threshold']}")
        print(f"  Accuracy: {best_result['accuracy']:.4f}")
        print(f"  F1 Score: {best_result['f1']:.4f}")
    
    return results, best_result


def train_default(config):
    """默认单次训练"""
    symbols = config['symbols']
    target = config['target']
    
    print("=" * 70)
    print(" 方向预测模型训练")
    print("=" * 70)
    
    X, y, meta = build_features(
        symbols, target,
        start_date=config.get('start_date', '2024-01-01'),
        lags=config.get('lags', (1, 2, 5)),
        windows=config.get('windows', (5, 10)),
        ewm_spans=config.get('ewm_spans'),
        horizon=config.get('horizon', 7),
        threshold=config.get('threshold', 0.001)
    )
    
    if X is None:
        print("❌ 数据加载失败")
        return None
    
    print(f"样本数: {meta['samples']}, 特征数: {meta['features']}, 正类占比: {meta['pos_ratio']:.2f}")
    
    model, scaler, metrics = train_single(X, y, config)
    
    print("\n评估结果:")
    print(f"  Accuracy:          {metrics['accuracy']:.4f}")
    print(f"  Precision:         {metrics['precision']:.4f}")
    print(f"  Recall:            {metrics['recall']:.4f}")
    print(f"  F1 Score:          {metrics['f1']:.4f}")
    print(f"  Balanced Accuracy: {metrics['balanced_accuracy']:.4f}")
    
    # 保存模型
    model_dir = os.path.join(os.path.dirname(__file__), 'models')
    os.makedirs(model_dir, exist_ok=True)
    
    model_name = f"direction_{target.replace('=', '').replace('.', '')}"
    model_path = os.path.join(model_dir, f"{model_name}.joblib")
    
    joblib.dump({
        'model': model,
        'scaler': scaler,
        'config': config,
        'metrics': metrics,
        'meta': meta,
        'created_at': datetime.now().isoformat()
    }, model_path)
    
    print(f"\n✅ 模型已保存: {model_path}")
    
    return {'model': model, 'scaler': scaler, 'metrics': metrics, 'meta': meta}


# ==================== 主函数 ====================

def main():
    parser = argparse.ArgumentParser(description='统一方向预测训练脚本')
    parser.add_argument('--config', type=str, default='default',
                        choices=list(CONFIGS.keys()),
                        help='预定义配置名称')
    parser.add_argument('--horizon', type=int, help='预测时间窗口')
    parser.add_argument('--threshold', type=float, help='标签阈值')
    parser.add_argument('--model', type=str, help='模型类型: logreg, rf')
    parser.add_argument('--start-date', type=str, help='起始日期')
    
    args = parser.parse_args()
    
    # 加载配置
    config = CONFIGS[args.config].copy()
    
    # 命令行参数覆盖
    if args.horizon:
        config['horizon'] = args.horizon
    if args.threshold is not None:
        config['threshold'] = args.threshold
    if args.model:
        config['model_type'] = args.model
    if args.start_date:
        config['start_date'] = args.start_date
    
    # 根据模式执行
    mode = config.get('mode', 'single')
    
    if mode == 'grid_search':
        train_sweep(config)
    elif mode == 'ensemble':
        # 集成模式：使用多个子模型进行集成预测
        # 当前实现使用默认训练流程，可扩展为多模型投票/加权平均
        train_default(config)
    else:
        train_default(config)


if __name__ == '__main__':
    main()

