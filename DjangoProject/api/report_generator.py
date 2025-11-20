"""
PDF报告生成器
用于生成包含数据分析、图表和摘要的PDF报告
"""
import os
import io
from datetime import datetime
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak, Image
from reportlab.platypus import KeepTogether
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
import matplotlib
matplotlib.use('Agg')  # 使用非交互式后端
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import pandas as pd
import numpy as np
from io import BytesIO

# 注册中文字体
try:
    # 尝试注册 SimSun (宋体) - Windows 系统自带
    pdfmetrics.registerFont(UnicodeCIDFont('STSong-Light'))
    CHINESE_FONT = 'STSong-Light'
except:
    try:
        # 备选方案：使用 Noto Sans CJK
        pdfmetrics.registerFont(UnicodeCIDFont('HeiseiMin-W3'))
        CHINESE_FONT = 'HeiseiMin-W3'
    except:
        # 最终方案：使用 reportlab 内置的支持
        CHINESE_FONT = 'Helvetica'


class ReportGenerator:
    """PDF报告生成器"""
    
    def __init__(self, title="数据分析报告", author="FinLab"):
        self.title = title
        self.author = author
        self.story = []
        self.styles = getSampleStyleSheet()
        self._setup_custom_styles()
    
    def _setup_custom_styles(self):
        """设置自定义样式"""
        # 标题样式
        self.styles.add(ParagraphStyle(
            name='CustomTitle',
            parent=self.styles['Heading1'],
            fontSize=24,
            textColor=colors.HexColor('#1e293b'),
            spaceAfter=30,
            alignment=TA_CENTER,
            fontName=CHINESE_FONT
        ))
        
        # 副标题样式
        self.styles.add(ParagraphStyle(
            name='CustomHeading2',
            parent=self.styles['Heading2'],
            fontSize=16,
            textColor=colors.HexColor('#334155'),
            spaceAfter=12,
            spaceBefore=20,
            fontName=CHINESE_FONT
        ))
        
        # 正文样式
        self.styles.add(ParagraphStyle(
            name='CustomBody',
            parent=self.styles['BodyText'],
            fontSize=11,
            textColor=colors.HexColor('#475569'),
            spaceAfter=12,
            leading=16,
            fontName=CHINESE_FONT
        ))
        
        # 小标题样式
        self.styles.add(ParagraphStyle(
            name='CustomHeading3',
            parent=self.styles['Heading3'],
            fontSize=14,
            textColor=colors.HexColor('#475569'),
            spaceAfter=10,
            spaceBefore=15,
            fontName=CHINESE_FONT
        ))
    
    def add_title_page(self, report_info):
        """添加标题页"""
        # 报告标题
        title = Paragraph(self.title, self.styles['CustomTitle'])
        self.story.append(title)
        self.story.append(Spacer(1, 0.3*inch))
        
        # 报告信息表格
        info_data = [
            ['生成时间', report_info.get('generated_at', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))],
            ['数据符号', report_info.get('symbol', 'N/A')],
            ['数据名称', report_info.get('name', 'N/A')],
            ['数据类别', report_info.get('category', 'N/A')],
            ['数据范围', f"{report_info.get('start_date', 'N/A')} 至 {report_info.get('end_date', 'N/A')}"],
            ['记录总数', str(report_info.get('total_records', 0))],
        ]
        
        info_table = Table(info_data, colWidths=[2*inch, 4*inch])
        info_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f1f5f9')),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#1e293b')),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), CHINESE_FONT),
            ('FONTNAME', (0, 0), (-1, -1), CHINESE_FONT),
            ('FONTSIZE', (0, 0), (-1, -1), 11),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
            ('TOPPADDING', (0, 0), (-1, -1), 12),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#e2e8f0'))
        ]))
        
        self.story.append(Spacer(1, 0.5*inch))
        self.story.append(info_table)
        self.story.append(PageBreak())
    
    def add_section_title(self, title):
        """添加章节标题"""
        self.story.append(Paragraph(title, self.styles['CustomHeading2']))
    
    def add_subsection_title(self, title):
        """添加小节标题"""
        self.story.append(Paragraph(title, self.styles['CustomHeading3']))
    
    def add_paragraph(self, text):
        """添加段落"""
        self.story.append(Paragraph(text, self.styles['CustomBody']))
    
    def add_statistics_summary(self, stats_data):
        """添加统计摘要表格"""
        self.add_section_title("数据统计摘要")
        
        # 准备表格数据
        table_data = [
            ['统计指标', '数值'],
            ['记录总数', f"{stats_data.get('count', 0):,}"],
            ['平均值', f"{stats_data.get('mean', 0):.4f}"],
            ['标准差', f"{stats_data.get('std', 0):.4f}"],
            ['最小值', f"{stats_data.get('min', 0):.4f}"],
            ['25% 分位数', f"{stats_data.get('25%', 0):.4f}"],
            ['中位数', f"{stats_data.get('50%', 0):.4f}"],
            ['75% 分位数', f"{stats_data.get('75%', 0):.4f}"],
            ['最大值', f"{stats_data.get('max', 0):.4f}"],
        ]
        
        stats_table = Table(table_data, colWidths=[3*inch, 2.5*inch])
        stats_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#667eea')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('ALIGN', (1, 1), (1, -1), 'RIGHT'),
            ('FONTNAME', (0, 0), (-1, -1), CHINESE_FONT),
            ('FONTSIZE', (0, 0), (-1, 0), 12),
            ('FONTSIZE', (0, 1), (-1, -1), 11),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
            ('TOPPADDING', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#e2e8f0')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8fafc')])
        ]))
        
        self.story.append(stats_table)
        self.story.append(Spacer(1, 0.3*inch))
    
    def add_chart_from_dataframe(self, df, symbol, chart_type='line'):
        """从DataFrame生成图表并添加到报告"""
        self.add_section_title("数据趋势图表")
        
        # 设置中文字体
        plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS']
        plt.rcParams['axes.unicode_minus'] = False  # 解决负号显示问题
        
        # 创建图表
        fig, ax = plt.subplots(figsize=(10, 5))
        
        if chart_type == 'line':
            ax.plot(df['date'], df['value'], linewidth=2, color='#667eea', label=symbol)
            ax.fill_between(df['date'], df['value'], alpha=0.3, color='#667eea')
        
        ax.set_xlabel('日期', fontsize=12, fontweight='bold')
        ax.set_ylabel('数值', fontsize=12, fontweight='bold')
        ax.set_title(f'{symbol} 数据趋势', fontsize=14, fontweight='bold', pad=20)
        ax.grid(True, alpha=0.3, linestyle='--')
        ax.legend(loc='best', fontsize=10)
        
        # 格式化x轴日期
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d'))
        plt.xticks(rotation=45, ha='right')
        
        # 调整布局
        plt.tight_layout()
        
        # 将图表转换为图像
        img_buffer = BytesIO()
        plt.savefig(img_buffer, format='png', dpi=150, bbox_inches='tight')
        img_buffer.seek(0)
        plt.close(fig)
        
        # 添加到报告
        img = Image(img_buffer, width=6.5*inch, height=3.25*inch)
        self.story.append(img)
        self.story.append(Spacer(1, 0.3*inch))
    
    def add_correlation_analysis(self, corr_matrix, symbols):
        """添加相关性分析"""
        self.add_section_title("相关性分析")
        
        # 相关性矩阵表格
        table_data = [[''] + symbols]
        for i, symbol in enumerate(symbols):
            row = [symbol]
            for j in range(len(symbols)):
                row.append(f"{corr_matrix[i][j]:.3f}")
            table_data.append(row)
        
        corr_table = Table(table_data)
        corr_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#667eea')),
            ('BACKGROUND', (0, 1), (0, -1), colors.HexColor('#667eea')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('TEXTCOLOR', (0, 1), (0, -1), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, -1), CHINESE_FONT),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#e2e8f0'))
        ]))
        
        self.story.append(corr_table)
        self.story.append(Spacer(1, 0.3*inch))
    
    def add_data_quality_report(self, quality_data):
        """添加数据质量报告"""
        self.add_section_title("数据质量报告")
        
        quality_info = [
            f"缺失值数量: {quality_data.get('missing_count', 0)}",
            f"缺失率: {quality_data.get('missing_rate', 0):.2%}",
            f"重复记录: {quality_data.get('duplicates', 0)}",
            f"数据完整性: {quality_data.get('completeness', 100):.2%}",
        ]
        
        for info in quality_info:
            self.add_paragraph(f"• {info}")
        
        self.story.append(Spacer(1, 0.2*inch))
    
    def add_recent_data_table(self, df, n=10):
        """添加最近数据表格"""
        self.add_section_title(f"最近 {n} 条数据记录")
        
        # 准备表格数据
        recent_data = df.tail(n).copy()
        recent_data['date'] = pd.to_datetime(recent_data['date']).dt.strftime('%Y-%m-%d')
        
        table_data = [list(recent_data.columns)]
        for _, row in recent_data.iterrows():
            table_data.append([
                str(row['date']),
                f"{row.get('value', 0):.4f}",
                f"{row.get('open_value', 0):.4f}" if pd.notna(row.get('open_value')) else '-',
                f"{row.get('high_value', 0):.4f}" if pd.notna(row.get('high_value')) else '-',
                f"{row.get('low_value', 0):.4f}" if pd.notna(row.get('low_value')) else '-',
                f"{row.get('close_value', 0):.4f}" if pd.notna(row.get('close_value')) else '-',
            ])
        
        data_table = Table(table_data, colWidths=[1.2*inch, 1*inch, 1*inch, 1*inch, 1*inch, 1*inch])
        data_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#667eea')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, -1), CHINESE_FONT),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('FONTSIZE', (0, 1), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#e2e8f0')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8fafc')])
        ]))
        
        self.story.append(data_table)
        self.story.append(Spacer(1, 0.3*inch))
    
    def add_conclusion(self, insights):
        """添加结论和洞察"""
        self.add_section_title("分析结论")
        
        for insight in insights:
            self.add_paragraph(f"• {insight}")
        
        self.story.append(Spacer(1, 0.2*inch))
    
    def generate(self, output_path):
        """生成PDF文件"""
        # 创建PDF文档
        doc = SimpleDocTemplate(
            output_path,
            pagesize=A4,
            rightMargin=0.75*inch,
            leftMargin=0.75*inch,
            topMargin=0.75*inch,
            bottomMargin=0.75*inch,
            title=self.title,
            author=self.author
        )
        
        # 构建PDF
        doc.build(self.story)
        
        return output_path


