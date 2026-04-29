# -*- coding: utf-8 -*-
"""
分析视图：相关性分析、3D数据魔方、AI分析
"""
from datetime import datetime, timedelta

import pandas as pd
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from django.utils import timezone

from ..models import TimeSeries, TimeSeriesData
from ..serializers import CorrelationRequestSerializer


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
    # 相关性分析至少需要两个 symbol，因此先用 Serializer 做参数校验。
    serializer = CorrelationRequestSerializer(data=request.data)
    
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    symbols = serializer.validated_data['symbols']
    start_date = serializer.validated_data.get('start_date')
    end_date = serializer.validated_data.get('end_date')
    
    try:
        # 收集所有时序数据：
        # data_dict 的结构是 {symbol: pandas.Series}，后面会拼成 DataFrame。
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
                
                # 转换为 pandas Series，日期做索引，数值做内容。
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
        
        # 创建 DataFrame 后，每一列是一个 symbol，每一行是同一天的数据。
        df = pd.DataFrame(data_dict)
        
        # pandas 的 corr() 默认计算皮尔逊相关系数，返回一个方阵。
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
def get_3d_cube_data(request):
    """
    获取3D数据魔方所需的数据
    支持参数：
    - days: 获取最近N天的数据，默认30天
    - symbols: 货币对列表，逗号分隔，默认所有
    """
    try:
        # days 控制最近多少天的数据，symbols 可指定要显示哪些序列。
        days = int(request.GET.get('days', 30))
        symbols_param = request.GET.get('symbols', '')
        
        # 获取数据库中最新的数据日期作为结束日期（而非今天）。
        # 金融数据可能不是每天都有，用数据库最新日期更稳。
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
        
        # 为每个序列收集数据，并补齐到统一日期轴，方便 Three.js/ECharts 画 3D 图。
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
            
            # 按照统一的日期列表填充数据；缺失日期用 0 占位。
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
    # 延迟 import 可以减少普通接口启动时的 AI SDK 加载开销。
    from ..ai_analysis import analyze_financial_data
    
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
    # chat_with_ai 内部负责调用 Claude 并把对话记录写入 ai_chat_logs。
    from ..ai_analysis import chat_with_ai
    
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

