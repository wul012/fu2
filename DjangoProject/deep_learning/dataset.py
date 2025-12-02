"""
时序数据集封装
将金融数据转换为 LSTM 可用的滑动窗口格式
"""
import numpy as np
import pandas as pd
import torch
from torch.utils.data import Dataset, DataLoader
from sklearn.preprocessing import StandardScaler
import logging

logger = logging.getLogger(__name__)


class TimeSeriesDataset(Dataset):
    """
    时序数据集：滑动窗口切片
    将连续时序数据切成固定长度的窗口用于 LSTM 训练
    """
    
    def __init__(self, features, labels, seq_len=20):
        """
        初始化数据集
        
        Args:
            features: 特征数组 (n_samples, n_features)
            labels: 标签数组 (n_samples,)
            seq_len: 序列长度（滑动窗口大小）
        """
        self.seq_len = seq_len
        self.X, self.y = self._create_sequences(features, labels)
    
    def _create_sequences(self, features, labels):
        """
        创建滑动窗口序列
        
        Returns:
            X: (n_sequences, seq_len, n_features)
            y: (n_sequences,)
        """
        X, y = [], []
        
        for i in range(len(features) - self.seq_len):
            X.append(features[i:i + self.seq_len])
            y.append(labels[i + self.seq_len])
        
        return np.array(X, dtype=np.float32), np.array(y, dtype=np.float32)
    
    def __len__(self):
        return len(self.y)
    
    def __getitem__(self, idx):
        return (
            torch.tensor(self.X[idx], dtype=torch.float32),
            torch.tensor(self.y[idx], dtype=torch.float32)
        )


