"""
特征工程模块 - 生成机器学习特征
"""
import pandas as pd
import numpy as np
import logging

logger = logging.getLogger(__name__)


class FeatureEngineer:
    """特征工程类"""
    
    def __init__(self, df: pd.DataFrame):
        """
        初始化特征工程器
        :param df: 输入的 DataFrame（索引为日期）
        """
        self.df = df.copy()
        self.feature_df = df.copy()
    
    def add_lag_features(self, columns=None, lags=[1, 2, 3, 5, 7]):
        """
        添加滞后特征
        :param columns: 要添加滞后的列，None表示所有数值列
        :param lags: 滞后期数列表
        """
        # 滞后特征示例：今天预测时，可以使用昨天/前 5 天的价格作为输入。
        if columns is None:
            columns = self.df.select_dtypes(include=[np.number]).columns.tolist()
        
        for col in columns:
            if col not in self.df.columns:
                continue
            
            for lag in lags:
                self.feature_df[f'{col}_lag{lag}'] = self.df[col].shift(lag)
        
        logger.info(f"Added lag features for {len(columns)} columns with lags {lags}")
        return self.feature_df
    
    def add_rolling_features(self, columns=None, windows=[5, 10, 20], features=['mean', 'std']):
        """
        添加滚动窗口特征
        :param columns: 要计算的列
        :param windows: 窗口大小列表
        :param features: 要计算的特征 ('mean', 'std', 'min', 'max', 'median')
        """
        # 滚动窗口特征示例：过去 5 天均值、过去 20 天波动率。
        if columns is None:
            columns = self.df.select_dtypes(include=[np.number]).columns.tolist()
        
        for col in columns:
            if col not in self.df.columns:
                continue
            
            for window in windows:
                if 'mean' in features:
                    self.feature_df[f'{col}_ma{window}'] = self.df[col].rolling(window=window).mean()
                if 'std' in features:
                    self.feature_df[f'{col}_std{window}'] = self.df[col].rolling(window=window).std()
                if 'min' in features:
                    self.feature_df[f'{col}_min{window}'] = self.df[col].rolling(window=window).min()
                if 'max' in features:
                    self.feature_df[f'{col}_max{window}'] = self.df[col].rolling(window=window).max()
                if 'median' in features:
                    self.feature_df[f'{col}_median{window}'] = self.df[col].rolling(window=window).median()
        
        logger.info(f"Added rolling features for {len(columns)} columns with windows {windows}")
        return self.feature_df
    
    def add_diff_features(self, columns=None, periods=[1, 7]):
        """
        添加差分特征（变化量）
        :param columns: 要差分的列
        :param periods: 差分周期列表
        """
        if columns is None:
            columns = self.df.select_dtypes(include=[np.number]).columns.tolist()
        
        for col in columns:
            if col not in self.df.columns:
                continue
            
            for period in periods:
                self.feature_df[f'{col}_diff{period}'] = self.df[col].diff(periods=period)
        
        logger.info(f"Added diff features for {len(columns)} columns with periods {periods}")
        return self.feature_df
    
    def add_pct_change_features(self, columns=None, periods=[1, 5, 10]):
        """
        添加百分比变化特征
        :param columns: 要计算的列
        :param periods: 变化周期列表
        """
        # 百分比变化比原始价格更适合表达“涨跌幅”和动量。
        if columns is None:
            columns = self.df.select_dtypes(include=[np.number]).columns.tolist()
        
        for col in columns:
            if col not in self.df.columns:
                continue
            
            for period in periods:
                self.feature_df[f'{col}_pct{period}'] = self.df[col].pct_change(periods=period)
        
        logger.info(f"Added pct_change features for {len(columns)} columns with periods {periods}")
        return self.feature_df
    
    def add_technical_indicators(self, price_col='value'):
        """
        添加技术指标
        :param price_col: 价格列名
        """
        # 技术指标只对价格类列有意义；列不存在时直接跳过，避免训练中断。
        if price_col not in self.df.columns:
            return self.feature_df
        
        prices = self.df[price_col]
        
        # RSI (Relative Strength Index)
        self._add_rsi(prices, price_col)
        
        # MACD (Moving Average Convergence Divergence)
        self._add_macd(prices, price_col)
        
        # Bollinger Bands
        self._add_bollinger_bands(prices, price_col)
        
        # 动量指标
        self._add_momentum(prices, price_col)
        
        logger.info(f"Added technical indicators for {price_col}")
        return self.feature_df
    
    def _add_rsi(self, prices: pd.Series, col_name: str, period=14):
        """计算 RSI 指标"""
        delta = prices.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        self.feature_df[f'{col_name}_rsi{period}'] = rsi
    
    def _add_macd(self, prices: pd.Series, col_name: str, fast=12, slow=26, signal=9):
        """计算 MACD 指标"""
        ema_fast = prices.ewm(span=fast, adjust=False).mean()
        ema_slow = prices.ewm(span=slow, adjust=False).mean()
        macd = ema_fast - ema_slow
        signal_line = macd.ewm(span=signal, adjust=False).mean()
        
        self.feature_df[f'{col_name}_macd'] = macd
        self.feature_df[f'{col_name}_macd_signal'] = signal_line
        self.feature_df[f'{col_name}_macd_hist'] = macd - signal_line
    
    def _add_bollinger_bands(self, prices: pd.Series, col_name: str, window=20, num_std=2):
        """计算布林带"""
        rolling_mean = prices.rolling(window=window).mean()
        rolling_std = prices.rolling(window=window).std()
        
        self.feature_df[f'{col_name}_bb_middle'] = rolling_mean
        self.feature_df[f'{col_name}_bb_upper'] = rolling_mean + (rolling_std * num_std)
        self.feature_df[f'{col_name}_bb_lower'] = rolling_mean - (rolling_std * num_std)
        self.feature_df[f'{col_name}_bb_width'] = (self.feature_df[f'{col_name}_bb_upper'] - 
                                                   self.feature_df[f'{col_name}_bb_lower'])
    
    def _add_momentum(self, prices: pd.Series, col_name: str, period=10):
        """计算动量指标"""
        self.feature_df[f'{col_name}_momentum{period}'] = prices.diff(periods=period)
    
    def add_date_features(self):
        """添加日期相关特征"""
        if not isinstance(self.feature_df.index, pd.DatetimeIndex):
            logger.warning("Index is not DatetimeIndex, skipping date features")
            return self.feature_df
        
        self.feature_df['day_of_week'] = self.feature_df.index.dayofweek
        self.feature_df['day_of_month'] = self.feature_df.index.day
        self.feature_df['month'] = self.feature_df.index.month
        self.feature_df['quarter'] = self.feature_df.index.quarter
        self.feature_df['year'] = self.feature_df.index.year
        
        # 周期特征（使用 sin/cos 编码）
        self.feature_df['day_of_week_sin'] = np.sin(2 * np.pi * self.feature_df['day_of_week'] / 7)
        self.feature_df['day_of_week_cos'] = np.cos(2 * np.pi * self.feature_df['day_of_week'] / 7)
        self.feature_df['month_sin'] = np.sin(2 * np.pi * self.feature_df['month'] / 12)
        self.feature_df['month_cos'] = np.cos(2 * np.pi * self.feature_df['month'] / 12)
        
        logger.info("Added date features")
        return self.feature_df
    
    def add_interaction_features(self, col_pairs=None):
        """
        添加交互特征（两列相乘、相除）
        :param col_pairs: 列对列表，如 [('col1', 'col2'), ...]
        """
        if col_pairs is None:
            # 自动选择前几个数值列
            numeric_cols = self.df.select_dtypes(include=[np.number]).columns.tolist()[:3]
            col_pairs = [(numeric_cols[i], numeric_cols[j]) 
                        for i in range(len(numeric_cols)) 
                        for j in range(i+1, len(numeric_cols))]
        
        for col1, col2 in col_pairs:
            if col1 in self.df.columns and col2 in self.df.columns:
                # 乘积
                self.feature_df[f'{col1}_x_{col2}'] = self.df[col1] * self.df[col2]
                # 比率
                self.feature_df[f'{col1}_div_{col2}'] = self.df[col1] / (self.df[col2] + 1e-8)
        
        logger.info(f"Added interaction features for {len(col_pairs)} column pairs")
        return self.feature_df
    
    def get_features(self, drop_na=True):
        """
        获取生成的特征
        :param drop_na: 是否删除包含缺失值的行
        """
        if drop_na:
            return self.feature_df.dropna()
        return self.feature_df
    
    def get_feature_names(self):
        """获取所有特征名称"""
        return self.feature_df.columns.tolist()