def generate_timeseries_report(df, series_info, output_path):
    """
    生成时序数据分析报告
    
    参数:
        df: DataFrame 包含时序数据
        series_info: dict 时间序列信息
        output_path: str 输出文件路径
    """
    # 创建报告生成器
    report = ReportGenerator(
        title=f"{series_info.get('name', 'N/A')} 数据分析报告",
        author="FinLab System"
    )
    
    # 转换数值列为float类型（从Decimal转换）
    numeric_cols = ['value', 'open_value', 'high_value', 'low_value', 'close_value', 'volume']
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')
    
    # 智能选择数据列：优先使用close_value，如果为空则使用value
    print(f"[DEBUG] DataFrame列: {df.columns.tolist()}")
    print(f"[DEBUG] close_value样本: {df['close_value'].head() if 'close_value' in df.columns else 'N/A'}")
    print(f"[DEBUG] value样本: {df['value'].head() if 'value' in df.columns else 'N/A'}")
    
    if 'close_value' in df.columns and df['close_value'].notna().any() and (df['close_value'] != 0).any():
        value_col = 'close_value'
    elif 'value' in df.columns and df['value'].notna().any() and (df['value'] != 0).any():
        value_col = 'value'
    else:
        # 如果都没有，尝试其他可能的列
        for col in ['high_value', 'low_value', 'open_value']:
            if col in df.columns and df[col].notna().any():
                value_col = col
                break
        else:
            value_col = 'value'  # 默认
    
    print(f"[DEBUG] 选择的数据列: {value_col}")
    print(f"[DEBUG] 该列统计: {df[value_col].describe()}")
    
    # 1. 添加标题页
    report_info = {
        'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'symbol': series_info.get('symbol', 'N/A'),
        'name': series_info.get('name', 'N/A'),
        'category': series_info.get('category', 'N/A'),
        'start_date': df['date'].min() if len(df) > 0 else 'N/A',
        'end_date': df['date'].max() if len(df) > 0 else 'N/A',
        'total_records': len(df),
    }
    report.add_title_page(report_info)
    
    # 2. 添加统计摘要（使用智能选择的列）
    stats = df[value_col].describe().to_dict()
    print(f"[DEBUG] 统计结果: {stats}")
    report.add_statistics_summary(stats)
    
    # 3. 添加数据趋势图表
    if len(df) > 0:
        df['date'] = pd.to_datetime(df['date'])
        # 为图表添加统一的value列（使用智能选择的列）
        df['value'] = df[value_col]
        report.add_chart_from_dataframe(df, series_info.get('symbol', 'N/A'))
    
    # 4. 添加数据质量报告（使用智能选择的列）
    quality_data = {
        'missing_count': df[value_col].isna().sum(),
        'missing_rate': df[value_col].isna().sum() / len(df) if len(df) > 0 else 0,
        'duplicates': df.duplicated(subset=['date']).sum(),
        'completeness': (1 - df[value_col].isna().sum() / len(df)) if len(df) > 0 else 1
    }
    report.add_data_quality_report(quality_data)
    
    # 5. 添加最近数据表格
    if len(df) > 0:
        report.add_recent_data_table(df, n=min(10, len(df)))
    
    # 6. 添加分析结论
    insights = [
        f"数据周期覆盖 {report_info['start_date']} 至 {report_info['end_date']}，共 {report_info['total_records']} 条记录。",
        f"数值范围从 {stats.get('min', 0):.4f} 至 {stats.get('max', 0):.4f}，平均值为 {stats.get('mean', 0):.4f}。",
        f"数据质量良好，完整性达到 {quality_data['completeness']:.1%}。",
    ]
    
    # 根据标准差判断波动性
    if stats.get('std', 0) > stats.get('mean', 0) * 0.1:
        insights.append(f"数据波动较大，标准差为 {stats.get('std', 0):.4f}，建议关注风险管理。")
    else:
        insights.append(f"数据相对稳定，标准差为 {stats.get('std', 0):.4f}。")
    
    report.add_conclusion(insights)
    
    # 7. 生成PDF
    return report.generate(output_path)
