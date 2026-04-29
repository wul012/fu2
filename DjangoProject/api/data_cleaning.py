"""
数据清洗模块 - 处理缺失值、异常值、数据对齐
"""
import pandas as pd
import numpy as np
from django.utils import timezone
from .models import TimeSeries, TimeSeriesData, ETLRun
import logging

logger = logging.getLogger(__name__)


class DataCleaner:
    """数据清洗类"""
    
    def __init__(self, symbol: str):
        """
        初始化清洗器
        :param symbol: 时间序列符号
        """
        self.symbol = symbol
        self.series = None
        self.df = None
        
    def load_data(self) -> pd.DataFrame:
        """加载数据到 DataFrame"""
        try:
            # 从数据库取出指定 symbol 的时间序列，并转成 pandas DataFrame 便于分析。
            self.series = TimeSeries.objects.get(symbol=self.symbol)
            data_points = TimeSeriesData.objects.filter(
                series=self.series
            ).order_by('date').values('date', 'value', 'open_value', 'close_value', 
                                     'high_value', 'low_value', 'volume')
            
            self.df = pd.DataFrame(list(data_points))
            if not self.df.empty:
                self.df['date'] = pd.to_datetime(self.df['date'])
                self.df.set_index('date', inplace=True)
                
                # Decimal/数据库字段不方便直接做 numpy/pandas 计算，统一转成 float。
                for col in ['value', 'open_value', 'close_value', 'high_value', 'low_value']:
                    if col in self.df.columns:
                        self.df[col] = pd.to_numeric(self.df[col], errors='coerce')
                
                if 'volume' in self.df.columns:
                    self.df['volume'] = pd.to_numeric(self.df['volume'], errors='coerce').fillna(0)
            
            logger.info(f"Loaded {len(self.df)} records for {self.symbol}")
            return self.df
            
        except TimeSeries.DoesNotExist:
            logger.error(f"Time series {self.symbol} not found")
            return pd.DataFrame()
    
    def handle_missing_values(self, method='ffill'):
        """
        处理缺失值
        :param method: 填充方法 ('ffill', 'bfill', 'interpolate', 'drop')
        """
        if self.df is None or self.df.empty:
            return self.df
        
        initial_rows = len(self.df)
        missing_before = self.df.isnull().sum().sum()
        
        # 金融时间序列常用前向填充，因为缺失日期通常可以沿用上一期可见值。
        if method == 'ffill':
            # 向前填充
            self.df = self.df.ffill()
        elif method == 'bfill':
            # 向后填充
            self.df = self.df.bfill()
        elif method == 'interpolate':
            # 线性插值
            numeric_cols = self.df.select_dtypes(include=[np.number]).columns
            self.df[numeric_cols] = self.df[numeric_cols].interpolate(method='linear')
        elif method == 'drop':
            # 删除缺失行
            self.df.dropna(inplace=True)
        
        missing_after = self.df.isnull().sum().sum()
        rows_after = len(self.df)
        
        logger.info(f"Missing values: {missing_before} -> {missing_after}, "
                   f"Rows: {initial_rows} -> {rows_after}")
        
        return self.df
    
    def detect_outliers(self, column='value', method='iqr', threshold=3):
        """
        检测异常值
        :param column: 要检测的列
        :param method: 检测方法 ('iqr', 'zscore')
        :param threshold: 阈值
        :return: 异常值的索引
        """
        if self.df is None or self.df.empty or column not in self.df.columns:
            return pd.Index([])
        
        data = self.df[column].dropna()
        
        if method == 'iqr':
            Q1 = data.quantile(0.25)
            Q3 = data.quantile(0.75)
            IQR = Q3 - Q1
            lower_bound = Q1 - threshold * IQR
            upper_bound = Q3 + threshold * IQR
            outliers = (data < lower_bound) | (data > upper_bound)
        elif method == 'zscore':
            z_scores = np.abs((data - data.mean()) / data.std())
            outliers = z_scores > threshold
        else:
            outliers = pd.Series(False, index=data.index)
        
        outlier_count = outliers.sum()
        logger.info(f"Detected {outlier_count} outliers in {column} using {method}")
        
        return data[outliers].index
    
    def remove_outliers(self, column='value', method='iqr', threshold=3):
        """移除异常值"""
        outlier_indices = self.detect_outliers(column, method, threshold)
        initial_rows = len(self.df)
        self.df = self.df.drop(outlier_indices)
        removed_rows = initial_rows - len(self.df)
        
        logger.info(f"Removed {removed_rows} outlier rows")
        return self.df
    
    def clip_outliers(self, column='value', method='iqr', threshold=3):
        """裁剪异常值（替换为边界值）"""
        if column not in self.df.columns:
            return self.df
        
        data = self.df[column].dropna()
        
        if method == 'iqr':
            Q1 = data.quantile(0.25)
            Q3 = data.quantile(0.75)
            IQR = Q3 - Q1
            lower_bound = Q1 - threshold * IQR
            upper_bound = Q3 + threshold * IQR
        elif method == 'zscore':
            mean = data.mean()
            std = data.std()
            lower_bound = mean - threshold * std
            upper_bound = mean + threshold * std
        else:
            return self.df
        
        clipped_values = self.df[column].clip(lower=lower_bound, upper=upper_bound)
        clipped_count = (self.df[column] != clipped_values).sum()
        self.df[column] = clipped_values
        
        logger.info(f"Clipped {clipped_count} outliers in {column}")
        return self.df
    
    def resample_data(self, freq='D', agg_method='last'):
        """
        重采样数据到指定频率
        :param freq: 频率 ('D'=日, 'W'=周, 'M'=月)
        :param agg_method: 聚合方法 ('last', 'mean', 'sum')
        """
        if self.df is None or self.df.empty:
            return self.df
        
        agg_dict = {}
        for col in self.df.columns:
            if col == 'volume':
                agg_dict[col] = 'sum'
            elif agg_method == 'last':
                agg_dict[col] = 'last'
            elif agg_method == 'mean':
                agg_dict[col] = 'mean'
            elif agg_method == 'sum':
                agg_dict[col] = 'sum'
        
        self.df = self.df.resample(freq).agg(agg_dict).dropna()
        logger.info(f"Resampled to {freq}, resulting in {len(self.df)} rows")
        
        return self.df
    
    def normalize_data(self, columns=None, method='minmax'):
        """
        归一化数据
        :param columns: 要归一化的列，None表示所有数值列
        :param method: 归一化方法 ('minmax', 'zscore')
        """
        if self.df is None or self.df.empty:
            return self.df
        
        if columns is None:
            columns = self.df.select_dtypes(include=[np.number]).columns.tolist()
        
        for col in columns:
            if col not in self.df.columns:
                continue
            
            if method == 'minmax':
                min_val = self.df[col].min()
                max_val = self.df[col].max()
                if max_val > min_val:
                    self.df[f'{col}_normalized'] = (self.df[col] - min_val) / (max_val - min_val)
            elif method == 'zscore':
                mean_val = self.df[col].mean()
                std_val = self.df[col].std()
                if std_val > 0:
                    self.df[f'{col}_normalized'] = (self.df[col] - mean_val) / std_val
        
        logger.info(f"Normalized {len(columns)} columns using {method}")
        return self.df
    
    def get_cleaned_data(self):
        """获取清洗后的数据"""
        return self.df
    
    def save_cleaned_data(self):
        """保存清洗后的数据（可选）"""
        # 这里可以实现保存到数据库的逻辑
        pass