def create_target_variable(df: pd.DataFrame, target_col: str, horizon=1, target_type='continuous'):
    """
    创建目标变量
    :param df: 数据框
    :param target_col: 目标列名
    :param horizon: 预测时间跨度
    :param target_type: 目标类型 ('continuous', 'direction', 'binary')
    :return: 包含目标变量的 DataFrame
    """
    # target 是模型要学习的答案；horizon 表示预测未来几天/几期。
    result_df = df.copy()
    
    if target_type == 'continuous':
        # 连续值预测（如价格）
        # shift(-horizon) 会把未来值挪到当前行，作为当前特征对应的标签。
        result_df['target'] = df[target_col].shift(-horizon)
    
    elif target_type == 'direction':
        # 方向预测（上涨/下跌/持平）
        future_price = df[target_col].shift(-horizon)
        current_price = df[target_col]
        pct_change = (future_price - current_price) / current_price
        
        # 分类：上涨(1), 下跌(-1), 持平(0)
        result_df['target'] = pd.cut(
            pct_change, 
            bins=[-np.inf, -0.001, 0.001, np.inf],
            labels=[-1, 0, 1]
        ).astype(float)
    
    elif target_type == 'binary':
        # 二分类（上涨/下跌）
        future_price = df[target_col].shift(-horizon)
        current_price = df[target_col]
        result_df['target'] = (future_price > current_price).astype(int)
    
    logger.info(f"Created target variable with type '{target_type}' and horizon {horizon}")
    
    return result_df


