"""
数据质量诊断脚本 - 检查特征数据对齐问题
"""
import os
import sys
import django

# 设置Django环境
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'DjangoProject.settings')
django.setup()

import requests
import json
import pandas as pd
from api.models import TimeSeries, TimeSeriesData
from api.data_cleaning import align_multiple_series

# 设置输出编码
if sys.platform == 'win32':
    os.system('chcp 65001 >nul 2>&1')
    sys.stdout.reconfigure(encoding='utf-8')

BASE_URL = "http://127.0.0.1:8000/api"


def check_data_coverage():
    """检查每个符号的数据覆盖情况"""
    print("\n" + "="*70)
    print(" 步骤1: 检查数据覆盖情况")
    print("="*70)
    
    symbols = ['USDCNY=X', 'DX-Y.NYB', 'GC=F', 'CL=F', 'EURUSD=X']
    
    for symbol in symbols:
        try:
            series = TimeSeries.objects.get(symbol=symbol)
            data_count = TimeSeriesData.objects.filter(series=series).count()
            
            if data_count > 0:
                dates = TimeSeriesData.objects.filter(series=series).order_by('date')
                start_date = dates.first().date
                end_date = dates.last().date
                
                print(f"\n✅ {symbol:15s}")
                print(f"   数据量: {data_count} 条")
                print(f"   范围: {start_date} ~ {end_date}")
                print(f"   天数: {(end_date - start_date).days} 天")
            else:
                print(f"\n❌ {symbol:15s} - 无数据")
                
        except TimeSeries.DoesNotExist:
            print(f"\n❌ {symbol:15s} - 时间序列不存在")


def check_data_alignment():
    """检查数据对齐后的情况"""
    print("\n" + "="*70)
    print(" 步骤2: 检查数据对齐")
    print("="*70)
    
    symbols = ['USDCNY=X', 'DX-Y.NYB', 'GC=F', 'CL=F', 'EURUSD=X']
    
    print(f"\n🔄 对齐 {len(symbols)} 个时间序列...")
    aligned_df = align_multiple_series(symbols, start_date='2024-01-01')
    
    if aligned_df.empty:
        print("❌ 对齐失败，返回空数据框")
        return None
    
    print(f"✅ 对齐成功")
    print(f"   对齐后样本数: {len(aligned_df)}")
    print(f"   日期范围: {aligned_df.index.min()} ~ {aligned_df.index.max()}")
    print(f"   列数: {len(aligned_df.columns)}")
    
    # 检查缺失值
    missing = aligned_df.isnull().sum()
    print(f"\n📊 缺失值统计:")
    for col, count in missing.items():
        if count > 0:
            print(f"   {col:15s}: {count} 个缺失值 ({count/len(aligned_df)*100:.1f}%)")
    
    if missing.sum() == 0:
        print("   ✅ 无缺失值")
    
    return aligned_df


def test_correlation_api():
    """测试相关性分析API"""
    print("\n" + "="*70)
    print(" 步骤3: 相关性分析")
    print("="*70)
    
    payload = {
        "symbols": ['USDCNY=X', 'DX-Y.NYB', 'GC=F', 'CL=F', 'EURUSD=X'],
        "start_date": "2024-01-01",
        "end_date": "2024-11-13"
    }
    
    try:
        print(f"\n🌐 调用 API: POST {BASE_URL}/metrics/correlation/")
        response = requests.post(f"{BASE_URL}/metrics/correlation/", json=payload, timeout=30)
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ API 调用成功")
            print(f"   样本数: {result.get('sample_count', 'N/A')}")
            
            # 显示相关性矩阵
            if 'correlation_matrix' in result:
                print(f"\n📊 相关性矩阵:")
                corr = result['correlation_matrix']
                
                # 找出与 USDCNY=X 的相关性
                if 'USDCNY=X' in corr:
                    print(f"\n   USDCNY=X 与其他变量的相关系数:")
                    for symbol, value in corr['USDCNY=X'].items():
                        if symbol != 'USDCNY=X':
                            indicator = "✅" if abs(value) > 0.5 else "⚠️"
                            print(f"   {indicator} {symbol:15s}: {value:7.4f}")
            
            return result
        else:
            print(f"❌ API 调用失败: {response.status_code}")
            print(f"   错误: {response.text}")
            return None
            
    except requests.exceptions.RequestException as e:
        print(f"❌ 网络错误: {str(e)}")
        return None


