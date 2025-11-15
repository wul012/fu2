"""
测试相关性分析的修复 - 特别是 XAUUSD=X 的处理
"""
import sys
import os
import requests
import json

if sys.platform == 'win32':
    os.system('chcp 65001 >nul 2>&1')
    sys.stdout.reconfigure(encoding='utf-8')

BASE_URL = "http://127.0.0.1:8000/api"

def test_xauusd_error_handling():
    """测试包含 XAUUSD=X 的相关性分析"""
    print("\n" + "="*60)
    print(" 测试 1: 包含 XAUUSD=X (应该返回友好错误)")
    print("="*60)
    
    payload = {
        "symbols": ["USDCNY=X", "XAUUSD=X", "DX-Y.NYB"]
    }
    
    response = requests.post(f"{BASE_URL}/metrics/correlation/", json=payload)
    print(f"状态码: {response.status_code}")
    data = response.json()
    
    if response.status_code == 400:
        print(f"✅ 正确返回 400 错误")
        print(f"错误信息: {data.get('error')}")
        print(f"建议: {data.get('suggestion')}")
        print(f"空符号: {data.get('empty_symbols')}")
        return True
    else:
        print(f"❌ 未正确处理错误")
        return False


def test_valid_correlation():
    """测试正常的相关性分析"""
    print("\n" + "="*60)
    print(" 测试 2: 使用有效符号 (应该成功)")
    print("="*60)
    
    payload = {
        "symbols": ["USDCNY=X", "DX-Y.NYB", "GC=F"]
    }
    
    response = requests.post(f"{BASE_URL}/metrics/correlation/", json=payload)
    print(f"状态码: {response.status_code}")
    
    if response.status_code == 200:
        data = response.json()
        print(f"✅ 相关性分析成功")
        print(f"符号: {data.get('symbols')}")
        print(f"数据点: {data.get('data_points')}")
        
        # 显示部分相关性
        if data.get('correlation_matrix'):
            print(f"\n相关性矩阵（部分）:")
            for row in data['correlation_matrix'][:2]:
                symbol = row['symbol']
                corrs = row['correlations']
                print(f"  {symbol}:")
                for other_symbol, value in list(corrs.items())[:3]:
                    print(f"    vs {other_symbol}: {value:.4f}")
        return True
    else:
        print(f"❌ 分析失败")
        print(f"响应: {response.json()}")
        return False


def test_only_xauusd():
    """测试只选择 XAUUSD=X"""
    print("\n" + "="*60)
    print(" 测试 3: 只选择 XAUUSD=X (应该返回错误)")
    print("="*60)
    
    payload = {
        "symbols": ["XAUUSD=X"]
    }
    
    response = requests.post(f"{BASE_URL}/metrics/correlation/", json=payload)
    print(f"状态码: {response.status_code}")
    data = response.json()
    
    if response.status_code in [400, 404]:
        print(f"✅ 正确识别无效符号")
        print(f"错误: {data.get('error')}")
        return True
    else:
        print(f"❌ 未正确处理")
        return False


def test_symbols_list():
    """测试符号列表不包含 XAUUSD=X"""
    print("\n" + "="*60)
    print(" 测试 4: 符号列表 (XAUUSD=X 应该被过滤)")
    print("="*60)
    
    response = requests.get(f"{BASE_URL}/symbols/")
    print(f"状态码: {response.status_code}")
    
    if response.status_code == 200:
        data = response.json()
        symbols = [s['symbol'] for s in data.get('symbols', [])]
        
        print(f"可用符号数量: {len(symbols)}")
        print(f"符号列表: {', '.join(symbols)}")
        
        if 'XAUUSD=X' not in symbols:
            print(f"✅ XAUUSD=X 已被正确过滤")
            return True
        else:
            print(f"❌ XAUUSD=X 仍在列表中")
            return False
    else:
        print(f"❌ 获取列表失败")
        return False


def main():
    """运行所有测试"""
    print("="*60)
    print(" 相关性分析修复测试")
    print("="*60)
    print("测试目标: 验证 XAUUSD=X 错误处理")
    
    tests = [
        ("XAUUSD=X 错误处理", test_xauusd_error_handling),
        ("正常相关性分析", test_valid_correlation),
        ("只选XAUUSD=X", test_only_xauusd),
        ("符号列表过滤", test_symbols_list),
    ]
    
    results = {}
    for name, test_func in tests:
        try:
            results[name] = test_func()
        except Exception as e:
            print(f"\n❌ 测试出错: {str(e)}")
            results[name] = False
    
    # 汇总
    print("\n" + "="*60)
    print(" 测试结果汇总")
    print("="*60)
    
    for name, passed in results.items():
        status = "✅ 通过" if passed else "❌ 失败"
        print(f"{name}: {status}")
    
    total = len(results)
    passed = sum(results.values())
    print(f"\n总计: {passed}/{total} 通过")
    
    if passed == total:
        print("\n🎉 所有测试通过！XAUUSD=X 问题已修复！")
    else:
        print("\n⚠️  部分测试失败，需要进一步检查")


if __name__ == "__main__":
    main()
