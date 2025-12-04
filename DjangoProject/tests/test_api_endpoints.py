"""
API 端点测试
覆盖所有主要 API 端点的功能测试
"""
import pytest
from django.urls import reverse
from rest_framework import status


class TestHealthEndpoint:
    """健康检查端点测试"""
    
    def test_health_check_returns_ok(self, api_client):
        """健康检查应返回成功状态"""
        resp = api_client.get('/api/health/')
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()
        assert data['ok'] is True
        assert data['service'] == 'finlab-api'
    
    def test_health_check_no_auth_required(self, api_client):
        """健康检查不需要认证"""
        resp = api_client.get('/api/health/')
        assert resp.status_code == status.HTTP_200_OK


class TestSymbolsEndpoint:
    """符号列表端点测试"""
    
    @pytest.mark.django_db
    def test_get_symbols_empty(self, api_client):
        """无数据时返回空列表"""
        resp = api_client.get('/api/symbols/')
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()
        assert 'symbols' in data
        assert data['symbols'] == []
    
    @pytest.mark.django_db
    def test_get_symbols_with_data(self, api_client, time_series_with_data):
        """有数据时返回符号列表"""
        series, _ = time_series_with_data
        resp = api_client.get('/api/symbols/')
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()
        assert len(data['symbols']) >= 1
        symbols = [s['symbol'] for s in data['symbols']]
        assert series.symbol in symbols


class TestTimeSeriesEndpoint:
    """时序数据端点测试"""
    
    @pytest.mark.django_db
    def test_get_timeseries_missing_symbol(self, api_client):
        """缺少符号参数时返回 400"""
        resp = api_client.get('/api/timeseries/')
        assert resp.status_code == status.HTTP_400_BAD_REQUEST
    
    @pytest.mark.django_db
    def test_get_timeseries_not_found(self, api_client):
        """查询不存在的符号返回 404"""
        resp = api_client.get('/api/timeseries/', {'symbol': 'NONEXISTENT'})
        assert resp.status_code == status.HTTP_404_NOT_FOUND
    
    @pytest.mark.django_db
    def test_get_timeseries_success(self, api_client, time_series_with_data):
        """成功获取时序数据"""
        series, data_points = time_series_with_data
        resp = api_client.get('/api/timeseries/', {'symbol': series.symbol})
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()
        assert data['symbol'] == series.symbol
        assert 'data' in data
        assert len(data['data']) == len(data_points)
    
    @pytest.mark.django_db
    def test_get_timeseries_with_date_filter(self, api_client, time_series_with_data):
        """日期过滤应正确工作"""
        series, data_points = time_series_with_data
        start_date = data_points[10].date.isoformat()
        end_date = data_points[20].date.isoformat()
        
        resp = api_client.get('/api/timeseries/', {
            'symbol': series.symbol,
            'start_date': start_date,
            'end_date': end_date
        })
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()
        # 验证返回的数据在日期范围内
        for point in data['data']:
            assert start_date <= point['date'] <= end_date


class TestCorrelationEndpoint:
    """相关性分析端点测试"""
    
    @pytest.mark.django_db
    def test_correlation_requires_symbols(self, api_client):
        """相关性分析需要符号参数"""
        resp = api_client.post('/api/metrics/correlation/', {}, content_type='application/json')
        assert resp.status_code == status.HTTP_400_BAD_REQUEST
    
    @pytest.mark.django_db
    def test_correlation_needs_multiple_symbols(self, api_client, time_series_with_data):
        """相关性分析需要至少2个符号"""
        series, _ = time_series_with_data
        resp = api_client.post('/api/metrics/correlation/', 
                               {'symbols': [series.symbol]}, 
                               content_type='application/json')
        assert resp.status_code == status.HTTP_400_BAD_REQUEST
    
    @pytest.mark.django_db
    def test_correlation_missing_symbols(self, api_client):
        """不存在的符号应返回 404"""
        resp = api_client.post('/api/metrics/correlation/', 
                               {'symbols': ['FAKE1', 'FAKE2']}, 
                               content_type='application/json')
        assert resp.status_code == status.HTTP_404_NOT_FOUND
        data = resp.json()
        assert 'missing_symbols' in data
    
    @pytest.mark.django_db
    def test_correlation_success(self, api_client, multiple_series_with_data):
        """成功计算相关性矩阵"""
        symbols = [s.symbol for s in multiple_series_with_data]
        resp = api_client.post('/api/metrics/correlation/', 
                               {'symbols': symbols}, 
                               content_type='application/json')
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()
        assert 'correlation_matrix' in data
        assert len(data['correlation_matrix']) == len(symbols)


