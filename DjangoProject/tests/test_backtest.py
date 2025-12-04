"""
回测引擎测试
测试策略回测和蒙特卡洛模拟
"""
import pytest
import numpy as np
import pandas as pd
from datetime import date, timedelta
from api.backtest import BacktestEngine, MonteCarloSimulator


class TestBacktestEngine:
    """回测引擎测试"""
    
    @pytest.fixture
    def sample_data(self):
        """生成测试数据"""
        dates = pd.date_range(start='2024-01-01', periods=100, freq='D')
        # 模拟价格随机游走
        np.random.seed(42)
        returns = np.random.normal(0.001, 0.02, 100)
        prices = 100 * np.exp(np.cumsum(returns))
        
        return pd.DataFrame({
            'date': dates,
            'close': prices
        })
    
    def test_engine_initialization(self, sample_data):
        """测试引擎初始化"""
        engine = BacktestEngine(sample_data, initial_capital=100000)
        assert engine.initial_capital == 100000
        assert len(engine.data) == 100
    
    def test_ma_cross_strategy(self, sample_data):
        """测试均线交叉策略"""
        engine = BacktestEngine(sample_data, initial_capital=100000)
        result = engine.run_ma_cross_strategy(short_window=5, long_window=20)
        
        # 验证返回结构
        assert 'initial_capital' in result
        assert 'final_equity' in result
        assert 'total_return' in result
        assert 'max_drawdown' in result
        assert 'win_rate' in result
        assert 'sharpe_ratio' in result
        assert 'equity_curve' in result
        assert 'trades' in result
        
        # 验证数值合理性
        assert result['initial_capital'] == 100000
        assert result['final_equity'] > 0
        assert -100 <= result['total_return'] <= 1000  # 收益率在合理范围
        assert 0 <= result['max_drawdown'] <= 100  # 回撤是百分比
        assert 0 <= result['win_rate'] <= 100  # 胜率是百分比
    
    def test_rsi_strategy(self, sample_data):
        """测试 RSI 策略"""
        engine = BacktestEngine(sample_data, initial_capital=100000)
        result = engine.run_rsi_strategy(period=14, oversold=30, overbought=70)
        
        assert 'total_return' in result
        assert 'trades' in result
        assert isinstance(result['equity_curve'], list)
    
    def test_momentum_strategy(self, sample_data):
        """测试动量策略"""
        engine = BacktestEngine(sample_data, initial_capital=100000)
        result = engine.run_momentum_strategy(lookback=10, threshold=0.02)
        
        assert 'total_return' in result
        assert 'max_drawdown' in result
    
    def test_equity_curve_length(self, sample_data):
        """测试权益曲线长度"""
        engine = BacktestEngine(sample_data, initial_capital=100000)
        result = engine.run_ma_cross_strategy()
        
        # 权益曲线应该等于数据长度减去预热期
        assert len(result['equity_curve']) > 0


class TestMonteCarloSimulator:
    """蒙特卡洛模拟器测试"""
    
    @pytest.fixture
    def historical_prices(self):
        """生成历史价格数据"""
        np.random.seed(42)
        returns = np.random.normal(0.0005, 0.01, 252)  # 一年的日收益
        prices = 100 * np.exp(np.cumsum(returns))
        return prices.tolist()
    
    def test_simulator_initialization(self, historical_prices):
        """测试模拟器初始化"""
        simulator = MonteCarloSimulator(historical_prices)
        assert len(simulator.prices) == len(historical_prices)
        assert len(simulator.returns) == len(historical_prices) - 1
    
    def test_simulation_basic(self, historical_prices):
        """测试基本模拟"""
        simulator = MonteCarloSimulator(historical_prices)
        result = simulator.simulate(days=30, simulations=100)
        
        # 验证返回结构
        assert 'current_price' in result
        assert 'days' in result
        assert 'simulations' in result
        assert 'percentiles' in result
        assert 'statistics' in result
        assert 'probabilities' in result
        assert 'sample_paths' in result
        
        # 验证数值
        assert result['days'] == 30
        assert result['simulations'] == 100
        assert result['current_price'] == historical_prices[-1]
    
    def test_percentiles_structure(self, historical_prices):
        """测试百分位数结构"""
        simulator = MonteCarloSimulator(historical_prices)
        result = simulator.simulate(days=30, simulations=100)
        
        percentiles = result['percentiles']
        assert 'p5' in percentiles
        assert 'p25' in percentiles
        assert 'p50' in percentiles
        assert 'p75' in percentiles
        assert 'p95' in percentiles
        
        # 每个百分位应该有 days+1 个值
        assert len(percentiles['p50']) == 31
        
        # 百分位应该有序
        for i in range(len(percentiles['p5'])):
            assert percentiles['p5'][i] <= percentiles['p50'][i] <= percentiles['p95'][i]
    
    def test_probabilities(self, historical_prices):
        """测试概率计算"""
        simulator = MonteCarloSimulator(historical_prices)
        result = simulator.simulate(days=30, simulations=1000)
        
        probs = result['probabilities']
        assert 'up' in probs
        assert 'down' in probs
        
        # 上涨和下跌概率应该接近 100%
        assert 0 <= probs['up'] <= 100
        assert 0 <= probs['down'] <= 100
    
    def test_var_calculation(self, historical_prices):
        """测试 VaR 计算"""
        simulator = MonteCarloSimulator(historical_prices)
        result = simulator.simulate(days=30, simulations=1000)
        
        risk = result['risk']
        assert 'var_95' in risk
        assert 'var_95_pct' in risk
        assert risk['var_95'] >= 0  # VaR 应该是正数（损失）
    
    def test_sample_paths(self, historical_prices):
        """测试样本路径"""
        simulator = MonteCarloSimulator(historical_prices)
        result = simulator.simulate(days=30, simulations=100)
        
        paths = result['sample_paths']
        assert len(paths) <= 50  # 最多返回50条路径
        assert len(paths[0]) == 31  # 每条路径 days+1 个点
        
        # 第一个点应该是当前价格
        assert paths[0][0] == historical_prices[-1]
    
    def test_threshold_probabilities(self, historical_prices):
        """测试阈值概率"""
        simulator = MonteCarloSimulator(historical_prices)
        result = simulator.simulate(days=30, simulations=1000, threshold=0.05)
        
        probs = result['probabilities']
        assert 'threshold' in probs
        assert probs['threshold'] == 0.05
        
        # 带阈值的概率应该小于或等于原始概率
        if 'up_raw' in probs:
            assert probs['up'] <= probs['up_raw']




