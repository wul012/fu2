"""
数据采集模块 - 从各数据源获取宏观经济、汇率、黄金等数据
"""
import logging
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Dict, List, Optional, Tuple
import pandas as pd
import yfinance as yf
import requests
from django.utils import timezone
from .models import DataSource, Indicator, TimeSeries, TimeSeriesData, ETLRun

logger = logging.getLogger(__name__)


class BaseCollector:
    """数据采集基类"""
    
    def __init__(self, source_name: str):
        self.source_name = source_name
        self.source = None
        self._init_source()
    
    def _init_source(self):
        """初始化或获取数据源"""
        self.source, _ = DataSource.objects.get_or_create(
            name=self.source_name,
            defaults={'source_type': self.get_source_type(), 'is_active': True}
        )
    
    def get_source_type(self) -> str:
        """返回数据源类型"""
        raise NotImplementedError
    
    def collect(self, **kwargs) -> Tuple[int, str]:
        """采集数据，返回 (记录数, 日志信息)"""
        raise NotImplementedError


class YFinanceCollector(BaseCollector):
    """Yahoo Finance 数据采集器 - 汇率、黄金、指数"""
    
    SYMBOLS = {
        'USDCNY=X': {'name': '美元/人民币', 'category': 'fx'},
        'GBPUSD=X': {'name': '英镑/美元', 'category': 'fx'},
        'EURUSD=X': {'name': '欧元/美元', 'category': 'fx'},
        'USDJPY=X': {'name': '美元/日元', 'category': 'fx'},
        'AUDUSD=X': {'name': '澳元/美元', 'category': 'fx'},
        'XAUUSD=X': {'name': '黄金/美元', 'category': 'commodity'},
        'DX-Y.NYB': {'name': '美元指数', 'category': 'index'},
        'GC=F': {'name': '黄金期货', 'category': 'commodity'},
        'CL=F': {'name': '原油期货', 'category': 'commodity'},
    }
    
    def get_source_type(self) -> str:
        return 'yfinance'
    
    def collect(self, symbols: Optional[List[str]] = None, 
                start_date: Optional[str] = None,
                end_date: Optional[str] = None) -> Tuple[int, str]:
        """
        采集数据
        :param symbols: 要采集的符号列表，None表示采集全部
        :param start_date: 开始日期 YYYY-MM-DD
        :param end_date: 结束日期 YYYY-MM-DD
        :return: (记录数, 日志)
        """
        if symbols is None:
            symbols = list(self.SYMBOLS.keys())
        
        if start_date is None:
            start_date = (datetime.now() - timedelta(days=365)).strftime('%Y-%m-%d')
        if end_date is None:
            end_date = datetime.now().strftime('%Y-%m-%d')
        
        total_records = 0
        logs = []
        
        for symbol in symbols:
            try:
                records = self._collect_symbol(symbol, start_date, end_date)
                total_records += records
                logs.append(f"{symbol}: {records} records")
                logger.info(f"Collected {records} records for {symbol}")
            except Exception as e:
                error_msg = f"{symbol}: Error - {str(e)}"
                logs.append(error_msg)
                logger.error(error_msg, exc_info=True)
        
        return total_records, "\n".join(logs)
    
    def _collect_symbol(self, symbol: str, start_date: str, end_date: str) -> int:
        """采集单个符号的数据"""
        # 获取或创建指标
        symbol_info = self.SYMBOLS.get(symbol, {'name': symbol, 'category': 'index'})
        indicator, _ = Indicator.objects.get_or_create(
            code=symbol,
            source=self.source,
            defaults={
                'name': symbol_info['name'],
                'category': symbol_info['category'],
                'frequency': 'daily',
            }
        )
        
        # 获取或创建时间序列
        series, _ = TimeSeries.objects.get_or_create(
            indicator=indicator,
            symbol=symbol,
            defaults={'name': symbol_info['name']}
        )
        
        # 从 yfinance 获取数据
        ticker = yf.Ticker(symbol)
        df = ticker.history(start=start_date, end=end_date, auto_adjust=False)
        
        if df.empty:
            logger.warning(f"No data returned for {symbol}")
            return 0
        
        # 批量插入或更新数据
        records = 0
        for date, row in df.iterrows():
            date_obj = date.date()
            
            # 使用 update_or_create 避免重复
            TimeSeriesData.objects.update_or_create(
                series=series,
                date=date_obj,
                defaults={
                    'value': Decimal(str(row['Close'])),
                    'open_value': Decimal(str(row['Open'])) if pd.notna(row['Open']) else None,
                    'high_value': Decimal(str(row['High'])) if pd.notna(row['High']) else None,
                    'low_value': Decimal(str(row['Low'])) if pd.notna(row['Low']) else None,
                    'close_value': Decimal(str(row['Close'])) if pd.notna(row['Close']) else None,
                    'volume': int(row['Volume']) if pd.notna(row['Volume']) else None,
                }
            )
            records += 1
        
        # 更新时间序列元信息
        series.start_date = df.index.min().date()
        series.end_date = df.index.max().date()
        series.data_count = records
        series.last_updated = timezone.now()
        series.save()
        
        return records