def align_multiple_series(symbols: list, start_date=None, end_date=None) -> pd.DataFrame:
    """
    对齐多个时间序列到相同的日期索引
    :param symbols: 符号列表
    :param start_date: 开始日期
    :param end_date: 结束日期
    :return: 对齐后的 DataFrame
    """
    # 返回结果的形状大致是：
    # date index | USDCNY=X | DX-Y.NYB | GC=F | ...
    dfs = []
    
    for symbol in symbols:
        cleaner = DataCleaner(symbol)
        df = cleaner.load_data()
        
        if not df.empty:
            # 只保留 value 列并重命名
            if 'value' in df.columns:
                df = df[['value']].rename(columns={'value': symbol})
                dfs.append(df)
    
    if not dfs:
        return pd.DataFrame()
    
    # 合并所有数据框 - 使用 outer join 保留更多日期，再通过填充补齐缺失。
    aligned_df = pd.concat(dfs, axis=1, join='outer')
    
    # 日期过滤
    if start_date:
        aligned_df = aligned_df[aligned_df.index >= pd.to_datetime(start_date)]
    if end_date:
        aligned_df = aligned_df[aligned_df.index <= pd.to_datetime(end_date)]
    
    # 前向填充 + 后向填充可以处理不同序列起止日期不完全一致的问题。
    aligned_df = aligned_df.ffill()
    # 后向填充剩余缺失值
    aligned_df = aligned_df.bfill()
    # 删除仍然有缺失值的行
    aligned_df.dropna(inplace=True)
    
    logger.info(f"Aligned {len(symbols)} series with {len(aligned_df)} common dates")
    
    return aligned_df