def check_feature_engineering():
    """检查特征工程后的数据量"""
    print("\n" + "="*70)
    print(" 步骤4: 特征工程诊断")
    print("="*70)
    
    from api.feature_engineering import build_feature_set
    
    symbols = ['USDCNY=X', 'DX-Y.NYB', 'GC=F', 'CL=F', 'EURUSD=X']
    target_symbol = 'USDCNY=X'
    
    # 测试不同的特征配置
    configs = [
        {
            'name': '完整配置',
            'config': {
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
        },
        {
            'name': '简化配置',
            'config': {
                'start_date': '2024-01-01',
                'add_lags': True,
                'lags': [1, 2, 3],
                'add_rolling': True,
                'windows': [5, 10],
                'rolling_features': ['mean'],
                'add_pct_change': True,
                'pct_periods': [1, 5],
                'add_technical': False,
                'add_date': True,
                'target_type': 'continuous',
                'horizon': 1
            }
        }
    ]
    
    for item in configs:
        print(f"\n📦 测试: {item['name']}")
        try:
            feature_df = build_feature_set(symbols, target_symbol, item['config'])
            
            if feature_df.empty:
                print(f"   ❌ 特征集为空")
            else:
                feature_count = len(feature_df.columns) - 1  # 减去target列
                sample_count = len(feature_df)
                ratio = feature_count / sample_count if sample_count > 0 else 0
                
                print(f"   ✅ 特征集构建成功")
                print(f"      样本数: {sample_count}")
                print(f"      特征数: {feature_count}")
                print(f"      特征/样本比: {ratio:.3f}")
                
                # 警告
                if ratio > 0.3:
                    print(f"      ⚠️  特征/样本比过高（>{0.3}），可能过拟合")
                elif ratio > 0.15:
                    print(f"      ⚠️  特征/样本比偏高（>{0.15}）")
                else:
                    print(f"      ✅ 特征/样本比正常")
                    
        except Exception as e:
            print(f"   ❌ 构建失败: {str(e)}")


def diagnose_model_issue():
    """诊断模型失败的可能原因"""
    print("\n" + "="*70)
    print(" 诊断总结")
    print("="*70)
    
    print("""
根据上述检查结果，模型失败的可能原因：

1. 数据对齐问题
   - 检查对齐后样本数是否<150
   - 检查是否存在大量缺失值
   
2. 特征过多问题
   - 特征/样本比 >0.3 表示严重过拟合风险
   - 建议：减少滞后期、窗口数、关闭技术指标
   
3. 相关性问题
   - 检查新特征与目标的相关系数
   - |r| < 0.3 的特征可能是噪音
   
4. 数据质量问题
   - 检查是否有符号缺失大量数据
   - 检查日期范围是否一致
    
💡 建议优先修复措施：
   1. 如果对齐后样本<150 → 减少特征（关闭技术指标）
   2. 如果特征/样本比>0.3 → 减少滞后期和窗口
   3. 如果相关性低 → 移除弱相关特征
    """)


def main():
    """主函数"""
    print("="*70)
    print(" 数据质量诊断工具")
    print("="*70)
    
    try:
        # 步骤1: 检查原始数据覆盖
        check_data_coverage()
        
        # 步骤2: 检查数据对齐
        aligned_df = check_data_alignment()
        
        # 步骤3: 测试相关性API
        test_correlation_api()
        
        # 步骤4: 检查特征工程
        check_feature_engineering()
        
        # 总结
        diagnose_model_issue()
        
        print("\n" + "="*70)
        print(" ✅ 诊断完成")
        print("="*70)
        
    except Exception as e:
        print(f"\n❌ 诊断过程出错: {str(e)}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