def build_feature_set(symbols: list, target_symbol: str, config: dict) -> pd.DataFrame:
    """
    构建完整的特征集
    :param symbols: 所有符号列表（包括目标符号）
    :param target_symbol: 目标预测符号
    :param config: 特征配置
    :return: 特征数据框
    """
    from .data_cleaning import align_multiple_series
    
    # 对齐所有时间序列：不同市场有不同交易日，训练前必须整理成同一日期索引。
    aligned_df = align_multiple_series(
        symbols, 
        start_date=config.get('start_date'),
        end_date=config.get('end_date')
    )
    
    if aligned_df.empty:
        logger.error("Failed to align time series")
        return pd.DataFrame()
    
    # 特征工程：在原始价格表上逐步追加 lag/rolling/pct_change/技术指标等列。
    engineer = FeatureEngineer(aligned_df)
    
    # 添加各类特征
    if config.get('add_lags', True):
        engineer.add_lag_features(lags=config.get('lags', [1, 2, 3, 5, 7]))
    
    if config.get('add_rolling', True):
        engineer.add_rolling_features(
            windows=config.get('windows', [5, 10, 20]),
            features=config.get('rolling_features', ['mean', 'std'])
        )
    
    if config.get('add_pct_change', True):
        engineer.add_pct_change_features(periods=config.get('pct_periods', [1, 5, 10]))
    
    if config.get('add_technical', True):
        # 只对目标符号添加技术指标
        temp_df = pd.DataFrame({target_symbol: aligned_df[target_symbol]})
        temp_engineer = FeatureEngineer(temp_df)
        temp_engineer.add_technical_indicators(price_col=target_symbol)
        engineer.feature_df = pd.concat([engineer.feature_df, temp_engineer.feature_df.drop(columns=[target_symbol])], axis=1)
    
    if config.get('add_date', True):
        engineer.add_date_features()
    
    # 获取特征
    feature_df = engineer.get_features(drop_na=True)
    
    # 创建目标变量后，最后 horizon 行通常没有未来答案，会在 dropna 中删除。
    target_type = config.get('target_type', 'continuous')
    horizon = config.get('horizon', 1)
    feature_df = create_target_variable(feature_df, target_symbol, horizon=horizon, target_type=target_type)
    
    # 删除缺失目标值的行
    feature_df = feature_df.dropna(subset=['target'])
    
    logger.info(f"Built feature set with shape {feature_df.shape}")
    
    return feature_df
