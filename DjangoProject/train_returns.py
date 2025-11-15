"""
基于收益率（return）的训练脚本：
- 只使用变化率与少量滞后/均线特征，去除原始价格水平，提升平稳性
- 目标为下一天收益率（%变化）
"""
import os
import sys
import django

# 设置Django环境
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'DjangoProject.settings')
django.setup()

import pandas as pd
from api.feature_engineering import build_feature_set
from api.ml_models import train_model_pipeline

# 设置输出编码
if sys.platform == 'win32':
    os.system('chcp 65001 >nul 2>&1')
    sys.stdout.reconfigure(encoding='utf-8')


def build_returns_feature_df():
    symbols = ['USDCNY=X', 'DX-Y.NYB', 'GC=F', 'CL=F', 'EURUSD=X']
    target_symbol = 'USDCNY=X'

    feature_config = {
        'start_date': '2024-01-01',
        'add_lags': True,
        'lags': [1, 2, 5],
        'add_rolling': True,
        'windows': [5, 10],
        'rolling_features': ['mean'],
        'add_pct_change': True,
        'pct_periods': [1],
        'add_technical': False,
        'add_date': False,
        'target_type': 'continuous',  # 先创建占位target，稍后覆盖
        'horizon': 1
    }

    print("\n🔄 构建特征集（收益率风格）...")
    df = build_feature_set(symbols, target_symbol, feature_config)
    if df.empty:
        print("❌ 特征集为空")
        return df

    # 用下一天收益率作为目标
    df['target'] = df[target_symbol].pct_change().shift(-1)

    # 仅保留以 _pct1、_lag、_ma 命名的衍生特征，去除原始价格列
    cols = [c for c in df.columns if c == 'target' or c.endswith('_pct1') or '_lag' in c or '_ma' in c]
    df = df[cols].dropna()

    print(f"✅ 特征集就绪: 样本数={len(df)}, 特征数={len(df.columns)-1}")
    return df


def main():
    print("="*70)
    print(" 收益率目标训练")
    print("="*70)

    feature_df = build_returns_feature_df()
    if feature_df.empty:
        return

    config = {
        'model_type': 'ridge',
        'model_params': {'alpha': 1.0},
        'target_col': 'target',
        'test_size': 0.2,
        'cross_validate': True,
        'cv_folds': 5,
        'model_path': 'models/ridge_usdcny_returns.joblib'
    }

    result = train_model_pipeline(feature_df, config)

    print("\n📈 训练结果（收益率目标）：")
    print(f"  训练 R²: {result['train_metrics']['r2']:.4f}, RMSE: {result['train_metrics']['rmse']:.6f}")
    print(f"  测试 R²: {result['test_metrics']['r2']:.4f}, RMSE: {result['test_metrics']['rmse']:.6f}")
    if result['cv_metrics']:
        print(f"  CV RMSE: {result['cv_metrics']['cv_rmse_mean']:.6f} ± {result['cv_metrics']['cv_rmse_std']:.6f}")

    # 打印重要特征
    if result['feature_importance']:
        print("\n🔝 Top 10 重要特征：")
        for i, (k, v) in enumerate(list(result['feature_importance'].items())[:10], 1):
            print(f"  {i:2d}. {k:30s} : {v:.6f}")

    print(f"\n✅ 模型保存: {result['model_path']}")


if __name__ == '__main__':
    main()
