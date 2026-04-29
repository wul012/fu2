# -*- coding: utf-8 -*-
"""
基础视图：健康检查、分页、ViewSets
"""
from django.http import JsonResponse
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.pagination import PageNumberPagination
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import OrderingFilter

from ..models import (
    DataSource, Indicator, TimeSeries, ETLRun,
    FeatureSet, ModelRun, Prediction
)
from ..serializers import (
    DataSourceSerializer, IndicatorSerializer, TimeSeriesSerializer,
    ETLRunSerializer, ModelRunSerializer, PredictionSerializer
)


def health(request):
    """健康检查"""
    # 这个接口通常给前端、Docker healthcheck、部署平台使用：
    # 只要返回 ok=True，就说明 Django 进程至少能正常响应请求。
    return JsonResponse({
        "ok": True,
        "service": "finlab-api",
        "message": "healthy"
    })


class StandardResultsSetPagination(PageNumberPagination):
    # DRF 分页器：用于列表接口，防止一次返回过多数据拖慢前端和数据库。
    page_size = 100
    page_size_query_param = 'page_size'
    max_page_size = 1000


class DataSourceViewSet(viewsets.ModelViewSet):
    """数据源管理"""
    # ModelViewSet 会自动提供 list/retrieve/create/update/delete 等 REST 操作。
    queryset = DataSource.objects.all()
    serializer_class = DataSourceSerializer


class IndicatorViewSet(viewsets.ModelViewSet):
    """指标管理"""
    queryset = Indicator.objects.all()
    serializer_class = IndicatorSerializer
    
    def get_queryset(self):
        # get_queryset 会在每次请求时执行，因此可以根据 URL 查询参数动态过滤。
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
        # @action(detail=True) 会额外生成 /api/series/<id>/data/ 这样的子接口。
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


class ETLRunViewSet(viewsets.ReadOnlyModelViewSet):
    """ETL 任务记录"""
    # ReadOnlyModelViewSet 只提供查看能力，不允许前端直接创建或修改运行日志。
    queryset = ETLRun.objects.all().order_by('-created_at')
    serializer_class = ETLRunSerializer
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['task_type', 'status', 'source']
    ordering_fields = ['start_time', 'created_at']


class ModelRunViewSet(viewsets.ReadOnlyModelViewSet):
    """模型训练任务"""
    queryset = ModelRun.objects.all().order_by('-created_at')
    serializer_class = ModelRunSerializer
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['algorithm', 'task_type', 'status']
    ordering_fields = ['start_time', 'created_at']
