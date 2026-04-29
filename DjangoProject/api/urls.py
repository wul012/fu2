from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    health,
    DataSourceViewSet,
    IndicatorViewSet,
    TimeSeriesViewSet,
    ETLRunViewSet,
    ModelRunViewSet,
    collect_data,
    get_timeseries,
    calculate_correlation,
    get_available_symbols,
    clear_timeseries_data,
    clear_etl_runs,
    delete_timeseries_range,
    export_timeseries_data,
    list_exports,
    download_export,
    delete_export,
    generate_pdf_report,
    get_3d_cube_data,
    ai_analyze,
    ai_chat,
    run_backtest_api,
    run_monte_carlo_api,
)
from .ml_views import (
    train_ml_model,
    predict_next_value,
    list_models,
    model_info,
    feature_importance,
    delete_model,
)

# DRF Router 会自动生成标准 REST 路径：
# /api/sources/、/api/sources/<id>/、/api/series/ 等。
router = DefaultRouter()
router.register(r'sources', DataSourceViewSet, basename='datasource')
router.register(r'indicators', IndicatorViewSet, basename='indicator')
router.register(r'series', TimeSeriesViewSet, basename='timeseries')
router.register(r'etl-runs', ETLRunViewSet, basename='etlrun')
router.register(r'model-runs', ModelRunViewSet, basename='modelrun')

urlpatterns = [
    # 健康检查
    path('health/', health, name='api-health'),
    
    # 数据采集
    # collect/ 是前端“数据采集”页面的入口，会进一步调用 collectors.py。
    path('collect/', collect_data, name='collect-data'),
    path('data/clear-timeseries/', clear_timeseries_data, name='clear-timeseries-data'),
    path('data/clear-etl-runs/', clear_etl_runs, name='clear-etl-runs'),
    path('data/delete-timeseries-range/', delete_timeseries_range, name='delete-timeseries-range'),
    # 导出
    path('export/timeseries/', export_timeseries_data, name='export-timeseries'),
    path('export/report/', generate_pdf_report, name='export-report'),
    path('export/list/', list_exports, name='export-list'),
    path('export/download/', download_export, name='export-download'),
    path('export/delete/', delete_export, name='export-delete'),
    
    # 时序数据查询
    # timeseries/ 返回图表可直接使用的日期和值数组。
    path('timeseries/', get_timeseries, name='get-timeseries'),
    
    # 符号列表
    path('symbols/', get_available_symbols, name='available-symbols'),
    
    # 相关性分析
    path('metrics/correlation/', calculate_correlation, name='correlation'),
    
    # 3D数据魔方
    path('cube/3d-data/', get_3d_cube_data, name='3d-cube-data'),
    
    # AI 分析
    path('ai/analyze/', ai_analyze, name='ai-analyze'),
    path('ai/chat/', ai_chat, name='ai-chat'),
    
    # 机器学习API
    # ml/train/ 和 ml/predict/ 对应传统机器学习模型，不是 PyTorch LSTM。
    path('ml/train/', train_ml_model, name='ml-train'),
    path('ml/predict/', predict_next_value, name='ml-predict'),
    path('ml/models/', list_models, name='ml-list-models'),
    path('ml/model-info/', model_info, name='ml-model-info'),
    path('ml/feature-importance/', feature_importance, name='ml-feature-importance'),
    path('ml/delete-model/', delete_model, name='ml-delete-model'),
    
    # 回测与模拟API
    # backtest/ 是策略历史回测；monte-carlo/ 是未来路径概率模拟。
    path('backtest/', run_backtest_api, name='run-backtest'),
    path('monte-carlo/', run_monte_carlo_api, name='monte-carlo'),
    
    # DRF 路由
    path('', include(router.urls)),
]
