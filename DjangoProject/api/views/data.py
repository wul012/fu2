# -*- coding: utf-8 -*-
"""
数据视图：采集、查询、清理
"""
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from django.utils import timezone

from ..models import TimeSeries, TimeSeriesData, ETLRun
from ..serializers import (
    TimeSeriesDataSimpleSerializer, CollectionRequestSerializer
)
from ..collectors import run_collection_task


@api_view(['POST'])
def collect_data(request):
    """
    数据采集接口
    POST /api/collect/
    {
        "source_type": "yfinance",
        "parameters": {
            "symbols": ["USDCNY=X", "XAUUSD=X"],
            "start_date": "2023-01-01",
            "end_date": "2024-12-31"
        }
    }
    """
    # 先校验请求格式，避免把缺字段或非法 source_type 传进采集器。
    serializer = CollectionRequestSerializer(data=request.data)
    
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    try:
        # 真正的外部数据拉取和落库逻辑在 collectors.py，视图层只负责收发 HTTP。
        etl_run = run_collection_task(
            source_type=serializer.validated_data['source_type'],
            parameters=serializer.validated_data['parameters']
        )
        
        return Response({
            'status': 'success',
            'task_id': etl_run.id,
            'records_processed': etl_run.records_processed,
            'log': etl_run.log
        }, status=status.HTTP_201_CREATED)
        
    except Exception as e:
        return Response({
            'status': 'error',
            'message': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
def get_timeseries(request):
    """
    查询时序数据
    GET /api/timeseries/?symbol=USDCNY=X&start_date=2023-01-01&end_date=2024-12-31
    """
    # 查询参数来自 URL，例如 /api/timeseries/?symbol=USDCNY=X。
    symbol = request.query_params.get('symbol')
    
    if not symbol:
        return Response({'error': 'symbol parameter is required'}, 
                       status=status.HTTP_400_BAD_REQUEST)
    
    try:
        series = TimeSeries.objects.get(symbol=symbol)
    except TimeSeries.DoesNotExist:
        return Response({'error': f'Symbol {symbol} not found'}, 
                       status=status.HTTP_404_NOT_FOUND)
    
    start_date = request.query_params.get('start_date')
    end_date = request.query_params.get('end_date')
    
    # QuerySet 是 Django 的懒查询对象；后续 filter/order_by 会不断叠加 SQL 条件。
    queryset = TimeSeriesData.objects.filter(series=series)
    
    if start_date:
        queryset = queryset.filter(date__gte=start_date)
    if end_date:
        queryset = queryset.filter(date__lte=end_date)
    
    queryset = queryset.order_by('date')
    # many=True 表示把多行 TimeSeriesData 序列化成数组。
    data_points = TimeSeriesDataSimpleSerializer(queryset, many=True).data
    
    return Response({
        'symbol': series.symbol,
        'name': series.name,
        'indicator': series.indicator.name,
        'category': series.indicator.category,
        'count': len(data_points),
        'data': data_points
    })


@api_view(['GET'])
def get_available_symbols(request):
    """获取所有可用的符号列表"""
    # select_related 会顺带查出 indicator，减少循环里访问外键时的额外 SQL。
    series_list = TimeSeries.objects.filter(is_active=True).select_related('indicator')
    
    symbols = []
    for series in series_list:
        symbols.append({
            'symbol': series.symbol,
            'name': series.name,
            'category': series.indicator.category,
            'data_count': series.data_count,
            'start_date': series.start_date,
            'end_date': series.end_date,
            'last_updated': series.last_updated
        })
    
    return Response({'symbols': symbols})


@api_view(['POST'])
def clear_timeseries_data(request):
    """清空采集的时序数据，可选按符号清空"""
    # symbols 为空时表示清空全部；传列表时只清空指定符号。
    symbols = request.data.get('symbols')
    try:
        if symbols and isinstance(symbols, list):
            qs_series = TimeSeries.objects.filter(symbol__in=symbols)
        else:
            qs_series = TimeSeries.objects.all()

        series_ids = list(qs_series.values_list('id', flat=True))
        deleted = TimeSeriesData.objects.filter(series_id__in=series_ids).delete()

        # 重置统计字段
        qs_series.update(data_count=0, start_date=None, end_date=None, last_updated=None)

        return Response({
            'status': 'success',
            'deleted_rows': deleted[0],
            'affected_symbols': list(qs_series.values_list('symbol', flat=True))
        })
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
def delete_timeseries_range(request):
    """
    按符号+可选时间范围删除时序数据
    POST /api/data/delete-timeseries-range/
    { "symbols": ["USDCNY=X"], "start_date": "2023-01-01", "end_date": "2024-12-31" }
    """
    # 这个接口比 clear_timeseries_data 更细，可按符号和日期范围删除部分数据。
    symbols = request.data.get('symbols') or []
    start_date = request.data.get('start_date')
    end_date = request.data.get('end_date')

    if not symbols or not isinstance(symbols, list):
        return Response({'error': 'symbols 为必填列表参数'}, status=status.HTTP_400_BAD_REQUEST)

    try:
        qs_series = TimeSeries.objects.filter(symbol__in=symbols)
        if not qs_series.exists():
            return Response({'deleted_rows': 0, 'affected_symbols': []})

        qs_data = TimeSeriesData.objects.filter(series__in=qs_series)
        if start_date:
            qs_data = qs_data.filter(date__gte=start_date)
        if end_date:
            qs_data = qs_data.filter(date__lte=end_date)

        deleted = qs_data.delete()

        # 删除数据点后，需要同步更新 TimeSeries 上的统计字段，否则前端会显示旧范围。
        for s in qs_series:
            remaining = TimeSeriesData.objects.filter(series=s)
            if remaining.exists():
                agg = remaining.order_by('date')
                s.data_count = remaining.count()
                s.start_date = agg.first().date
                s.end_date = agg.last().date
            else:
                s.data_count = 0
                s.start_date = None
                s.end_date = None
            s.last_updated = timezone.now()
            s.save(update_fields=['data_count', 'start_date', 'end_date', 'last_updated'])

        return Response({'deleted_rows': deleted[0], 'affected_symbols': list(qs_series.values_list('symbol', flat=True))})

    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
def clear_etl_runs(request):
    """清空或按ID删除采集记录（ETLRun）"""
    # 只删除任务日志，不删除已经采集到的 TimeSeriesData。
    ids = request.data.get('ids')
    try:
        if ids and isinstance(ids, list):
            deleted = ETLRun.objects.filter(id__in=ids).delete()
        else:
            deleted = ETLRun.objects.all().delete()
        return Response({'status': 'success', 'deleted_rows': deleted[0]})
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

