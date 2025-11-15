"""
API 测试脚本
运行前确保Django服务器已启动: python manage.py runserver
"""
import sys
import os
import requests
import json

# 设置输出编码为UTF-8
if sys.platform == 'win32':
    os.system('chcp 65001 >nul 2>&1')
    sys.stdout.reconfigure(encoding='utf-8')

BASE_URL = "http://127.0.0.1:8000/api"


def test_health():
    """测试健康检查"""
    print("\n=== 测试健康检查 ===")
    response = requests.get(f"{BASE_URL}/health/")
    print(f"Status: {response.status_code}")
    print(f"Response: {response.json()}")
    return response.status_code == 200


def test_collect_yfinance():
    """测试 YFinance 数据采集"""
    print("\n=== 测试 YFinance 数据采集 ===")
    payload = {
        "source_type": "yfinance",
        "parameters": {
            "symbols": ["USDCNY=X", "XAUUSD=X"],
            "start_date": "2024-01-01",
            "end_date": "2024-11-13"
        }
    }
    
    response = requests.post(f"{BASE_URL}/collect/", json=payload)
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2, ensure_ascii=False)}")
    return response.status_code in [200, 201]


def test_get_symbols():
    """测试获取符号列表"""
    print("\n=== 测试获取符号列表 ===")
    response = requests.get(f"{BASE_URL}/symbols/")
    print(f"Status: {response.status_code}")
    data = response.json()
    print(f"可用符号数量: {len(data.get('symbols', []))}")
    if data.get('symbols'):
        print(f"第一个符号: {data['symbols'][0]}")
    return response.status_code == 200


def test_get_timeseries():
    """测试查询时序数据"""
    print("\n=== 测试查询时序数据 ===")
    params = {
        'symbol': 'USDCNY=X',
        'start_date': '2024-01-01',
        'end_date': '2024-11-13'
    }
    
    response = requests.get(f"{BASE_URL}/timeseries/", params=params)
    print(f"Status: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"符号: {data.get('symbol')}")
        print(f"名称: {data.get('name')}")
        print(f"数据点数量: {data.get('count')}")
        if data.get('data'):
            print(f"最新数据: {data['data'][-1]}")
    else:
        print(f"Response: {response.json()}")
    return response.status_code == 200


def test_correlation():
    """测试相关性分析"""
    print("\n=== 测试相关性分析 ===")
    payload = {
        "symbols": ["USDCNY=X", "XAUUSD=X"],
        "start_date": "2024-01-01",
        "end_date": "2024-11-13"
    }
    
    response = requests.post(f"{BASE_URL}/metrics/correlation/", json=payload)
    print(f"Status: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"符号: {data.get('symbols')}")
        print(f"数据点数量: {data.get('data_points')}")
        print(f"相关性矩阵:")
        for item in data.get('correlation_matrix', []):
            print(f"  {item['symbol']}: {item['correlations']}")
    else:
        print(f"Response: {response.json()}")
    return response.status_code == 200


def test_etl_runs():
    """测试ETL任务列表"""
    print("\n=== 测试ETL任务列表 ===")
    response = requests.get(f"{BASE_URL}/etl-runs/")
    print(f"Status: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"任务数量: {data.get('count', 0)}")
        if data.get('results'):
            print(f"最新任务: {data['results'][0]}")
    return response.status_code == 200


def main():
    """运行所有测试"""
    print("=" * 60)
    print("FinLab API 测试")
    print("=" * 60)
    
    tests = [
        ("健康检查", test_health),
        ("YFinance 数据采集", test_collect_yfinance),
        ("获取符号列表", test_get_symbols),
        ("查询时序数据", test_get_timeseries),
        ("相关性分析", test_correlation),
        ("ETL任务列表", test_etl_runs),
    ]
    
    results = {}
    for name, test_func in tests:
        try:
            results[name] = test_func()
        except Exception as e:
            print(f"❌ 测试失败: {str(e)}")
            results[name] = False
    
    print("\n" + "=" * 60)
    print("测试结果汇总")
    print("=" * 60)
    
    for name, passed in results.items():
        status = "✅ 通过" if passed else "❌ 失败"
        print(f"{name}: {status}")
    
    total = len(results)
    passed = sum(results.values())
    print(f"\n总计: {passed}/{total} 通过")


if __name__ == "__main__":
    main()
