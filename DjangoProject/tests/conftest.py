"""
Pytest Fixtures 配置
提供测试所需的共享数据和客户端
"""
import pytest
from django.contrib.auth.models import User
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken
from .factories import (
    UserFactory, DataSourceFactory, IndicatorFactory,
    TimeSeriesFactory, TimeSeriesDataFactory, ETLRunFactory,
    ModelRunFactory,
    create_time_series_with_data
)


@pytest.fixture
def api_client():
    """未认证的 API 客户端"""
    return APIClient()


@pytest.fixture
def user(db):
    """创建测试用户"""
    return UserFactory()


@pytest.fixture
def auth_client(user):
    """已认证的 API 客户端"""
    client = APIClient()
    refresh = RefreshToken.for_user(user)
    client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
    return client


@pytest.fixture
def admin_user(db):
    """创建管理员用户"""
    return UserFactory(is_staff=True, is_superuser=True)


@pytest.fixture
def admin_client(admin_user):
    """管理员 API 客户端"""
    client = APIClient()
    refresh = RefreshToken.for_user(admin_user)
    client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
    return client


@pytest.fixture
def data_source(db):
    """创建数据源"""
    return DataSourceFactory(name='Yahoo Finance', source_type='yfinance')


@pytest.fixture
def indicator(data_source):
    """创建指标"""
    return IndicatorFactory(source=data_source)


@pytest.fixture
def time_series(indicator):
    """创建时间序列"""
    return TimeSeriesFactory(indicator=indicator)


@pytest.fixture
def time_series_with_data(db):
    """创建带数据的时间序列"""
    series, data_points = create_time_series_with_data(symbol='USDCNY=X', days=30)
    return series, data_points


@pytest.fixture
def multiple_series_with_data(db):
    """创建多个带数据的时间序列（用于相关性测试）"""
    symbols = ['USDCNY=X', 'GC=F', 'DX-Y.NYB']
    all_series = []
    
    for symbol in symbols:
        series, _ = create_time_series_with_data(symbol=symbol, days=30)
        all_series.append(series)
    
    return all_series


@pytest.fixture
def etl_run(data_source, user):
    """创建 ETL 任务"""
    return ETLRunFactory(source=data_source, created_by=user, status='success')


@pytest.fixture
def model_run(db, user):
    """创建模型训练任务"""
    return ModelRunFactory(created_by=user, status='completed')


@pytest.fixture
def sample_collect_payload():
    """数据采集请求示例"""
    return {
        'source_type': 'yfinance',
        'parameters': {
            'symbols': ['USDCNY=X'],
            'start_date': '2024-01-01',
            'end_date': '2024-12-31'
        }
    }


@pytest.fixture
def sample_correlation_payload():
    """相关性分析请求示例"""
    return {
        'symbols': ['USDCNY=X', 'GC=F', 'DX-Y.NYB'],
        'start_date': '2024-01-01',
        'end_date': '2024-12-31'
    }