class TestETLRunsEndpoint:
    """ETL 任务端点测试"""
    
    @pytest.mark.django_db
    def test_list_etl_runs(self, api_client, etl_run):
        """获取 ETL 任务列表"""
        resp = api_client.get('/api/etl-runs/')
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()
        assert 'results' in data or isinstance(data, list)
    
    @pytest.mark.django_db
    def test_get_etl_run_detail(self, api_client, etl_run):
        """获取单个 ETL 任务详情"""
        resp = api_client.get(f'/api/etl-runs/{etl_run.id}/')
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()
        assert data['id'] == etl_run.id


class TestDataSourcesEndpoint:
    """数据源端点测试"""
    
    @pytest.mark.django_db
    def test_list_data_sources(self, api_client, data_source):
        """获取数据源列表"""
        resp = api_client.get('/api/sources/')
        assert resp.status_code == status.HTTP_200_OK


class TestCubeEndpoint:
    """3D 魔方数据端点测试"""
    
    @pytest.mark.django_db
    def test_get_cube_data_empty(self, api_client):
        """无数据时返回空结构"""
        resp = api_client.get('/api/cube/3d-data/')
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()
        assert 'dates' in data
        assert 'symbols' in data
        assert 'data' in data
    
    @pytest.mark.django_db
    def test_get_cube_data_with_data(self, api_client, multiple_series_with_data):
        """有数据时返回完整结构"""
        resp = api_client.get('/api/cube/3d-data/', {'days': 30})
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()
        assert len(data['symbols']) > 0
        assert len(data['dates']) > 0


class TestExportEndpoints:
    """导出端点测试"""
    
    @pytest.mark.django_db
    def test_list_exports(self, api_client):
        """获取导出列表"""
        resp = api_client.get('/api/export/list/')
        assert resp.status_code == status.HTTP_200_OK
    
    @pytest.mark.django_db
    def test_export_timeseries_missing_params(self, api_client):
        """导出缺少参数应返回 400"""
        resp = api_client.post('/api/export/timeseries/', {}, content_type='application/json')
        assert resp.status_code == status.HTTP_400_BAD_REQUEST


class TestMLModelFileEndpoints:
    """机器学习模型文件端点测试"""

    # 注意：这些测试依赖于文件系统，可能需要模拟 os.listdir 等
    # 这里我们只做基本的功能性测试

    @pytest.mark.django_db
    def test_list_ml_models_from_fs(self, api_client):
        """测试从文件系统获取模型列表"""
        # 实际测试需要模拟模型文件存在于 'models/' 目录
        resp = api_client.get('/api/ml/models/')
        assert resp.status_code == status.HTTP_200_OK


class TestModelRunEndpoints:
    """模型训练任务(数据库记录)端点测试"""

    @pytest.mark.django_db
    def test_list_model_runs_empty(self, api_client):
        """无模型运行时返回空列表"""
        resp = api_client.get('/api/model-runs/')
        assert resp.status_code == status.HTTP_200_OK
        assert resp.json()['results'] == []

    @pytest.mark.django_db
    def test_list_model_runs_with_data(self, api_client, model_run):
        """成功获取模型运行列表"""
        resp = api_client.get('/api/model-runs/')
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()
        assert len(data['results']) == 1
        assert data['results'][0]['name'] == model_run.name





