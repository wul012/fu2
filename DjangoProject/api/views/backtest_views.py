# -*- coding: utf-8 -*-
"""
回测视图：策略回测、蒙特卡洛模拟
"""
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response


@api_view(['POST'])
def run_backtest_api(request):
    """
    策略回测 API
    
    请求参数:
        symbol: 交易符号
        strategy: 策略名称 (ma_cross, rsi, momentum)
        days: 回测天数
        params: 策略参数
    """
    from ..backtest import run_backtest
    
    try:
        data = request.data
        symbol = data.get('symbol', 'USDCNY=X')
        strategy = data.get('strategy', 'ma_cross')
        days = data.get('days', 180)
        params = data.get('params', {})
        
        result = run_backtest(symbol, strategy, days, **params)
        
        return Response({
            'success': True,
            **result
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return Response({
            'success': False,
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
def run_monte_carlo_api(request):
    """
    蒙特卡洛模拟 API
    
    请求参数:
        symbol: 交易符号
        days: 预测天数
        history_days: 历史数据天数（用于计算波动率）
        simulations: 模拟次数
    """
    from ..backtest import run_monte_carlo
    
    try:
        data = request.data
        symbol = data.get('symbol', 'USDCNY=X')
        days = data.get('days', 5)
        history_days = data.get('history_days', 756)
        simulations = data.get('simulations', 1000)
        threshold = data.get('threshold', 0.005)
        start_date = data.get('start_date', '2015-01-01')
        
        result = run_monte_carlo(
            symbol,
            days,
            simulations,
            history_days=history_days,
            threshold=threshold,
            start_date=start_date,
        )
        
        return Response({
            'success': True,
            **result
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return Response({
            'success': False,
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

