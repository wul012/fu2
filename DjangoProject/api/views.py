from django.http import JsonResponse, FileResponse
import os
from rest_framework import viewsets, status
from rest_framework.decorators import action, api_view
from rest_framework.response import Response
from rest_framework.pagination import PageNumberPagination
from django.db.models import Q
from django.utils import timezone
import pandas as pd
from datetime import datetime, timedelta
from .models import (
    DataSource, Indicator, TimeSeries, TimeSeriesData,
    ETLRun, ModelRun, Prediction, Export
)
from .serializers import (
    DataSourceSerializer, IndicatorSerializer, TimeSeriesSerializer,
    TimeSeriesDataSerializer, TimeSeriesDataSimpleSerializer,
    ETLRunSerializer, ModelRunSerializer, PredictionSerializer, ExportSerializer,
    CollectionRequestSerializer, TimeSeriesQuerySerializer, CorrelationRequestSerializer
)
from .collectors import run_collection_task
from .report_generator import generate_timeseries_report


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
        status = self.request.query_params.get('status', None)
        
        if task_type:
            queryset = queryset.filter(task_type=task_type)
        if status:
            queryset = queryset.filter(status=status)
        
        return queryset.order_by('-created_at')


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


@api_view(['POST'])
def calculate_correlation(request):
    """
    计算相关性矩阵
    POST /api/metrics/correlation/
    {
        "symbols": ["USDCNY=X", "XAUUSD=X", "DX-Y.NYB"],
        "start_date": "2023-01-01",
        "end_date": "2024-12-31"
    }
    """
    serializer = CorrelationRequestSerializer(data=request.data)
    
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    symbols = serializer.validated_data['symbols']
    start_date = serializer.validated_data.get('start_date')
    end_date = serializer.validated_data.get('end_date')
    
    try:
        # 收集所有时序数据
        data_dict = {}
        missing_symbols = []
        empty_symbols = []
        
        for symbol in symbols:
            try:
                series = TimeSeries.objects.get(symbol=symbol)
                queryset = TimeSeriesData.objects.filter(series=series)
                
                if start_date:
                    queryset = queryset.filter(date__gte=start_date)
                if end_date:
                    queryset = queryset.filter(date__lte=end_date)
                
                queryset = queryset.order_by('date')
                
                # 转换为 pandas Series
                dates = [item.date for item in queryset]
                values = [float(item.value) for item in queryset]
                
                if dates:
                    data_dict[symbol] = pd.Series(values, index=dates)
                else:
                    empty_symbols.append(symbol)
                
            except TimeSeries.DoesNotExist:
                missing_symbols.append(symbol)
        
        # 检查是否有可用数据
        if missing_symbols:
            return Response({
                'error': f'以下符号不存在: {", ".join(missing_symbols)}',
                'missing_symbols': missing_symbols,
                'suggestion': '请先采集这些符号的数据'
            }, status=status.HTTP_404_NOT_FOUND)
        
        if empty_symbols:
            return Response({
                'error': f'以下符号没有数据: {", ".join(empty_symbols)}',
                'empty_symbols': empty_symbols,
                'available_symbols': list(data_dict.keys()),
                'suggestion': '某些符号可能已下架或尚未采集数据。XAUUSD=X 请使用 GC=F (黄金期货) 代替'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        if len(data_dict) < 2:
            return Response({
                'error': '至少需要2个有数据的符号才能计算相关性',
                'available_symbols': list(data_dict.keys())
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # 创建 DataFrame
        df = pd.DataFrame(data_dict)
        
        # 计算相关性矩阵
        corr_matrix = df.corr()
        
        # 转换为字典格式
        correlation_data = []
        for idx, row in corr_matrix.iterrows():
            correlation_data.append({
                'symbol': idx,
                'correlations': row.to_dict()
            })
        
        return Response({
            'symbols': symbols,
            'correlation_matrix': correlation_data,
            'data_points': len(df)
        })
        
    except Exception as e:
        return Response({
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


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


# ===================== 数据导出 =====================

@api_view(['POST'])
def export_timeseries_data(request):
    """
    导出时序数据为 CSV/JSON
    POST /api/export/timeseries/
    {
        "symbol": "USDCNY=X",
        "start_date": "2024-01-01",     # 可选
        "end_date": "2024-12-31",       # 可选
        "format": "csv" | "json",
        "include_metadata": true
    }
    返回: { id, file_name, file_path, file_size, file_url }
    """
    symbol = request.data.get('symbol')
    start_date = request.data.get('start_date')
    end_date = request.data.get('end_date')
    fmt = (request.data.get('format') or 'csv').lower()
    include_metadata = bool(request.data.get('include_metadata', True))

    if not symbol:
        return Response({'error': 'symbol 必填'}, status=status.HTTP_400_BAD_REQUEST)
    if fmt not in ['csv', 'json', 'xlsx']:
        return Response({'error': f'暂不支持的导出格式: {fmt}'}, status=status.HTTP_400_BAD_REQUEST)

    try:
        # 查询数据
        try:
            series = TimeSeries.objects.get(symbol=symbol)
        except TimeSeries.DoesNotExist:
            return Response({'error': f'未找到符号 {symbol}'}, status=status.HTTP_404_NOT_FOUND)

        qs = TimeSeriesData.objects.filter(series=series)
        if start_date:
            qs = qs.filter(date__gte=start_date)
        if end_date:
            qs = qs.filter(date__lte=end_date)
        qs = qs.order_by('date')

        rows = list(qs.values('date', 'value', 'open_value', 'high_value', 'low_value', 'close_value', 'volume'))
        if not rows:
            return Response({'error': '所选范围内无数据'}, status=status.HTTP_400_BAD_REQUEST)

        # 转 DataFrame
        df = pd.DataFrame(rows)
        df['date'] = pd.to_datetime(df['date']).dt.strftime('%Y-%m-%d')
        if include_metadata:
            df.insert(0, 'symbol', series.symbol)
            df.insert(1, 'name', series.name)
            df.insert(2, 'category', series.indicator.category)

        # 输出目录
        out_dir = 'exports'
        os.makedirs(out_dir, exist_ok=True)
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        date_part = ''
        if start_date or end_date:
            date_part = f"_{(start_date or 'NA').replace('-', '')}_{(end_date or 'NA').replace('-', '')}"
        file_base = f"timeseries_{series.symbol.replace('=', '').replace('/', '-')}{date_part}_{ts}"

        if fmt == 'csv':
            file_name = f"{file_base}.csv"
            file_path = os.path.join(out_dir, file_name)
            df.to_csv(file_path, index=False)
        elif fmt == 'json':
            file_name = f"{file_base}.json"
            file_path = os.path.join(out_dir, file_name)
            # JSON 结构带元信息
            payload = {
                'symbol': series.symbol,
                'name': series.name,
                'category': series.indicator.category,
                'start_date': start_date,
                'end_date': end_date,
                'rows': rows
            } if include_metadata else rows
            import json as _json
            with open(file_path, 'w', encoding='utf-8') as f:
                _json.dump(payload, f, ensure_ascii=False)
        elif fmt == 'xlsx':
            file_name = f"{file_base}.xlsx"
            file_path = os.path.join(out_dir, file_name)
            try:
                # 写入 Excel，包含 Data 与 Meta 两个 sheet（当 include_metadata=True）
                with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
                    df.to_excel(writer, index=False, sheet_name='Data')
                    if include_metadata:
                        meta_df = pd.DataFrame([
                            {'key': 'symbol', 'value': series.symbol},
                            {'key': 'name', 'value': series.name},
                            {'key': 'category', 'value': series.indicator.category},
                            {'key': 'start_date', 'value': start_date},
                            {'key': 'end_date', 'value': end_date},
                            {'key': 'rows', 'value': len(df)}
                        ])
                        meta_df.to_excel(writer, index=False, sheet_name='Meta')
            except ImportError:
                return Response({'error': '缺少 openpyxl 依赖，请先安装：pip install openpyxl'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        file_size = os.path.getsize(file_path)

        # 记录导出
        exp = Export.objects.create(
            export_type=fmt,
            file_name=file_name,
            file_path=file_path,
            file_size=file_size,
            status='completed',
            parameters={
                'symbol': symbol,
                'start_date': start_date,
                'end_date': end_date,
                'include_metadata': include_metadata
            }
        )

        return Response({
            'id': exp.id,
            'file_name': file_name,
            'file_path': file_path,
            'file_size': file_size,
            'file_url': f"/api/export/download/?path={file_path}"
        })
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
def list_exports(request):
    """导出记录列表（支持过滤与分页）"""
    qs = Export.objects.all().order_by('-created_at')

    # 过滤条件
    fmt = request.query_params.get('type')
    symbol = request.query_params.get('symbol')
    q = request.query_params.get('q')
    start = request.query_params.get('start')
    end = request.query_params.get('end')

    if fmt:
        qs = qs.filter(export_type=fmt)
    if symbol:
        qs = qs.filter(parameters__symbol=symbol)
    if q:
        qs = qs.filter(file_name__icontains=q)
    if start:
        qs = qs.filter(created_at__gte=start)
    if end:
        qs = qs.filter(created_at__lte=end)

    # 分页
    try:
        page = int(request.query_params.get('page', 1))
        page_size = int(request.query_params.get('page_size', 20))
        page = max(page, 1)
        page_size = max(min(page_size, 200), 1)
    except Exception:
        page, page_size = 1, 20

    total = qs.count()
    start_idx = (page - 1) * page_size
    end_idx = start_idx + page_size
    items = list(qs[start_idx:end_idx])

    data = ExportSerializer(items, many=True).data
    return Response({
        'exports': data,
        'count': total,
        'page': page,
        'page_size': page_size
    })


@api_view(['GET'])
def download_export(request):
    """下载导出文件: GET /api/export/download/?path=exports/xxx.csv 或 ?id=1"""
    path = request.query_params.get('path')
    exp_id = request.query_params.get('id')
    if not path and not exp_id:
        return Response({'error': '必须提供 path 或 id'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        if exp_id:
            exp = Export.objects.get(id=exp_id)
            path = exp.file_path
        norm = os.path.normpath(path).replace('\\', '/')
        if not norm.startswith('exports/'):
            return Response({'error': '仅允许下载 exports/ 目录下的文件'}, status=status.HTTP_400_BAD_REQUEST)
        if not os.path.exists(path):
            return Response({'error': '文件不存在'}, status=status.HTTP_404_NOT_FOUND)
        file_name = os.path.basename(path)
        resp = FileResponse(open(path, 'rb'))
        resp['Content-Disposition'] = f'attachment; filename="{file_name}"'
        return resp
    except Export.DoesNotExist:
        return Response({'error': '记录不存在'}, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
def delete_export(request):
    """删除导出文件及记录: POST /api/export/delete/ { id } 或 { path }"""
    exp_id = request.data.get('id')
    path = request.data.get('path')
    if not exp_id and not path:
        return Response({'error': '必须提供 id 或 path'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        if exp_id:
            exp = Export.objects.get(id=exp_id)
            path = exp.file_path
        norm = os.path.normpath(path).replace('\\', '/')
        if not norm.startswith('exports/'):
            return Response({'error': '仅允许删除 exports/ 目录下的文件'}, status=status.HTTP_400_BAD_REQUEST)
        if os.path.exists(path):
            os.remove(path)
        if exp_id:
            exp.delete()
        else:
            Export.objects.filter(file_path=path).delete()
        return Response({'status': 'success'})
    except Export.DoesNotExist:
        return Response({'error': '记录不存在'}, status=status.HTTP_404_NOT_FOUND)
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


# ===================== PDF报告生成 =====================

@api_view(['POST'])
def generate_pdf_report(request):
    """
    生成PDF分析报告
    POST /api/export/report/
    {
        "symbol": "USDCNY=X",
        "start_date": "2024-01-01",     # 可选
        "end_date": "2024-12-31",       # 可选
        "include_charts": true,          # 是否包含图表
        "include_statistics": true       # 是否包含统计分析
    }
    返回: { id, file_name, file_path, file_size, file_url }
    """
    symbol = request.data.get('symbol')
    start_date = request.data.get('start_date')
    end_date = request.data.get('end_date')
    include_charts = request.data.get('include_charts', True)
    include_statistics = request.data.get('include_statistics', True)

    if not symbol:
        return Response({'error': 'symbol 必填'}, status=status.HTTP_400_BAD_REQUEST)

    try:
        # 查询时间序列
        try:
            series = TimeSeries.objects.get(symbol=symbol)
        except TimeSeries.DoesNotExist:
            return Response({'error': f'未找到符号 {symbol}'}, status=status.HTTP_404_NOT_FOUND)

        # 查询数据
        qs = TimeSeriesData.objects.filter(series=series)
        if start_date:
            qs = qs.filter(date__gte=start_date)
        if end_date:
            qs = qs.filter(date__lte=end_date)
        qs = qs.order_by('date')

        rows = list(qs.values('date', 'value', 'open_value', 'high_value', 'low_value', 'close_value', 'volume'))
        if not rows:
            return Response({'error': '所选范围内无数据'}, status=status.HTTP_400_BAD_REQUEST)

        # 转换为DataFrame
        df = pd.DataFrame(rows)
        
        # 准备序列信息
        series_info = {
            'symbol': series.symbol,
            'name': series.name,
            'category': series.indicator.get_category_display(),
        }

        # 生成文件名和路径
        out_dir = 'exports'
        os.makedirs(out_dir, exist_ok=True)
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        date_part = ''
        if start_date or end_date:
            date_part = f"_{(start_date or 'NA').replace('-', '')}_{(end_date or 'NA').replace('-', '')}"
        file_name = f"report_{series.symbol.replace('=', '').replace('/', '-')}{date_part}_{ts}.pdf"
        file_path = os.path.join(out_dir, file_name)

        # 生成PDF报告
        generate_timeseries_report(df, series_info, file_path)

        # 获取文件大小
        file_size = os.path.getsize(file_path)

        # 记录导出
        exp = Export.objects.create(
            export_type='pdf',
            file_name=file_name,
            file_path=file_path,
            file_size=file_size,
            status='completed',
            parameters={
                'symbol': symbol,
                'start_date': start_date,
                'end_date': end_date,
                'include_charts': include_charts,
                'include_statistics': include_statistics
            }
        )

        return Response({
            'id': exp.id,
            'file_name': file_name,
            'file_path': file_path,
            'file_size': file_size,
            'file_url': f"/api/export/download/?path={file_path}"
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
def get_3d_cube_data(request):
    """
    获取3D数据魔方所需的数据
    支持参数：
    - days: 获取最近N天的数据，默认30天
    - symbols: 货币对列表，逗号分隔，默认所有
    """
    try:
        days = int(request.GET.get('days', 30))
        symbols_param = request.GET.get('symbols', '')
        
        # 获取数据库中最新的数据日期作为结束日期（而非今天）
        latest_data = TimeSeriesData.objects.order_by('-date').first()
        if latest_data:
            end_date = latest_data.date
        else:
            end_date = timezone.now().date()
        start_date = end_date - timedelta(days=days)
        
        # 获取符号列表 - 放宽条件，获取所有有数据的时间序列
        if symbols_param:
            symbol_list = symbols_param.split(',')
            series_list = list(TimeSeries.objects.filter(symbol__in=symbol_list))
        else:
            # 获取有最近数据的前8个时间序列
            series_list = list(TimeSeries.objects.filter(
                data_points__date__gte=start_date
            ).distinct()[:8])
        
        if not series_list:
            return Response({
                'dates': [],
                'symbols': [],
                'data': [],
                'message': '没有找到符合条件的数据'
            })
        
        result = {
            'dates': [],
            'symbols': [],
            'data': []  # 3D数组 [symbol_idx][date_idx] = {value, change_pct}
        }
        
        # 收集所有日期（使用第一个series的日期）
        first_series = series_list[0]
        date_data = TimeSeriesData.objects.filter(
            series=first_series,
            date__gte=start_date,
            date__lte=end_date
        ).order_by('date').values_list('date', flat=True)
        result['dates'] = [d.strftime('%Y-%m-%d') for d in date_data]
        
        if not result['dates']:
            return Response({
                'dates': [],
                'symbols': [],
                'data': [],
                'message': '指定日期范围内没有数据'
            })
        
        # 为每个货币对收集数据
        for series in series_list:
            symbol_data = []
            result['symbols'].append({
                'symbol': series.symbol,
                'name': series.name or series.symbol,
                'category': series.indicator.get_category_display() if series.indicator else 'Unknown'
            })
            
            # 获取该货币对的数据
            data_qs = TimeSeriesData.objects.filter(
                series=series,
                date__gte=start_date,
                date__lte=end_date
            ).order_by('date')
            
            # 创建日期到数据的映射
            data_map = {}
            for data_point in data_qs:
                data_map[data_point.date] = data_point
            
            # 按照统一的日期列表填充数据
            prev_value = None
            for date_str in result['dates']:
                date_obj = datetime.strptime(date_str, '%Y-%m-%d').date()
                
                if date_obj in data_map:
                    data_point = data_map[date_obj]
                    value = float(data_point.close_value or data_point.value or 0)
                else:
                    value = 0
                
                # 计算涨跌幅
                change_pct = 0
                if prev_value and prev_value != 0 and value != 0:
                    change_pct = ((value - prev_value) / prev_value) * 100
                
                symbol_data.append({
                    'value': value,
                    'change_pct': round(change_pct, 2),
                    'volume': data_map[date_obj].volume if date_obj in data_map else 0
                })
                
                if value != 0:
                    prev_value = value
            
            result['data'].append(symbol_data)
        
        return Response(result)
    except Exception as e:
        import traceback
        traceback.print_exc()
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
def ai_analyze(request):
    """
    AI 分析金融数据
    接收数据摘要，返回 AI 生成的分析报告
    """
    from .ai_analysis import analyze_financial_data
    
    try:
        data = request.data
        result = analyze_financial_data(data)
        return Response(result)
    except Exception as e:
        import traceback
        traceback.print_exc()
        return Response({
            'success': False,
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
def ai_chat(request):
    """
    AI 对话
    """
    from .ai_analysis import chat_with_ai
    
    try:
        data = request.data
        result = chat_with_ai(data)
        return Response(result)
    except Exception as e:
        import traceback
        traceback.print_exc()
        return Response({
            'success': False,
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
def run_backtest_api(request):
    """
    策略回测 API
    
    请求参数:
        symbol: 交易符号
        strategy: 策略名称 (ma_cross, rsi, momentum)
        days: 回测天数
        params: 策略参数
    """
    from .backtest import run_backtest
    
    try:
        data = request.data
        symbol = data.get('symbol', 'USDCNY=X')
        strategy = data.get('strategy', 'ma_cross')
        days = data.get('days', 180)
        params = data.get('params', {})
        
        result = run_backtest(symbol, strategy, days, **params)
        
        return Response({
            'success': True,
            **result
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return Response({
            'success': False,
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
def run_monte_carlo_api(request):
    """
    蒙特卡洛模拟 API
    
    请求参数:
        symbol: 交易符号
        days: 预测天数
        history_days: 历史数据天数（用于计算波动率）
        simulations: 模拟次数
    """
    from .backtest import run_monte_carlo
    
    try:
        data = request.data
        symbol = data.get('symbol', 'USDCNY=X')
        days = data.get('days', 5)
        history_days = data.get('history_days', 756)
        simulations = data.get('simulations', 1000)
        threshold = data.get('threshold', 0.005)
        start_date = data.get('start_date', '2020-01-01')
        
        result = run_monte_carlo(
            symbol,
            days,
            simulations,
            history_days=history_days,
            threshold=threshold,
            start_date=start_date,
        )
        
        return Response({
            'success': True,
            **result
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return Response({
            'success': False,
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
