"""
标记 XAUUSD=X 为不可用
"""
import sys
import os
import django

sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'DjangoProject.settings')
django.setup()

if sys.platform == 'win32':
    os.system('chcp 65001 >nul 2>&1')
    sys.stdout.reconfigure(encoding='utf-8')

from api.models import TimeSeries, Indicator

def main():
    print("="*60)
    print(" 修复 XAUUSD=X 状态")
    print("="*60)
    
    # 查找 XAUUSD=X
    ts = TimeSeries.objects.filter(symbol='XAUUSD=X').first()
    
    if ts:
        ts.is_active = False
        ts.save()
        print(f"\n✅ XAUUSD=X 已标记为不可用")
        print(f"   数据量: {ts.data_count}")
        print(f"   原因: Yahoo Finance 上已下架 (404)")
    else:
        print(f"\n⚠️  XAUUSD=X 在数据库中不存在")
    
    # 显示所有可用符号
    print(f"\n可用的符号列表:")
    active_series = TimeSeries.objects.filter(is_active=True).order_by('symbol')
    for series in active_series:
        print(f"  ✓ {series.symbol:15s} {series.name:20s} ({series.data_count} 条)")
    
    print(f"\n💡 建议: 使用 GC=F (黄金期货) 代替 XAUUSD=X")

if __name__ == "__main__":
    main()
