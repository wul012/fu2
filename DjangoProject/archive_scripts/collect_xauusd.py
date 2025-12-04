"""
专门采集 XAUUSD=X (黄金/美元) 数据
"""
import sys
import os
import django

# 设置Django环境
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'DjangoProject.settings')
django.setup()

# 设置输出编码
if sys.platform == 'win32':
    os.system('chcp 65001 >nul 2>&1')
    sys.stdout.reconfigure(encoding='utf-8')

from api.collectors import YFinanceCollector
from datetime import datetime, timedelta

def main():
    print("="*60)
    print(" 采集 XAUUSD=X (黄金/美元) 数据")
    print("="*60)
    
    collector = YFinanceCollector('Yahoo Finance')
    
    # 尝试多个日期范围
    end_date = datetime.now()
    start_date = end_date - timedelta(days=365)
    
    print(f"\n开始日期: {start_date.strftime('%Y-%m-%d')}")
    print(f"结束日期: {end_date.strftime('%Y-%m-%d')}")
    print(f"符号: XAUUSD=X")
    
    try:
        records, logs = collector.collect(
            symbols=['XAUUSD=X'],
            start_date=start_date.strftime('%Y-%m-%d'),
            end_date=end_date.strftime('%Y-%m-%d')
        )
        
        print(f"\n✅ 采集完成")
        print(f"记录数: {records}")
        print(f"\n日志:")
        print(logs)
        
        if records == 0:
            print("\n⚠️  XAUUSD=X 可能在 Yahoo Finance 上没有数据")
            print("建议使用替代符号:")
            print("  - GC=F (黄金期货) - 已有 252 条数据")
            print("  - 或尝试其他日期范围")
            
    except Exception as e:
        print(f"\n❌ 采集失败: {str(e)}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
