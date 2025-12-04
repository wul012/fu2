"""
机器学习演示脚本 - 完整的训练和预测流程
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
from api.ml_models import train_model_pipeline, compare_models

# 设置输出编码
if sys.platform == 'win32':
    os.system('chcp 65001 >nul 2>&1')
    sys.stdout.reconfigure(encoding='utf-8')


def demo_single_model():
    """演示单个模型训练"""
    print("\n" + "="*70)
    print(" 演示 1: 训练单个回归模型（预测 USDCNY 汇率）")
    print("="*70)
    
    # 配置特征集（使用已确认有数据的符号）
    symbols = ['USDCNY=X', 'DX-Y.NYB']
    target_symbol = 'USDCNY=X'
    
    print(f"\n📊 数据源:")
    print(f"  - 目标变量: {target_symbol}")
    print(f"  - 特征来源: {', '.join(symbols)}")
    
    feature_config = {
        'start_date': '2024-01-01',
        'end_date': '2024-11-13',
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
        'horizon': 1  # 预测下一天
    }
    
    print(f"\n⚙️  特征工程配置:")
    print(f"  - 滞后特征: {feature_config['lags']}")
    print(f"  - 滚动窗口: {feature_config['windows']}")
    print(f"  - 技术指标: RSI, MACD, 布林带")
    print(f"  - 预测周期: {feature_config['horizon']} 天")
    
    # 构建特征
    print(f"\n🔄 构建特征集...")
    feature_df = build_feature_set(symbols, target_symbol, feature_config)
    
    if feature_df.empty:
        print("❌ 特征集为空，请先采集数据")
        return
    
    print(f"✅ 特征集构建完成:")
    print(f"  - 样本数量: {len(feature_df)}")
    print(f"  - 特征数量: {len(feature_df.columns) - 1}")
    print(f"  - 日期范围: {feature_df.index.min()} 至 {feature_df.index.max()}")
    
    # 训练Ridge模型
    print(f"\n🤖 训练 Ridge 回归模型...")
    
    model_config = {
        'model_type': 'ridge',
        'model_params': {'alpha': 1.0},
        'target_col': 'target',
        'test_size': 0.2,
        'cross_validate': True,
        'model_path': 'models/ridge_usdcny.joblib'
    }
    
    result = train_model_pipeline(feature_df, model_config)
    
    # 打印结果
    print(f"\n📈 训练结果:")
    print(f"  训练集:")
    print(f"    - R² 分数: {result['train_metrics']['r2']:.4f}")
    print(f"    - RMSE: {result['train_metrics']['rmse']:.4f}")
    print(f"    - MAE: {result['train_metrics']['mae']:.4f}")
    
    print(f"\n  测试集:")
    print(f"    - R² 分数: {result['test_metrics']['r2']:.4f}")
    print(f"    - RMSE: {result['test_metrics']['rmse']:.4f}")
    print(f"    - MAE: {result['test_metrics']['mae']:.4f}")
    
    if result['test_metrics'].get('direction_accuracy'):
        print(f"    - 方向准确率: {result['test_metrics']['direction_accuracy']:.2%}")
    
    if result['cv_metrics']:
        print(f"\n  交叉验证:")
        print(f"    - CV RMSE: {result['cv_metrics']['cv_rmse_mean']:.4f} ± {result['cv_metrics']['cv_rmse_std']:.4f}")
    
    # 特征重要性
    if result['feature_importance']:
        print(f"\n🔝 Top 10 重要特征:")
        for i, (feature, importance) in enumerate(list(result['feature_importance'].items())[:10], 1):
            print(f"    {i:2d}. {feature:30s} : {importance:.6f}")
    
    print(f"\n✅ 模型已保存至: {result['model_path']}")
    
    return result


def demo_model_comparison():
    """演示模型比较"""
    print("\n" + "="*70)
    print(" 演示 2: 比较多个模型性能")
    print("="*70)
    
    symbols = ['USDCNY=X', 'DX-Y.NYB']
    target_symbol = 'USDCNY=X'
    
    feature_config = {
        'start_date': '2024-01-01',
        'add_lags': True,
        'lags': [1, 2, 3],
        'add_rolling': True,
        'windows': [5, 10],
        'rolling_features': ['mean'],
        'add_pct_change': True,
        'pct_periods': [1, 5],
        'target_type': 'continuous',
        'horizon': 1
    }
    
    print(f"\n🔄 构建特征集...")
    feature_df = build_feature_set(symbols, target_symbol, feature_config)
    
    if feature_df.empty:
        print("❌ 特征集为空")
        return
    
    print(f"✅ 特征数: {len(feature_df.columns) - 1}, 样本数: {len(feature_df)}")
    
    # 比较模型
    print(f"\n🔬 比较模型: Ridge, Lasso, Random Forest")
    
    comparison_df = compare_models(feature_df, model_types=['ridge', 'lasso', 'rf'])
    
    print(f"\n📊 模型比较结果:")
    print(comparison_df.to_string(index=False))
    
    # 找出最佳模型
    if 'test_r2' in comparison_df.columns:
        best_model = comparison_df.loc[comparison_df['test_r2'].idxmax()]
        print(f"\n🏆 最佳模型: {best_model['model']}")
        print(f"   测试集 R²: {best_model['test_r2']:.4f}")
        print(f"   测试集 RMSE: {best_model['test_rmse']:.4f}")
    
    return comparison_df


def demo_prediction_example():
    """演示预测示例"""
    print("\n" + "="*70)
    print(" 演示 3: 使用训练好的模型进行预测")
    print("="*70)
    
    from api.ml_models import MLModel
    
    model_path = 'models/ridge_usdcny.joblib'
    
    if not os.path.exists(model_path):
        print(f"❌ 模型文件不存在: {model_path}")
        print("   请先运行演示 1 训练模型")
        return
    
    print(f"\n📂 加载模型: {model_path}")
    model = MLModel.load_model(model_path)
    
    print(f"✅ 模型加载成功")
    print(f"  - 模型类型: {model.model_type}")
    print(f"  - 特征数量: {len(model.feature_names)}")
    print(f"  - 训练指标: R² = {model.metrics.get('r2', 'N/A')}")
    
    print(f"\n💡 模型可用于实时预测")
    print(f"   前10个特征名称:")
    for i, name in enumerate(model.feature_names[:10], 1):
        print(f"    {i}. {name}")


def main():
    """主函数"""
    print("="*70)
    print(" FinLab 机器学习演示")
    print("="*70)
    
    try:
        # 演示1: 训练单个模型
        demo_single_model()
        
        # 演示2: 模型比较
        demo_model_comparison()
        
        # 演示3: 预测示例
        demo_prediction_example()
        
        print("\n" + "="*70)
        print(" ✨ 演示完成！")
        print("="*70)
        print("\n💡 下一步:")
        print("  1. 查看模型文件: models/ridge_usdcny.joblib")
        print("  2. 在前端集成预测功能")
        print("  3. 实现实时预测API")
        print("  4. 添加更多数据源提升准确度")
        
    except Exception as e:
        print(f"\n❌ 错误: {str(e)}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
