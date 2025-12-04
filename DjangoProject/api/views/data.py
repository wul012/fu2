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
    serializer = CollectionRequestSerializer(data=request.data)
    
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    try:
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
    
    queryset = TimeSeriesData.objects.filter(series=series)
    
    if start_date:
        queryset = queryset.filter(date__gte=start_date)
    if end_date:
        queryset = queryset.filter(date__lte=end_date)
    
    queryset = queryset.order_by('date')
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

        # 更新每个序列的统计字段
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
    ids = request.data.get('ids')
    try:
        if ids and isinstance(ids, list):
            deleted = ETLRun.objects.filter(id__in=ids).delete()
        else:
            deleted = ETLRun.objects.all().delete()
        return Response({'status': 'success', 'deleted_rows': deleted[0]})
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

