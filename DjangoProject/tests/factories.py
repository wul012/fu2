"""
测试数据工厂
使用 Factory Boy 创建测试数据
"""
import factory
from factory.django import DjangoModelFactory
from django.contrib.auth.models import User
from api.models import DataSource, Indicator, TimeSeries, TimeSeriesData, ETLRun, ModelRun
from datetime import date, datetime, timedelta
from decimal import Decimal
import random


class UserFactory(DjangoModelFactory):
    """用户工厂"""

    class Meta:
        model = User

    username = factory.Sequence(lambda n: f'user{n}')
    email = factory.LazyAttribute(lambda obj: f'{obj.username}@test.com')
    password = factory.PostGenerationMethodCall('set_password', 'testpass123')
    is_active = True


class ModelRunFactory(DjangoModelFactory):
    """模型训练任务工厂"""

    class Meta:
        model = ModelRun

    name = factory.Sequence(lambda n: f'Test Model Run {n}')
    algorithm = factory.Iterator(['lasso', 'ridge', 'rf'])
    task_type = 'regression'
    parameters = {'alpha': 1.0}
    status = 'completed'
    created_by = factory.SubFactory(UserFactory)


class DataSourceFactory(DjangoModelFactory):
    """数据源工厂"""

    class Meta:
        model = DataSource

    name = factory.Sequence(lambda n: f'DataSource{n}')
    source_type = factory.Iterator(['yfinance', 'worldbank', 'fred'])
    base_url = factory.LazyAttribute(lambda obj: f'https://api.{obj.name.lower()}.com')
    api_key_required = False
    description = factory.Faker('text', max_nb_chars=200)
    is_active = True


class IndicatorFactory(DjangoModelFactory):
    """指标工厂"""

    class Meta:
        model = Indicator

    code = factory.Sequence(lambda n: f'IND{n:04d}')
    name = factory.Faker('company')
    source = factory.SubFactory(DataSourceFactory)
    category = factory.Iterator(['fx', 'commodity', 'macro', 'rate', 'index'])
    frequency = 'daily'
    unit = factory.Iterator(['USD', '%', 'CNY', 'oz'])
    description = factory.Faker('text', max_nb_chars=100)
    is_active = True


class TimeSeriesFactory(DjangoModelFactory):
    """时间序列工厂"""

    class Meta:
        model = TimeSeries

    indicator = factory.SubFactory(IndicatorFactory)
    symbol = factory.Iterator(['USDCNY=X', 'GC=F', 'CL=F', 'DX-Y.NYB', 'EURUSD=X'])
    name = factory.LazyAttribute(lambda obj: f'{obj.symbol} Series')
    start_date = factory.LazyFunction(lambda: date.today() - timedelta(days=365))
    end_date = factory.LazyFunction(date.today)
    data_count = factory.LazyFunction(lambda: random.randint(200, 365))
    last_updated = factory.LazyFunction(datetime.now)
    is_active = True


class TimeSeriesDataFactory(DjangoModelFactory):
    """时序数据点工厂"""

    class Meta:
        model = TimeSeriesData

    series = factory.SubFactory(TimeSeriesFactory)
    date = factory.LazyFunction(date.today)
    value = factory.LazyFunction(lambda: Decimal(str(round(random.uniform(1, 1000), 6))))
    open_value = factory.LazyAttribute(lambda obj: obj.value * Decimal('0.99'))
    high_value = factory.LazyAttribute(lambda obj: obj.value * Decimal('1.02'))
    low_value = factory.LazyAttribute(lambda obj: obj.value * Decimal('0.98'))
    close_value = factory.LazyAttribute(lambda obj: obj.value)
    volume = factory.LazyFunction(lambda: random.randint(100000, 10000000))


class ETLRunFactory(DjangoModelFactory):
    """ETL任务工厂"""

    class Meta:
        model = ETLRun

    task_type = factory.Iterator(['collect', 'clean', 'feature'])
    source = factory.SubFactory(DataSourceFactory)
    status = factory.Iterator(['pending', 'running', 'success', 'failed'])
    start_time = factory.LazyFunction(datetime.now)
    end_time = factory.LazyAttribute(
        lambda obj: obj.start_time + timedelta(minutes=random.randint(1, 30))
        if obj.status in ['success', 'failed'] else None
    )
    records_processed = factory.LazyFunction(lambda: random.randint(0, 1000))
    error_message = factory.LazyAttribute(
        lambda obj: 'Test error message' if obj.status == 'failed' else ''
    )


def create_time_series_with_data(symbol='USDCNY=X', days=30):
    """
    创建带有数据点的时间序列
    """
    source, _ = DataSource.objects.get_or_create(
        name='Yahoo Finance', 
        defaults={'source_type': 'yfinance'}
    )
    indicator, _ = Indicator.objects.get_or_create(
        source=source, 
        code=symbol,
        defaults={'name': f'{symbol} Indicator', 'category': 'fx'}
    )
    series, _ = TimeSeries.objects.get_or_create(
        indicator=indicator,
        symbol=symbol,
        defaults={
            'name': f'{symbol} Test Series',
            'start_date': date.today() - timedelta(days=days),
            'end_date': date.today(),
            'data_count': days
        }
    )
    
    # 清理旧数据点以确保幂等性
    series.data_points.all().delete()
    
    # 创建数据点
    base_value = Decimal('7.2000')  # 模拟汇率
    data_points = []

    for i in range(days):
        current_date = date.today() - timedelta(days=days - i - 1)
        # 模拟随机波动
        change = Decimal(str(random.uniform(-0.05, 0.05)))
        value = base_value + change
        base_value = value  # 累积变化

        data_points.append(TimeSeriesDataFactory(
            series=series,
            date=current_date,
            value=value,
            open_value=value - Decimal('0.01'),
            high_value=value + Decimal('0.02'),
            low_value=value - Decimal('0.02'),
            close_value=value,
            volume=random.randint(1000000, 5000000)
        ))

    return series, data_points





