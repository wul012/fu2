# -*- coding: utf-8 -*-
"""
导出视图：数据导出、PDF报告生成
"""
import os
import json as _json
from datetime import datetime

import pandas as pd
from django.http import FileResponse
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from ..models import TimeSeries, TimeSeriesData, Export
from ..serializers import ExportSerializer
from ..report_generator import generate_timeseries_report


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
    # 前端通过 POST JSON 传入导出参数，symbol 是唯一必填项。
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
        # 查询数据：先找到 TimeSeries，再查它下面的 TimeSeriesData。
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

        # 转 DataFrame 后再导出，pandas 对 CSV/XLSX/JSON 都有成熟支持。
        df = pd.DataFrame(rows)
        df['date'] = pd.to_datetime(df['date']).dt.strftime('%Y-%m-%d')
        if include_metadata:
            df.insert(0, 'symbol', series.symbol)
            df.insert(1, 'name', series.name)
            df.insert(2, 'category', series.indicator.category)

        # 输出目录统一放在 exports/，下载和删除接口也只允许操作这个目录。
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
            with open(file_path, 'w', encoding='utf-8') as f:
                _json.dump(payload, f, ensure_ascii=False, default=str)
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

        # 记录导出任务，前端“导出列表”就是读 Export 表。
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
    # 这里手动分页，而不是使用 DRF ViewSet，便于返回前端想要的字段结构。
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
        # 安全保护：只允许下载 exports/ 下的文件，防止用户构造路径读其他文件。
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
        # 删除文件也同样限制在 exports/ 目录内。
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

        # 生成 PDF 的排版细节放在 report_generator.py，视图层只准备数据和路径。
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

