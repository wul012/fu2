"""
优化的模型训练脚本 - 解决过拟合问题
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


def train_with_minimal_features():
    """方案1: 极简配置（目标特征/样本比 <0.12）"""
    print("\n" + "="*70)
    print(" 方案1: 极简特征配置")
    print("="*70)
    
    symbols = ['USDCNY=X', 'DX-Y.NYB', 'GC=F', 'CL=F', 'EURUSD=X']
    target_symbol = 'USDCNY=X'
    
    # 极简特征配置
    feature_config = {
        'start_date': '2024-01-01',
        'add_lags': True,
        'lags': [1, 2, 5],              # 只用3个滞后
        'add_rolling': True,
        'windows': [5, 10],             # 只用2个窗口
        'rolling_features': ['mean'],   # 只用均值
        'add_pct_change': True,
        'pct_periods': [1],             # 只用1天变化率
        'add_technical': False,         # ❌ 关闭技术指标
        'add_date': False,              # ❌ 关闭日期特征
        'target_type': 'continuous',
        'horizon': 1
    }
    
    print(f"\n📊 配置:")
    print(f"   数据源: {len(symbols)} 个符号")
    print(f"   滞后: {feature_config['lags']}")
    print(f"   窗口: {feature_config['windows']}")
    print(f"   技术指标: 关闭")
    
    # 构建特征
    print(f"\n🔄 构建特征集...")
    feature_df = build_feature_set(symbols, target_symbol, feature_config)
    
    if feature_df.empty:
        print("❌ 特征集为空")
        return None
    
    feature_count = len(feature_df.columns) - 1
    sample_count = len(feature_df)
    ratio = feature_count / sample_count
    
    print(f"✅ 特征集构建完成:")
    print(f"   样本数: {sample_count}")
    print(f"   特征数: {feature_count}")
    print(f"   特征/样本比: {ratio:.3f}")
    
    if ratio > 0.15:
        print(f"   ⚠️  特征/样本比仍偏高")
    else:
        print(f"   ✅ 特征/样本比在安全范围内")
    
    # 训练Ridge模型
    print(f"\n🤖 训练 Ridge 回归模型...")
    
    model_config = {
        'model_type': 'ridge',
        'model_params': {'alpha': 1.0},
        'target_col': 'target',
        'test_size': 0.2,
        'cross_validate': True,
        'cv_folds': 5,
        'model_path': 'models/ridge_usdcny_optimized.joblib'
    }
    
    result = train_model_pipeline(feature_df, model_config)
    
    # 打印结果
    print(f"\n📈 训练结果:")
    print(f"  训练集:")
    print(f"    - R² 分数: {result['train_metrics']['r2']:.4f}")
    print(f"    - RMSE: {result['train_metrics']['rmse']:.4f}")
    
    print(f"\n  测试集:")
    print(f"    - R² 分数: {result['test_metrics']['r2']:.4f}")
    print(f"    - RMSE: {result['test_metrics']['rmse']:.4f}")
    print(f"    - MAE: {result['test_metrics']['mae']:.4f}")
    
    if result['test_metrics'].get('direction_accuracy'):
        acc = result['test_metrics']['direction_accuracy']
        print(f"    - 方向准确率: {acc:.2%}")
        
        if acc > 0.55:
            print(f"       ✅ 超过随机水平（50%）")
        else:
            print(f"       ⚠️  接近或低于随机")
    
    if result['cv_metrics']:
        print(f"\n  交叉验证:")
        print(f"    - CV RMSE: {result['cv_metrics']['cv_rmse_mean']:.4f} ± {result['cv_metrics']['cv_rmse_std']:.4f}")
    
    # 评估是否过拟合
    train_r2 = result['train_metrics']['r2']
    test_r2 = result['test_metrics']['r2']
    r2_gap = train_r2 - test_r2
    
    print(f"\n  过拟合评估:")
    print(f"    - R² 差距: {r2_gap:.4f}")
    if r2_gap < 0.1:
        print(f"       ✅ 无明显过拟合")
    elif r2_gap < 0.2:
        print(f"       ⚠️  轻微过拟合")
    else:
        print(f"       ❌ 严重过拟合")
    
    # Top 10 重要特征
    if result['feature_importance']:
        print(f"\n🔝 Top 10 重要特征:")
        for i, (feature, importance) in enumerate(list(result['feature_importance'].items())[:10], 1):
            print(f"    {i:2d}. {feature:30s} : {importance:.6f}")
    
    print(f"\n✅ 模型已保存至: {result['model_path']}")
    
    return result


def train_with_baseline():
    """方案2: 回归基准（只用2个特征源）"""
    print("\n" + "="*70)
    print(" 方案2: 基准模型（2个特征源）")
    print("="*70)
    
    symbols = ['USDCNY=X', 'DX-Y.NYB']  # 只用这两个
    target_symbol = 'USDCNY=X'
    
    feature_config = {
        'start_date': '2024-01-01',
        'add_lags': True,
        'lags': [1, 2, 3, 5, 7],
        'add_rolling': True,
        'windows': [5, 10, 20],
        'rolling_features': ['mean', 'std'],
        'add_pct_change': True,
        'pct_periods': [1, 5, 10],
        'add_technical': True,
        'add_date': True,
        'target_type': 'continuous',
        'horizon': 1
    }
    
    print(f"\n📊 配置:")
    print(f"   数据源: {symbols}")
    print(f"   特征: 完整配置")
    
    # 构建特征
    print(f"\n🔄 构建特征集...")
    feature_df = build_feature_set(symbols, target_symbol, feature_config)
    
    if feature_df.empty:
        print("❌ 特征集为空")
        return None
    
    feature_count = len(feature_df.columns) - 1
    sample_count = len(feature_df)
    ratio = feature_count / sample_count
    
    print(f"✅ 特征集构建完成:")
    print(f"   样本数: {sample_count}")
    print(f"   特征数: {feature_count}")
    print(f"   特征/样本比: {ratio:.3f}")
    
    # 训练
    model_config = {
        'model_type': 'ridge',
        'model_params': {'alpha': 1.0},
        'target_col': 'target',
        'test_size': 0.2,
        'cross_validate': True,
        'model_path': 'models/ridge_usdcny_baseline.joblib'
    }
    
    result = train_model_pipeline(feature_df, model_config)
    
    # 打印结果
    print(f"\n📈 训练结果:")
    print(f"  测试集 R²: {result['test_metrics']['r2']:.4f}")
    print(f"  测试集 RMSE: {result['test_metrics']['rmse']:.4f}")
    
    if result['test_metrics'].get('direction_accuracy'):
        print(f"  方向准确率: {result['test_metrics']['direction_accuracy']:.2%}")
    
    return result


def main():
    """主函数"""
    print("="*70)
    print(" 优化模型训练")
    print("="*70)
    
    try:
        # 方案1: 极简配置（推荐）
        result1 = train_with_minimal_features()
        
        # 方案2: 基准模型
        result2 = train_with_baseline()
        
        # 对比
        if result1 and result2:
            print("\n" + "="*70)
            print(" 结果对比")
            print("="*70)
            
            print(f"\n{'指标':<20} {'极简配置':>12} {'基准配置':>12}")
            print("-" * 50)
            print(f"{'特征数':<20} {result1['feature_count']:>12} {result2['feature_count']:>12}")
            print(f"{'测试集 R²':<20} {result1['test_metrics']['r2']:>12.4f} {result2['test_metrics']['r2']:>12.4f}")
            print(f"{'测试集 RMSE':<20} {result1['test_metrics']['rmse']:>12.4f} {result2['test_metrics']['rmse']:>12.4f}")
            
            if result1['test_metrics'].get('direction_accuracy') and result2['test_metrics'].get('direction_accuracy'):
                acc1 = result1['test_metrics']['direction_accuracy']
                acc2 = result2['test_metrics']['direction_accuracy']
                print(f"{'方向准确率':<20} {acc1:>11.2%} {acc2:>11.2%}")
        
        print("\n" + "="*70)
        print(" ✅ 训练完成")
        print("="*70)
        
        print("\n💡 建议:")
        print("  1. 如果极简配置效果好（R²>0.7），就使用它")
        print("  2. 如果基准配置更好，说明5个符号数据存在问题")
        print("  3. 方向准确率 >55% 才有实用价值")
        
    except Exception as e:
        print(f"\n❌ 错误: {str(e)}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
