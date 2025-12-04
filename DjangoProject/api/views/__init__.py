# -*- coding: utf-8 -*-
"""
API Views 模块
将原 views.py 拆分为多个子模块，保持所有 API 接口不变
"""

# 基础设施
from .base import (
    health,
    StandardResultsSetPagination,
    DataSourceViewSet,
    IndicatorViewSet,
    TimeSeriesViewSet,
    ETLRunViewSet,
    ModelRunViewSet,
)

# 数据采集、查询、清理
from .data import (
    collect_data,
    get_timeseries,
    get_available_symbols,
    clear_timeseries_data,
    clear_etl_runs,
    delete_timeseries_range,
)

# 数据导出
from .export import (
    export_timeseries_data,
    list_exports,
    download_export,
    delete_export,
    generate_pdf_report,
)

# 分析功能
from .analysis import (
    calculate_correlation,
    get_3d_cube_data,
    ai_analyze,
    ai_chat,
)

# 回测功能
from .backtest_views import (
    run_backtest_api,
    run_monte_carlo_api,
)

__all__ = [
    # 基础设施
    'health',
    'StandardResultsSetPagination',
    'DataSourceViewSet',
    'IndicatorViewSet',
    'TimeSeriesViewSet',
    'ETLRunViewSet',
    'ModelRunViewSet',
    # 数据
    'collect_data',
    'get_timeseries',
    'get_available_symbols',
    'clear_timeseries_data',
    'clear_etl_runs',
    'delete_timeseries_range',
    # 导出
    'export_timeseries_data',
    'list_exports',
    'download_export',
    'delete_export',
    'generate_pdf_report',
    # 分析
    'calculate_correlation',
    'get_3d_cube_data',
    'ai_analyze',
    'ai_chat',
    # 回测
    'run_backtest_api',
    'run_monte_carlo_api',
]

