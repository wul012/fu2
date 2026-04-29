"""
策略回测引擎 + 蒙特卡洛模拟
"""
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
import logging
from typing import Optional
try:
    from arch import arch_model
except ImportError:
    arch_model = None

logger = logging.getLogger(__name__)


class BacktestEngine:
    """
    策略回测引擎
    支持多种策略的历史回测
    """
    
    def __init__(self, data: pd.DataFrame, initial_capital: float = 100000):
        """
        初始化回测引擎
        
        Args:
            data: 价格数据 DataFrame，需包含 date, close 列
            initial_capital: 初始资金
        """
        self.data = data.copy()
        self.initial_capital = initial_capital
        self.positions = []
        self.trades = []
        self.equity_curve = []
        
    def run_ma_cross_strategy(self, short_window: int = 5, long_window: int = 20):
        """
        均线交叉策略回测
        
        Args:
            short_window: 短期均线周期
            long_window: 长期均线周期
        """
        # 均线交叉策略：短均线上穿长均线买入，下穿卖出。
        df = self.data.copy()
        df['ma_short'] = df['close'].rolling(short_window).mean()
        df['ma_long'] = df['close'].rolling(long_window).mean()
        df = df.dropna()
        
        capital = self.initial_capital
        position = 0  # 持仓数量
        entry_price = 0
        
        equity = []
        trades = []
        
        # 逐日遍历历史价格，模拟真实交易中“每天只看当日及过去信息”的过程。
        for i, row in df.iterrows():
            date = row['date'] if 'date' in row else i
            price = row['close']
            
            # 金叉买入
            if position == 0 and row['ma_short'] > row['ma_long']:
                position = capital / price
                entry_price = price
                capital = 0
                trades.append({
                    'date': str(date),
                    'type': 'BUY',
                    'price': price,
                    'amount': position
                })
            
            # 死叉卖出
            elif position > 0 and row['ma_short'] < row['ma_long']:
                capital = position * price
                pnl = (price - entry_price) / entry_price * 100
                trades.append({
                    'date': str(date),
                    'type': 'SELL',
                    'price': price,
                    'amount': position,
                    'pnl': round(pnl, 2)
                })
                position = 0
            
            # 记录权益
            current_equity = capital + position * price
            equity.append({
                'date': str(date),
                'equity': current_equity,
                'price': price
            })
        
        # 计算最终权益
        final_equity = capital + position * df.iloc[-1]['close']
        
        self.equity_curve = equity
        self.trades = trades
        
        return self._calculate_metrics(equity, trades, final_equity)
    
    def run_rsi_strategy(self, period: int = 14, oversold: int = 30, overbought: int = 70):
        """
        RSI 超买超卖策略
        """
        df = self.data.copy()
        
        # 计算 RSI：衡量近期上涨/下跌动能，常用于判断超买超卖。
        delta = df['close'].diff()
        gain = delta.where(delta > 0, 0).rolling(period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(period).mean()
        rs = gain / (loss + 1e-10)
        df['rsi'] = 100 - (100 / (1 + rs))
        df = df.dropna()
        
        capital = self.initial_capital
        position = 0
        entry_price = 0
        
        equity = []
        trades = []
        
        for i, row in df.iterrows():
            date = row['date'] if 'date' in row else i
            price = row['close']
            
            # 超卖买入
            if position == 0 and row['rsi'] < oversold:
                position = capital / price
                entry_price = price
                capital = 0
                trades.append({
                    'date': str(date),
                    'type': 'BUY',
                    'price': price,
                    'amount': position
                })
            
            # 超买卖出
            elif position > 0 and row['rsi'] > overbought:
                capital = position * price
                pnl = (price - entry_price) / entry_price * 100
                trades.append({
                    'date': str(date),
                    'type': 'SELL',
                    'price': price,
                    'amount': position,
                    'pnl': round(pnl, 2)
                })
                position = 0
            
            current_equity = capital + position * price
            equity.append({
                'date': str(date),
                'equity': current_equity,
                'price': price
            })
        
        final_equity = capital + position * df.iloc[-1]['close']
        self.equity_curve = equity
        self.trades = trades
        
        return self._calculate_metrics(equity, trades, final_equity)
    
    def run_momentum_strategy(self, lookback: int = 10, threshold: float = 0.02):
        """
        动量策略：价格突破N日高点买入
        """
        df = self.data.copy()
        df['high_n'] = df['close'].rolling(lookback).max()
        df['low_n'] = df['close'].rolling(lookback).min()
        df = df.dropna()
        
        capital = self.initial_capital
        position = 0
        entry_price = 0
        
        equity = []
        trades = []
        
        for i, row in df.iterrows():
            date = row['date'] if 'date' in row else i
            price = row['close']
            
            # 突破高点买入
            if position == 0 and price >= row['high_n'] * (1 - threshold):
                position = capital / price
                entry_price = price
                capital = 0
                trades.append({
                    'date': str(date),
                    'type': 'BUY',
                    'price': price,
                    'amount': position
                })
            
            # 跌破低点卖出
            elif position > 0 and price <= row['low_n'] * (1 + threshold):
                capital = position * price
                pnl = (price - entry_price) / entry_price * 100
                trades.append({
                    'date': str(date),
                    'type': 'SELL',
                    'price': price,
                    'amount': position,
                    'pnl': round(pnl, 2)
                })
                position = 0
            
            current_equity = capital + position * price
            equity.append({
                'date': str(date),
                'equity': current_equity,
                'price': price
            })
        
        final_equity = capital + position * df.iloc[-1]['close']
        self.equity_curve = equity
        self.trades = trades
        
        return self._calculate_metrics(equity, trades, final_equity)
    
    def _calculate_metrics(self, equity, trades, final_equity):
        """计算回测指标"""
        if not equity:
            return {}
        
        equity_values = [e['equity'] for e in equity]
        
        # 总收益率
        total_return = (final_equity - self.initial_capital) / self.initial_capital * 100
        
        # 最大回撤：历史最高权益到之后最低权益的最大跌幅，用于衡量风险。
        peak = equity_values[0]
        max_drawdown = 0
        for eq in equity_values:
            if eq > peak:
                peak = eq
            drawdown = (peak - eq) / peak * 100
            max_drawdown = max(max_drawdown, drawdown)
        
        # 胜率
        winning_trades = [t for t in trades if t.get('pnl', 0) > 0]
        losing_trades = [t for t in trades if t.get('pnl', 0) < 0]
        total_closed = len(winning_trades) + len(losing_trades)
        win_rate = len(winning_trades) / total_closed * 100 if total_closed > 0 else 0
        
        # 盈亏比
        avg_win = np.mean([t['pnl'] for t in winning_trades]) if winning_trades else 0
        avg_loss = abs(np.mean([t['pnl'] for t in losing_trades])) if losing_trades else 1
        profit_factor = avg_win / avg_loss if avg_loss > 0 else 0
        
        # 夏普比率（简化版）：收益均值 / 收益波动率，再按 252 个交易日年化。
        returns = pd.Series(equity_values).pct_change().dropna()
        sharpe = returns.mean() / returns.std() * np.sqrt(252) if returns.std() > 0 else 0
        
        return {
            'initial_capital': self.initial_capital,
            'final_equity': round(final_equity, 2),
            'total_return': round(total_return, 2),
            'max_drawdown': round(max_drawdown, 2),
            'total_trades': len(trades),
            'win_rate': round(win_rate, 2),
            'profit_factor': round(profit_factor, 2),
            'sharpe_ratio': round(sharpe, 2),
            'equity_curve': equity,
            'trades': trades
        }


class MonteCarloSimulator:
    """
    蒙特卡洛模拟器（GARCH 增强版）
    基于历史数据模拟未来价格走势，使用 GARCH 模型预测动态波动率
    """
    
    def __init__(self, historical_prices: list):
        """
        初始化模拟器
        
        Args:
            historical_prices: 历史价格列表
        """
        # 蒙特卡洛使用历史收益率估计未来的随机波动。
        self.prices = np.array(historical_prices)
        self.returns = np.diff(np.log(self.prices)) * 100  # 对数收益率（百分比）
        self.garch_model = None
        self.garch_forecast = None
    
    def _fit_garch(self, days: int):
        """
        拟合 GARCH(1,1) 模型并预测未来波动率
        
        Args:
            days: 预测天数
            
        Returns:
            预测的波动率序列（每日标准差）
        """
        if not arch_model:
            logger.warning("arch package not installed. Falling back to historical volatility.")
            return np.full(days, np.std(self.returns) / 100)
            
        try:
            # 使用最近的数据拟合（避免过长历史影响）。
            # 太久远的行情结构可能已经不适合当前市场。
            recent_returns = self.returns[-min(500, len(self.returns)):]
            
            # 拟合 GARCH(1,1) 模型
            model = arch_model(recent_returns, vol='Garch', p=1, q=1, mean='Zero', rescale=False)
            self.garch_model = model.fit(disp='off', show_warning=False)
            
            # 预测未来波动率
            forecast = self.garch_model.forecast(horizon=days, reindex=False)
            # 获取预测的方差，转换为标准差，再转回小数
            predicted_variance = forecast.variance.values[-1]
            predicted_volatility = np.sqrt(predicted_variance) / 100  # 转回小数
            
            logger.info(f"GARCH 波动率预测: 首日 {predicted_volatility[0]:.4f}, 末日 {predicted_volatility[-1]:.4f}")
            
            return predicted_volatility
            
        except Exception as e:
            logger.warning(f"GARCH 拟合失败，使用历史波动率: {e}")
            # 回退到历史波动率
            return np.full(days, np.std(self.returns) / 100)
        
    def simulate(self, days: int = 30, simulations: int = 1000, threshold: float = 0.0, use_garch: bool = True):
        """
        运行蒙特卡洛模拟
        
        Args:
            days: 预测天数
            simulations: 模拟次数
            threshold: 涨跌阈值
            use_garch: 是否使用 GARCH 动态波动率
            
        Returns:
            模拟结果字典
        """
        last_price = self.prices[-1]
        
        # 计算收益率的均值（转回小数）
        mu = np.mean(self.returns) / 100
        
        # 获取波动率（GARCH 动态或历史恒定）
        if use_garch and arch_model:
            sigma_forecast = self._fit_garch(days)
        else:
            sigma_forecast = np.full(days, np.std(self.returns) / 100)
        
        # 趋势修正：检测近期趋势并调整漂移率。
        # 纯历史均值有时太迟钝，短长均线差可以提供一点当前方向信息。
        short_window = min(20, len(self.prices) // 2)
        long_window = min(60, len(self.prices))
        
        short_ma = np.mean(self.prices[-short_window:])
        long_ma = np.mean(self.prices[-long_window:])
        
        trend_factor = (short_ma - long_ma) / long_ma
        trend_adjustment = np.clip(trend_factor * 0.1, -0.002, 0.002)
        mu_adjusted = mu + trend_adjustment
        
        if mu < 0 and trend_factor > 0:
            mu_adjusted = max(mu_adjusted, mu * 0.3)
        elif mu > 0 and trend_factor < 0:
            mu_adjusted = min(mu_adjusted, mu * 0.3)
        
        # 生成模拟路径（使用动态波动率）。
        # 每次 simulation 都是一条可能的未来价格路径。
        simulation_results = []
        
        for _ in range(simulations):
            # 每天使用不同的波动率
            random_returns = np.array([
                np.random.normal(mu_adjusted, sigma_forecast[d]) 
                for d in range(days)
            ])
            
            # 计算价格路径
            price_path = [last_price]
            for r in random_returns:
                price_path.append(price_path[-1] * np.exp(r))
            
            simulation_results.append(price_path)
        
        simulation_array = np.array(simulation_results)
        
        # 计算统计量
        final_prices = simulation_array[:, -1]
        
        # 各天的百分位数
        percentiles = {
            'p5': [],
            'p25': [],
            'p50': [],
            'p75': [],
            'p95': []
        }
        
        for day in range(days + 1):
            day_prices = simulation_array[:, day]
            percentiles['p5'].append(float(np.percentile(day_prices, 5)))
            percentiles['p25'].append(float(np.percentile(day_prices, 25)))
            percentiles['p50'].append(float(np.percentile(day_prices, 50)))
            percentiles['p75'].append(float(np.percentile(day_prices, 75)))
            percentiles['p95'].append(float(np.percentile(day_prices, 95)))
        
        # 概率分布
        bins = 50
        hist, bin_edges = np.histogram(final_prices, bins=bins, density=True)
        
        # 涨跌概率（原始与阈值）
        up_prob_raw = np.sum(final_prices > last_price) / simulations * 100
        down_prob_raw = 100 - up_prob_raw
        if threshold and threshold > 0:
            up_thr = np.sum(final_prices > last_price * (1.0 + float(threshold))) / simulations * 100
            down_thr = np.sum(final_prices < last_price * (1.0 - float(threshold))) / simulations * 100
            probabilities = {
                'up': round(up_thr, 1),
                'down': round(down_thr, 1),
                'up_raw': round(up_prob_raw, 1),
                'down_raw': round(down_prob_raw, 1),
                'threshold': float(threshold)
            }
        else:
            probabilities = {
                'up': round(up_prob_raw, 1),
                'down': round(down_prob_raw, 1)
            }
        
        # VaR (95%置信度)
        var_95 = last_price - np.percentile(final_prices, 5)
        var_95_pct = var_95 / last_price * 100
        
        return {
            'current_price': float(last_price),
            'days': days,
            'simulations': simulations,
            'percentiles': percentiles,
            'final_distribution': {
                'bins': [float(b) for b in bin_edges[:-1]],
                'density': [float(h) for h in hist]
            },
            'statistics': {
                'mean': float(np.mean(final_prices)),
                'std': float(np.std(final_prices)),
                'min': float(np.min(final_prices)),
                'max': float(np.max(final_prices)),
                'median': float(np.median(final_prices))
            },
            'probabilities': probabilities,
            'risk': {
                'var_95': round(var_95, 4),
                'var_95_pct': round(var_95_pct, 2)
            },
            # 波动率信息
            'volatility': {
                'model': 'GARCH(1,1)' if use_garch and arch_model and self.garch_model else 'Historical',
                'forecast': [float(v) for v in sigma_forecast],
                'initial': float(sigma_forecast[0]),
                'final': float(sigma_forecast[-1])
            },
            # 返回几条示例路径用于可视化
            'sample_paths': [
                [float(p) for p in simulation_array[i]] 
                for i in range(min(50, simulations))
            ]
        }


def run_backtest(symbol: str, strategy: str, days: int = 180, **params):
    """
    运行回测的便捷函数
    
    Args:
        symbol: 交易符号
        strategy: 策略名称 (ma_cross, rsi, momentum)
        days: 回测天数
        **params: 策略参数
    """
    from .data_cleaning import get_clean_data
    
    # 获取历史数据：优先数据库，必要时 data_cleaning.get_clean_data 会尝试 yfinance。
    data = get_clean_data(symbol, days=days)
    
    if data is None or data.empty:
        raise ValueError(f"无法获取 {symbol} 的历史数据")
    
    # 准备 BacktestEngine 需要的最小字段：date 和 close。
    df = pd.DataFrame({
        'date': data.index,
        'close': data['Close'].values
    })
    
    # 创建回测引擎
    engine = BacktestEngine(df, initial_capital=params.get('initial_capital', 100000))
    
    # 根据 strategy 字符串分发到不同策略函数。
    if strategy == 'ma_cross':
        result = engine.run_ma_cross_strategy(
            short_window=params.get('short_window', 5),
            long_window=params.get('long_window', 20)
        )
    elif strategy == 'rsi':
        result = engine.run_rsi_strategy(
            period=params.get('period', 14),
            oversold=params.get('oversold', 30),
            overbought=params.get('overbought', 70)
        )
    elif strategy == 'momentum':
        result = engine.run_momentum_strategy(
            lookback=params.get('lookback', 10),
            threshold=params.get('threshold', 0.02)
        )
    else:
        raise ValueError(f"未知策略: {strategy}")
    
    result['symbol'] = symbol
    result['strategy'] = strategy
    result['params'] = params
    
    return result


def run_monte_carlo(
    symbol: str,
    days: int = 5,
    simulations: int = 1000,
    history_days: int = 756,
    threshold: float = 0.005,
    start_date: Optional[str] = None,
):
    """
    运行蒙特卡洛模拟的便捷函数
    
    Args:
        symbol: 交易符号
        days: 预测天数
        simulations: 模拟次数
        history_days: 历史数据天数（用于计算波动率）
    """
    from .data_cleaning import get_clean_data
    
    # 如果提供了 start_date，用其与今天的日差近似历史天数
    if start_date:
        try:
            from datetime import datetime
            sd = datetime.strptime(start_date[:10], "%Y-%m-%d").date()
            today = datetime.now().date()
            history_days = max(30, (today - sd).days)
        except Exception:
            pass

    # 获取历史数据（用于计算波动率和最新价格）。
    data = get_clean_data(symbol, days=history_days)
    
    if data is None or data.empty:
        raise ValueError(f"无法获取 {symbol} 的历史数据")
    
    prices = data['Close'].values.tolist()
    
    simulator = MonteCarloSimulator(prices)
    result = simulator.simulate(days=days, simulations=simulations, threshold=threshold)
    
    result['symbol'] = symbol
    
    return result
