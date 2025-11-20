import django
import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'DjangoProject.settings')
django.setup()

from api.models import TimeSeries, TimeSeriesData
from api.report_generator import generate_timeseries_report
import pandas as pd

# 获取数据
series = TimeSeries.objects.get(symbol='USDCNY=X')
qs = TimeSeriesData.objects.filter(series=series).order_by('date')
rows = list(qs.values('date', 'value', 'open_value', 'high_value', 'low_value', 'close_value', 'volume'))

print(f"数据记录数: {len(rows)}")
print(f"前3条数据: {rows[:3]}")

# 转换为DataFrame
df = pd.DataFrame(rows)
print(f"\nDataFrame信息:")
print(df.info())
print(f"\n列名: {df.columns.tolist()}")
print(f"\nvalue列统计:\n{df['value'].describe()}")
print(f"\nclose_value列统计:\n{df['close_value'].describe()}")

# 测试value列的非零判断
print(f"\nvalue列有非零值: {(df['value'] != 0).any()}")
print(f"close_value列有非零值: {(df['close_value'] != 0).any()}")

# 测试生成报告
series_info = {
    'symbol': series.symbol,
    'name': series.name,
    'category': series.indicator.get_category_display(),
}

output_path = 'exports/test_debug_report.pdf'
print(f"\n开始生成报告...")
generate_timeseries_report(df, series_info, output_path)
print(f"报告已生成: {output_path}")