class FinancialDataProcessor:
    """
    金融数据处理器
    从原始价格数据生成 LSTM 训练所需的特征和标签
    """
    
    def __init__(self, symbols, target_symbol, config=None):
        """
        初始化处理器
        
        Args:
            symbols: 所有符号列表
            target_symbol: 目标符号
            config: 配置字典
        """
        self.symbols = symbols
        self.target_symbol = target_symbol
        self.config = config or {}
        self.scaler = StandardScaler()
        self.feature_names = []
    
    def load_and_process(self, start_date=None, end_date=None):
        """
        加载并处理数据
        
        Returns:
            features: 特征数组
            labels: 标签数组
            feature_names: 特征名称列表
        """
        from api.data_cleaning import align_multiple_series
        
        # 对齐多个时间序列
        aligned = align_multiple_series(
            self.symbols,
            start_date=start_date,
            end_date=end_date
        )
        
        if aligned.empty:
            raise ValueError("无法对齐数据，请检查符号和日期范围")
        
        # 计算收益率
        returns = aligned.pct_change()
        
        # 构建特征
        feature_df = pd.DataFrame(index=aligned.index)
        
        lags = self.config.get('ret_lags', [1, 2, 3, 5])
        windows = self.config.get('ret_ma_windows', [5, 10, 20])
        
        for sym in self.symbols:
            if sym not in returns.columns:
                continue
            
            price = aligned[sym]
            ret = returns[sym]
            
            # 收益率滞后
            for lag in lags:
                col_name = f'{sym}_ret_lag{lag}'
                feature_df[col_name] = ret.shift(lag)
            
            # 滚动均值
            for w in windows:
                col_name = f'{sym}_ret_ma{w}'
                feature_df[col_name] = ret.rolling(w).mean()
            
            # 滚动标准差（波动率）
            for w in windows:
                col_name = f'{sym}_ret_std{w}'
                feature_df[col_name] = ret.rolling(w).std()
            
            # === 精选技术指标（只对目标符号计算，减少噪声）===
            if self.config.get('use_technical_indicators', True) and sym == self.target_symbol:
                # RSI 14 - 最经典周期
                delta = price.diff()
                gain = delta.where(delta > 0, 0).rolling(14).mean()
                loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
                rs = gain / (loss + 1e-10)
                feature_df[f'{sym}_rsi'] = 100 - (100 / (1 + rs))
                
                # MACD柱状图 - 趋势信号
                ema12 = price.ewm(span=12, adjust=False).mean()
                ema26 = price.ewm(span=26, adjust=False).mean()
                macd = ema12 - ema26
                signal = macd.ewm(span=9, adjust=False).mean()
                feature_df[f'{sym}_macd_hist'] = macd - signal
                
                # 布林带位置 - 超买超卖
                ma20 = price.rolling(20).mean()
                std20 = price.rolling(20).std()
                upper = ma20 + 2 * std20
                lower = ma20 - 2 * std20
                feature_df[f'{sym}_bb_pos'] = (price - lower) / (upper - lower + 1e-10)
                
                # 5日动量 - 短期趋势
                feature_df[f'{sym}_momentum'] = price / price.shift(5) - 1
                
                # 价格位置 - 相对高低点
                high20 = price.rolling(20).max()
                low20 = price.rolling(20).min()
                feature_df[f'{sym}_price_pos'] = (price - low20) / (high20 - low20 + 1e-10)
                
                # === 新增：趋势强度特征 ===
                # ADX (Average Directional Index) 简化版 - 趋势强度
                tr = np.maximum(price.rolling(14).max() - price.rolling(14).min(),
                               np.abs(price - price.shift(1)))
                feature_df[f'{sym}_atr_ratio'] = tr / price  # ATR占价格比例
                
                # 多周期趋势一致性
                ma5 = price.rolling(5).mean()
                ma10 = price.rolling(10).mean()
                ma20 = price.rolling(20).mean()
                ma60 = price.rolling(60).mean()
                # 趋势一致性分数：所有均线排列正确得1分
                trend_score = ((ma5 > ma10).astype(float) + 
                              (ma10 > ma20).astype(float) + 
                              (ma20 > ma60).astype(float)) / 3.0
                feature_df[f'{sym}_trend_align'] = trend_score
                
                # 波动率变化率 - 波动率扩张/收缩
                vol10 = ret.rolling(10).std()
                vol30 = ret.rolling(30).std()
                feature_df[f'{sym}_vol_ratio'] = vol10 / (vol30 + 1e-10)
                
                # 价格加速度 - 动量的变化
                mom5 = price / price.shift(5) - 1
                mom10 = price / price.shift(10) - 1
                feature_df[f'{sym}_acceleration'] = mom5 - mom10.shift(5)
        
        # 构建标签（未来方向）
        horizon = self.config.get('horizon', 5)
        threshold = self.config.get('label_threshold', 0.001)
        
        future_price = aligned[self.target_symbol].shift(-horizon)
        future_return = future_price / aligned[self.target_symbol] - 1.0
        
        labels = pd.Series(np.nan, index=aligned.index)
        labels[future_return > threshold] = 1.0
        labels[future_return < -threshold] = 0.0
        
        # 合并并去除 NaN
        feature_df['label'] = labels
        feature_df = feature_df.dropna()
        
        if feature_df.empty or len(feature_df) < 50:
            raise ValueError(f"有效样本不足: {len(feature_df)} 条")
        
        self.feature_names = [c for c in feature_df.columns if c != 'label']
        
        features = feature_df[self.feature_names].values
        labels = feature_df['label'].values
        
        # 标准化
        features = self.scaler.fit_transform(features)
        
        logger.info(f"处理完成: {len(labels)} 样本, {len(self.feature_names)} 特征")
        
        return features, labels, self.feature_names
    
    def prepare_latest(self, seq_len=20):
        """
        准备最新数据用于预测
        
        Returns:
            最新的一个序列 (1, seq_len, n_features)
        """
        from api.data_cleaning import align_multiple_series
        
        aligned = align_multiple_series(self.symbols, start_date=None, end_date=None)
        
        if aligned.empty:
            raise ValueError("无法加载最新数据")
        
        returns = aligned.pct_change()
        
        feature_df = pd.DataFrame(index=aligned.index)
        
        lags = self.config.get('ret_lags', [1, 2, 3, 5])
        windows = self.config.get('ret_ma_windows', [5, 10, 20])
        
        for sym in self.symbols:
            if sym not in returns.columns:
                continue
            
            price = aligned[sym]
            ret = returns[sym]
            
            for lag in lags:
                feature_df[f'{sym}_ret_lag{lag}'] = ret.shift(lag)
            
            for w in windows:
                feature_df[f'{sym}_ret_ma{w}'] = ret.rolling(w).mean()
                feature_df[f'{sym}_ret_std{w}'] = ret.rolling(w).std()
            
            # 精选技术指标（与训练时完全一致，只对目标符号）
            if self.config.get('use_technical_indicators', True) and sym == self.target_symbol:
                # RSI 14
                delta = price.diff()
                gain = delta.where(delta > 0, 0).rolling(14).mean()
                loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
                rs = gain / (loss + 1e-10)
                feature_df[f'{sym}_rsi'] = 100 - (100 / (1 + rs))
                
                # MACD柱状图
                ema12 = price.ewm(span=12, adjust=False).mean()
                ema26 = price.ewm(span=26, adjust=False).mean()
                macd = ema12 - ema26
                signal = macd.ewm(span=9, adjust=False).mean()
                feature_df[f'{sym}_macd_hist'] = macd - signal
                
                # 布林带位置
                ma20 = price.rolling(20).mean()
                std20 = price.rolling(20).std()
                upper = ma20 + 2 * std20
                lower = ma20 - 2 * std20
                feature_df[f'{sym}_bb_pos'] = (price - lower) / (upper - lower + 1e-10)
                
                # 5日动量
                feature_df[f'{sym}_momentum'] = price / price.shift(5) - 1
                
                # 价格位置
                high20 = price.rolling(20).max()
                low20 = price.rolling(20).min()
                feature_df[f'{sym}_price_pos'] = (price - low20) / (high20 - low20 + 1e-10)
                
                # === 新增：趋势强度特征（与训练时一致）===
                # ATR比例
                tr = np.maximum(price.rolling(14).max() - price.rolling(14).min(),
                               np.abs(price - price.shift(1)))
                feature_df[f'{sym}_atr_ratio'] = tr / price
                
                # 多周期趋势一致性
                ma5 = price.rolling(5).mean()
                ma10 = price.rolling(10).mean()
                ma20_trend = price.rolling(20).mean()
                ma60 = price.rolling(60).mean()
                trend_score = ((ma5 > ma10).astype(float) + 
                              (ma10 > ma20_trend).astype(float) + 
                              (ma20_trend > ma60).astype(float)) / 3.0
                feature_df[f'{sym}_trend_align'] = trend_score
                
                # 波动率变化率
                vol10 = ret.rolling(10).std()
                vol30 = ret.rolling(30).std()
                feature_df[f'{sym}_vol_ratio'] = vol10 / (vol30 + 1e-10)
                
                # 价格加速度
                mom5 = price / price.shift(5) - 1
                mom10 = price / price.shift(10) - 1
                feature_df[f'{sym}_acceleration'] = mom5 - mom10.shift(5)
        
        # 只保留需要的特征列
        feature_df = feature_df[self.feature_names].dropna()
        
        if len(feature_df) < seq_len:
            raise ValueError(f"数据不足: 需要 {seq_len} 条，只有 {len(feature_df)} 条")
        
        # 取最后 seq_len 条
        latest = feature_df.iloc[-seq_len:].values
        latest = self.scaler.transform(latest)
        
        return latest.reshape(1, seq_len, -1).astype(np.float32)
    
    def get_feature_names(self):
        """获取特征名称列表"""
        return self.feature_names


