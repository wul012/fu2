# -*- coding: utf-8 -*-
"""
基础视图：健康检查、分页、ViewSets
"""
from django.http import JsonResponse
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.pagination import PageNumberPagination

from ..models import DataSource, Indicator, TimeSeries, TimeSeriesData, ETLRun
from ..serializers import (
    DataSourceSerializer, IndicatorSerializer, TimeSeriesSerializer,
    TimeSeriesDataSimpleSerializer, ETLRunSerializer,
)


def health(request):
    """健康检查"""
    return JsonResponse({
        "ok": True,
        "service": "finlab-api",
        "message": "healthy"
    })


class StandardResultsSetPagination(PageNumberPagination):
    page_size = 100
    page_size_query_param = 'page_size'
    max_page_size = 1000


class DataSourceViewSet(viewsets.ModelViewSet):
    """数据源管理"""
    queryset = DataSource.objects.all()
    serializer_class = DataSourceSerializer


class IndicatorViewSet(viewsets.ModelViewSet):
    """指标管理"""
    queryset = Indicator.objects.all()
    serializer_class = IndicatorSerializer
    
    def get_queryset(self):
        queryset = super().get_queryset()
        category = self.request.query_params.get('category', None)
        source = self.request.query_params.get('source', None)
        
        if category:
            queryset = queryset.filter(category=category)
        if source:
            queryset = queryset.filter(source__name=source)
        
        return queryset


class TimeSeriesViewSet(viewsets.ModelViewSet):
    """时间序列管理"""
    queryset = TimeSeries.objects.all()
    serializer_class = TimeSeriesSerializer
    
    def get_queryset(self):
        queryset = super().get_queryset()
        symbol = self.request.query_params.get('symbol', None)
        
        if symbol:
            queryset = queryset.filter(symbol__icontains=symbol)
        
        return queryset
    
    @action(detail=True, methods=['get'])
    def data(self, request, pk=None):
        """获取时间序列的数据点"""
        series = self.get_object()
        start_date = request.query_params.get('start_date', None)
        end_date = request.query_params.get('end_date', None)
        
        queryset = TimeSeriesData.objects.filter(series=series)
        
        if start_date:
            queryset = queryset.filter(date__gte=start_date)
        if end_date:
            queryset = queryset.filter(date__lte=end_date)
        
        queryset = queryset.order_by('date')
        serializer = TimeSeriesDataSimpleSerializer(queryset, many=True)
        
        return Response({
            'symbol': series.symbol,
            'name': series.name,
            'data': serializer.data
        })


class ETLRunViewSet(viewsets.ModelViewSet):
    """ETL任务管理"""
    queryset = ETLRun.objects.all()
    serializer_class = ETLRunSerializer
    pagination_class = StandardResultsSetPagination
    
    def get_queryset(self):
        queryset = super().get_queryset()
        task_type = self.request.query_params.get('task_type', None)
        status_param = self.request.query_params.get('status', None)
        
        if task_type:
            queryset = queryset.filter(task_type=task_type)
        if status_param:
            queryset = queryset.filter(status=status_param)
        
        return queryset.order_by('-created_at')