class WorldBankCollector(BaseCollector):
    """世界银行数据采集器 - 宏观经济指标"""
    
    BASE_URL = "https://api.worldbank.org/v2"
    
    INDICATORS = {
        'NY.GDP.MKTP.KD.ZG': {'name': 'GDP增长率', 'category': 'macro', 'freq': 'yearly'},
        'FP.CPI.TOTL.ZG': {'name': 'CPI通胀率', 'category': 'macro', 'freq': 'yearly'},
        'SL.UEM.TOTL.ZS': {'name': '失业率', 'category': 'macro', 'freq': 'yearly'},
        'NY.GDP.MKTP.CD': {'name': 'GDP(当前美元)', 'category': 'macro', 'freq': 'yearly'},
    }
    
    def get_source_type(self) -> str:
        return 'worldbank'
    
    def collect(self, country_code: str = 'USA', 
                indicators: Optional[List[str]] = None,
                start_year: Optional[int] = None,
                end_year: Optional[int] = None) -> Tuple[int, str]:
        """
        采集世界银行数据
        :param country_code: 国家代码，如 USA, CHN
        :param indicators: 指标列表
        :param start_year: 开始年份
        :param end_year: 结束年份
        :return: (记录数, 日志)
        """
        if indicators is None:
            indicators = list(self.INDICATORS.keys())
        
        if start_year is None:
            start_year = datetime.now().year - 10
        if end_year is None:
            end_year = datetime.now().year
        
        total_records = 0
        logs = []
        
        for indicator_code in indicators:
            try:
                records = self._collect_indicator(country_code, indicator_code, start_year, end_year)
                total_records += records
                logs.append(f"{indicator_code}: {records} records")
                logger.info(f"Collected {records} records for {indicator_code}")
            except Exception as e:
                error_msg = f"{indicator_code}: Error - {str(e)}"
                logs.append(error_msg)
                logger.error(error_msg, exc_info=True)
        
        return total_records, "\n".join(logs)
    
    def _collect_indicator(self, country_code: str, indicator_code: str, 
                          start_year: int, end_year: int) -> int:
        """采集单个指标数据"""
        # 构建API URL
        url = f"{self.BASE_URL}/country/{country_code}/indicator/{indicator_code}"
        params = {
            'format': 'json',
            'date': f"{start_year}:{end_year}",
            'per_page': 500,
        }
        
        response = requests.get(url, params=params, timeout=30)
        response.raise_for_status()
        data = response.json()
        
        if len(data) < 2 or not data[1]:
            logger.warning(f"No data returned for {indicator_code}")
            return 0
        
        # 获取或创建指标
        indicator_info = self.INDICATORS.get(indicator_code, {
            'name': indicator_code,
            'category': 'macro',
            'freq': 'yearly'
        })
        
        indicator, _ = Indicator.objects.get_or_create(
            code=indicator_code,
            source=self.source,
            defaults={
                'name': indicator_info['name'],
                'category': indicator_info['category'],
                'frequency': indicator_info['freq'],
            }
        )
        
        # 获取或创建时间序列
        series_symbol = f"{country_code}_{indicator_code}"
        series, _ = TimeSeries.objects.get_or_create(
            indicator=indicator,
            symbol=series_symbol,
            defaults={'name': f"{country_code} - {indicator_info['name']}"}
        )
        
        # 插入数据
        records = 0
        for item in data[1]:
            if item['value'] is None:
                continue
            
            year = int(item['date'])
            date_obj = datetime(year, 12, 31).date()  # 使用年末日期
            
            TimeSeriesData.objects.update_or_create(
                series=series,
                date=date_obj,
                defaults={'value': Decimal(str(item['value']))}
            )
            records += 1
        
        # 更新时间序列元信息
        if records > 0:
            all_dates = TimeSeriesData.objects.filter(series=series).order_by('date')
            series.start_date = all_dates.first().date
            series.end_date = all_dates.last().date
            series.data_count = records
            series.last_updated = timezone.now()
            series.save()
        
        return records


def run_collection_task(source_type: str, parameters: Dict) -> ETLRun:
    """
    运行数据采集任务
    :param source_type: 数据源类型 ('yfinance', 'worldbank')
    :param parameters: 采集参数
    :return: ETLRun 任务记录
    """
    # 创建任务记录
    etl_run = ETLRun.objects.create(
        task_type='collect',
        status='running',
        start_time=timezone.now(),
        parameters=parameters,
    )
    
    try:
        # 根据类型选择采集器
        if source_type == 'yfinance':
            collector = YFinanceCollector('Yahoo Finance')
            records, log = collector.collect(**parameters)
        elif source_type == 'worldbank':
            collector = WorldBankCollector('World Bank')
            records, log = collector.collect(**parameters)
        else:
            raise ValueError(f"Unknown source type: {source_type}")
        
        # 更新任务状态
        etl_run.status = 'success'
        etl_run.records_processed = records
        etl_run.log = log
        etl_run.end_time = timezone.now()
        etl_run.source = collector.source
        etl_run.save()
        
        logger.info(f"Collection task completed: {records} records")
        
    except Exception as e:
        # 记录错误
        etl_run.status = 'failed'
        etl_run.error_message = str(e)
        etl_run.end_time = timezone.now()
        etl_run.save()
        
        logger.error(f"Collection task failed: {str(e)}", exc_info=True)
        raise
    
    return etl_run