def create_data_loaders(features, labels, seq_len=20, batch_size=32, 
                        train_ratio=0.7, val_ratio=0.15):
    """
    创建训练、验证、测试数据加载器
    
    Args:
        features: 特征数组
        labels: 标签数组
        seq_len: 序列长度
        batch_size: 批次大小
        train_ratio: 训练集比例
        val_ratio: 验证集比例
    
    Returns:
        train_loader, val_loader, test_loader
    """
    n = len(labels)
    train_end = int(n * train_ratio)
    val_end = int(n * (train_ratio + val_ratio))
    
    # 时序数据不打乱，按时间顺序划分
    train_dataset = TimeSeriesDataset(
        features[:train_end], 
        labels[:train_end], 
        seq_len
    )
    val_dataset = TimeSeriesDataset(
        features[train_end:val_end], 
        labels[train_end:val_end], 
        seq_len
    )
    test_dataset = TimeSeriesDataset(
        features[val_end:], 
        labels[val_end:], 
        seq_len
    )
    
    train_loader = DataLoader(train_dataset, batch_size=batch_size, shuffle=False)
    val_loader = DataLoader(val_dataset, batch_size=batch_size, shuffle=False)
    test_loader = DataLoader(test_dataset, batch_size=batch_size, shuffle=False)
    
    return train_loader, val_loader, test_loader