def run_cleaning_pipeline(symbol: str, config: dict) -> dict:
    """
    运行完整的数据清洗流水线
    :param symbol: 时间序列符号
    :param config: 清洗配置
    :return: 清洗结果
    """
    cleaner = DataCleaner(symbol)
    
    # 加载数据
    df = cleaner.load_data()
    if df.empty:
        return {'status': 'failed', 'message': 'No data found'}
    
    initial_rows = len(df)
    
    # 处理缺失值
    if config.get('handle_missing', True):
        method = config.get('missing_method', 'ffill')
        cleaner.handle_missing_values(method=method)
    
    # 处理异常值
    if config.get('handle_outliers', False):
        outlier_method = config.get('outlier_method', 'clip')
        if outlier_method == 'remove':
            cleaner.remove_outliers()
        elif outlier_method == 'clip':
            cleaner.clip_outliers()
    
    # 重采样
    if config.get('resample', False):
        freq = config.get('resample_freq', 'D')
        cleaner.resample_data(freq=freq)
    
    # 归一化
    if config.get('normalize', False):
        method = config.get('normalize_method', 'minmax')
        cleaner.normalize_data(method=method)
    
    final_df = cleaner.get_cleaned_data()
    final_rows = len(final_df)
    
    result = {
        'status': 'success',
        'symbol': symbol,
        'initial_rows': initial_rows,
        'final_rows': final_rows,
        'rows_removed': initial_rows - final_rows,
        'columns': list(final_df.columns),
        'date_range': {
            'start': final_df.index.min().strftime('%Y-%m-%d') if not final_df.empty else None,
            'end': final_df.index.max().strftime('%Y-%m-%d') if not final_df.empty else None
        }
    }
    
    logger.info(f"Cleaning pipeline completed for {symbol}: {initial_rows} -> {final_rows} rows")
    
    return result


def get_clean_data(symbol: str, days: int = 180) -> pd.DataFrame:
    """
    获取单个符号的历史数据用于回测
    
    Args:
        symbol: 交易符号
        days: 获取天数
    
    Returns:
        包含 Close 列的 DataFrame
    """
    from datetime import datetime, timedelta
    
    # 回测优先使用本地数据库数据；本地没有时再尝试在线拉取，增强演示可用性。
    cleaner = DataCleaner(symbol)
    df = cleaner.load_data()
    
    if df.empty:
        logger.warning(f"No data for {symbol}, trying yfinance...")
        # 尝试从 yfinance 在线获取
        try:
            import yfinance as yf
            end_date = datetime.now()
            start_date = end_date - timedelta(days=days + 30)  # 多获取一些数据
            
            # 使用 yf.download 更稳定，支持长期数据
            df = yf.download(
                symbol, 
                start=start_date.strftime('%Y-%m-%d'), 
                end=end_date.strftime('%Y-%m-%d'),
                progress=False
            )
            
            if not df.empty:
                # 处理 MultiIndex 列（新版 yfinance 格式）
                if isinstance(df.columns, pd.MultiIndex):
                    df.columns = df.columns.get_level_values(0)
                logger.info(f"Fetched {len(df)} rows from yfinance for {symbol}")
                return df
        except Exception as e:
            logger.error(f"Failed to fetch from yfinance: {e}")
            return pd.DataFrame()
    
    # 转换 value 列为 Close
    if 'value' in df.columns:
        df['Close'] = df['value']
    
    # 限制天数
    if len(df) > days:
        df = df.tail(days)
    
    return df
