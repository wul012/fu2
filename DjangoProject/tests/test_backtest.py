"""
Backtest Engine Unit Tests
"""
import pytest
import pandas as pd
from datetime import date, timedelta
from api.backtest import BacktestEngine, MonteCarloSimulator

@pytest.fixture
def sample_price_data():
    """创建一个简单的价格序列用于测试"""
    dates = [date.today() - timedelta(days=i) for i in range(100)][::-1]
    # 创建一个温和的上升趋势
    prices = [100 + (i * 0.1) + (-1 if i % 7 == 0 else 1) for i in range(100)]
    return pd.DataFrame({'date': dates, 'close': prices})

@pytest.fixture
def ma_cross_data():
    """创建一个明确的金叉信号"""
    dates = [date.today() - timedelta(days=i) for i in range(20)][::-1]
    prices = [10, 11, 10, 9, 8, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21]
    return pd.DataFrame({'date': dates, 'close': prices})

class TestBacktestEngine:

    def test_initialization(self, sample_price_data):
        """测试引擎初始化"""
        engine = BacktestEngine(sample_price_data, initial_capital=50000)
        assert engine.initial_capital == 50000
        assert not engine.trades
        assert not engine.equity_curve

    def test_calculate_metrics_basic(self):
        """测试核心指标计算"""
        engine = BacktestEngine(pd.DataFrame(), initial_capital=10000)
        equity = [
            {'equity': 10000}, {'equity': 11000}, {'equity': 10500}, 
            {'equity': 12000}, {'equity': 11500}
        ]
        trades = [
            {'pnl': 10}, {'pnl': -5}, {'pnl': 15}
        ]
        final_equity = 11500
        
        metrics = engine._calculate_metrics(equity, trades, final_equity)
        
        assert metrics['total_return'] == 15.0
        assert metrics['final_equity'] == 11500
        # Peak: 10000 -> 11000 -> 12000. 
        # Drawdowns: 0, 0, (11000-10500)/11000=4.54, 0, (12000-11500)/12000=4.16
        assert round(metrics['max_drawdown'], 2) == 4.55 # Correction
        assert metrics['total_trades'] == 3
        assert round(metrics['win_rate'], 2) == 66.67
    
    def test_ma_cross_strategy_triggers_buy(self, ma_cross_data):
        """测试均线交叉策略能正确触发买入"""
        engine = BacktestEngine(ma_cross_data, initial_capital=10000)
        engine.run_ma_cross_strategy(short_window=5, long_window=10)
        
        assert len(engine.trades) > 0
        assert engine.trades[0]['type'] == 'BUY'

    def test_rsi_strategy(self, sample_price_data):
        """测试RSI策略能运行"""
        engine = BacktestEngine(sample_price_data, initial_capital=10000)
        metrics = engine.run_rsi_strategy()
        assert 'total_return' in metrics

    def test_momentum_strategy(self, sample_price_data):
        """测试动量策略能运行"""
        engine = BacktestEngine(sample_price_data, initial_capital=10000)
        metrics = engine.run_momentum_strategy()
        assert 'total_return' in metrics


class TestMonteCarloSimulator:

    def test_simulation_runs(self):
        """测试蒙特卡洛模拟能成功运行"""
        # 创建一个简单的价格序列
        prices = [100 + i * 0.5 + ((-1)**i) for i in range(100)]
        
        # GARCH 依赖 arch 包，测试环境下可能没有，所以先测试不使用 GARCH 的情况
        simulator = MonteCarloSimulator(prices)
        result = simulator.simulate(days=10, simulations=100, use_garch=False)

        assert 'current_price' in result
        assert result['days'] == 10
        assert len(result['percentiles']['p50']) == 11 # days + 1
        assert 'mean' in result['statistics']
        assert 'up' in result['probabilities']
        assert len(result['sample_paths']) > 0

    def test_garch_fallback_mechanism(self, mocker):
        """测试当 GARCH 模块不存在时，能回退到历史波动率"""
        # 模拟 arch_model 变量为 None
        mocker.patch('api.backtest.arch_model', None)

        prices = [100 + i * 0.5 for i in range(100)]
        simulator = MonteCarloSimulator(prices)
        result = simulator.simulate(days=10, simulations=100, use_garch=True)

        assert result['volatility']['model'] == 'Historical'
        assert 'forecast' in result['volatility']





