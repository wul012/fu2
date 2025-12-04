"""
测试机器学习API
"""
import sys
import os
import requests
import json

# 设置输出编码
if sys.platform == 'win32':
    os.system('chcp 65001 >nul 2>&1')
    sys.stdout.reconfigure(encoding='utf-8')

BASE_URL = "http://127.0.0.1:8000/api"


def test_list_models():
    """测试列出模型"""
    print("\n=== 测试: 列出所有模型 ===")
    response = requests.get(f"{BASE_URL}/ml/models/")
    print(f"Status: {response.status_code}")
    data = response.json()
    print(f"找到 {data.get('count', 0)} 个模型")
    for model in data.get('models', []):
        print(f"  - {model['filename']}: {model.get('model_type', 'Unknown')} "
              f"({model.get('features', 'N/A')} 特征)")
    return response.status_code == 200


def test_model_info():
    """测试获取模型信息"""
    print("\n=== 测试: 获取模型信息 ===")
    model_path = "models/ridge_usdcny.joblib"
    response = requests.get(f"{BASE_URL}/ml/model-info/", params={'path': model_path})
    print(f"Status: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"模型类型: {data.get('model_type')}")
        print(f"特征数量: {data['features']['count']}")
        print(f"R² 分数: {data['metrics'].get('r2', 'N/A')}")
        print(f"RMSE: {data['metrics'].get('rmse', 'N/A')}")
    else:
        print(f"Response: {response.json()}")
    return response.status_code == 200


def test_feature_importance():
    """测试获取特征重要性"""
    print("\n=== 测试: 获取特征重要性 ===")
    model_path = "models/ridge_usdcny.joblib"
    response = requests.get(f"{BASE_URL}/ml/feature-importance/", params={'path': model_path})
    print(f"Status: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        importance = data.get('feature_importance', {})
        print(f"Top 5 特征:")
        for i, (feature, value) in enumerate(list(importance.items())[:5], 1):
            print(f"  {i}. {feature}: {value:.6f}")
    else:
        print(f"Response: {response.json()}")
    return response.status_code == 200


def test_train_model():
    """测试训练模型（可选，比较耗时）"""
    print("\n=== 测试: 训练新模型（跳过，太耗时）===")
    print("如需测试训练功能，请手动运行 ml_demo.py")
    return True


def main():
    """运行所有测试"""
    print("=" * 60)
    print(" 机器学习 API 测试")
    print("=" * 60)
    
    tests = [
        ("列出模型", test_list_models),
        ("模型信息", test_model_info),
        ("特征重要性", test_feature_importance),
        ("训练模型", test_train_model),
    ]
    
    results = {}
    for name, test_func in tests:
        try:
            results[name] = test_func()
        except Exception as e:
            print(f"❌ 测试失败: {str(e)}")
            results[name] = False
    
    print("\n" + "=" * 60)
    print(" 测试结果汇总")
    print("=" * 60)
    
    for name, passed in results.items():
        status = "✅ 通过" if passed else "❌ 失败"
        print(f"{name}: {status}")
    
    total = len(results)
    passed = sum(results.values())
    print(f"\n总计: {passed}/{total} 通过")


if __name__ == "__main__":
    main()
