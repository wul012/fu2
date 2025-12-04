"""
数据模型测试
测试模型的创建、关系和方法
"""
import pytest
from datetime import date, timedelta
from decimal import Decimal
from .factories import (
    DataSourceFactory, IndicatorFactory, TimeSeriesFactory,
    TimeSeriesDataFactory, ETLRunFactory, UserFactory
)


class TestDataSource:
    """数据源模型测试"""
    
    @pytest.mark.django_db
    def test_create_data_source(self):
        """创建数据源"""
        source = DataSourceFactory(name='Test Source', source_type='yfinance')
        assert source.id is not None
        assert source.name == 'Test Source'
        assert source.source_type == 'yfinance'
        assert source.is_active is True
    
    @pytest.mark.django_db
    def test_data_source_str(self):
        """数据源字符串表示"""
        source = DataSourceFactory(name='Yahoo Finance')
        assert str(source) == 'Yahoo Finance'
    
    @pytest.mark.django_db
    def test_data_source_unique_name(self):
        """数据源名称唯一性"""
        DataSourceFactory(name='Unique Source')
        with pytest.raises(Exception):
            DataSourceFactory(name='Unique Source')


class TestIndicator:
    """指标模型测试"""
    
    @pytest.mark.django_db
    def test_create_indicator(self):
        """创建指标"""
        indicator = IndicatorFactory(code='USDCNY', name='美元/人民币')
        assert indicator.id is not None
        assert indicator.code == 'USDCNY'
        assert indicator.source is not None
    
    @pytest.mark.django_db
    def test_indicator_str(self):
        """指标字符串表示"""
        indicator = IndicatorFactory(code='GC=F', name='黄金期货')
        assert 'GC=F' in str(indicator)
        assert '黄金期货' in str(indicator)
    
    @pytest.mark.django_db
    def test_indicator_source_relationship(self):
        """指标与数据源关系"""
        source = DataSourceFactory()
        indicator = IndicatorFactory(source=source)
        assert indicator.source == source
        assert indicator in source.indicators.all()


class TestTimeSeries:
    """时间序列模型测试"""
    
    @pytest.mark.django_db
    def test_create_time_series(self):
        """创建时间序列"""
        series = TimeSeriesFactory(symbol='USDCNY=X')
        assert series.id is not None
        assert series.symbol == 'USDCNY=X'
    
    @pytest.mark.django_db
    def test_time_series_dates(self):
        """时间序列日期范围"""
        start = date.today() - timedelta(days=30)
        end = date.today()
        series = TimeSeriesFactory(start_date=start, end_date=end)
        assert series.start_date == start
        assert series.end_date == end
    
    @pytest.mark.django_db
    def test_time_series_indicator_relationship(self):
        """时间序列与指标关系"""
        indicator = IndicatorFactory()
        series = TimeSeriesFactory(indicator=indicator)
        assert series.indicator == indicator
        assert series in indicator.series.all()


class TestTimeSeriesData:
    """时序数据点模型测试"""
    
    @pytest.mark.django_db
    def test_create_data_point(self):
        """创建数据点"""
        data = TimeSeriesDataFactory(value=Decimal('7.1234'))
        assert data.id is not None
        assert data.value == Decimal('7.1234')
    
    @pytest.mark.django_db
    def test_data_point_ohlc(self):
        """数据点 OHLC 值"""
        value = Decimal('100.00')
        data = TimeSeriesDataFactory(
            value=value,
            open_value=Decimal('99.00'),
            high_value=Decimal('101.00'),
            low_value=Decimal('98.00'),
            close_value=Decimal('100.50')
        )
        assert data.open_value < data.high_value
        assert data.low_value < data.high_value
        assert data.low_value <= data.close_value <= data.high_value
    
    @pytest.mark.django_db
    def test_data_point_ordering(self):
        """数据点按日期排序"""
        series = TimeSeriesFactory()
        d1 = TimeSeriesDataFactory(series=series, date=date.today())
        d2 = TimeSeriesDataFactory(series=series, date=date.today() - timedelta(days=1))
        
        # 默认按日期降序排列
        points = list(series.data_points.all())
        assert points[0].date >= points[1].date


class TestETLRun:
    """ETL 任务模型测试"""
    
    @pytest.mark.django_db
    def test_create_etl_run(self):
        """创建 ETL 任务"""
        run = ETLRunFactory(task_type='collect', status='success')
        assert run.id is not None
        assert run.task_type == 'collect'
        assert run.status == 'success'
    
    @pytest.mark.django_db
    def test_etl_run_with_user(self):
        """ETL 任务关联用户"""
        user = UserFactory()
        run = ETLRunFactory(created_by=user)
        assert run.created_by == user
    
    @pytest.mark.django_db
    def test_etl_run_str(self):
        """ETL 任务字符串表示"""
        run = ETLRunFactory(task_type='collect', status='success')
        assert '数据采集' in str(run)
        assert 'success' in str(run)






