"""
测试 PDF 报告生成功能
运行此脚本前请确保：
1. Django 服务器正在运行 (python manage.py runserver 8000)
2. 数据库中有数据
"""
import requests
import json

BASE_URL = 'http://127.0.0.1:8000/api'


def test_generate_pdf_report():
    """测试生成 PDF 报告"""
    print("=" * 60)
    print("测试 PDF 报告生成")
    print("=" * 60)
    
    # 首先获取可用的符号
    print("\n1. 获取可用符号...")
    response = requests.get(f'{BASE_URL}/symbols/')
    if response.status_code != 200:
        print(f"❌ 获取符号失败: {response.status_code}")
        return
    
    symbols_data = response.json()
    symbols = symbols_data.get('symbols', [])
    
    if not symbols:
        print("❌ 没有可用的数据符号，请先采集数据")
        return
    
    print(f"✅ 找到 {len(symbols)} 个数据系列")
    for s in symbols[:5]:
        print(f"   - {s['symbol']}: {s['name']} ({s['data_count']} 条记录)")
    
    # 选择第一个符号生成报告
    test_symbol = symbols[0]['symbol']
    print(f"\n2. 为 {test_symbol} 生成 PDF 报告...")
    
    report_data = {
        'symbol': test_symbol,
        'include_charts': True,
        'include_statistics': True
    }
    
    print(f"   请求参数: {json.dumps(report_data, indent=2)}")
    
    response = requests.post(
        f'{BASE_URL}/export/report/',
        json=report_data,
        timeout=120  # 2分钟超时
    )
    
    if response.status_code != 200:
        print(f"❌ 生成报告失败: {response.status_code}")
        print(f"   错误信息: {response.text}")
        return
    
    result = response.json()
    print("✅ 报告生成成功!")
    print(f"   文件名: {result['file_name']}")
    print(f"   文件大小: {result['file_size'] / 1024:.2f} KB")
    print(f"   文件路径: {result['file_path']}")
    print(f"   下载链接: http://127.0.0.1:8000{result['file_url']}")
    
    # 测试下载
    print("\n3. 测试下载报告...")
    download_url = f"http://127.0.0.1:8000{result['file_url']}"
    download_response = requests.get(download_url)
    
    if download_response.status_code == 200:
        print("✅ 报告可以正常下载")
        print(f"   实际下载大小: {len(download_response.content) / 1024:.2f} KB")
    else:
        print(f"❌ 下载失败: {download_response.status_code}")
    
    return result


def test_list_exports():
    """测试导出记录列表"""
    print("\n" + "=" * 60)
    print("测试导出记录列表")
    print("=" * 60)
    
    response = requests.get(f'{BASE_URL}/export/list/')
    if response.status_code != 200:
        print(f"❌ 获取列表失败: {response.status_code}")
        return
    
    data = response.json()
    exports = data.get('exports', [])
    
    print(f"✅ 找到 {data.get('count', 0)} 条导出记录")
    
    # 显示 PDF 报告记录
    pdf_exports = [e for e in exports if e['export_type'] == 'pdf']
    print(f"\n   其中 PDF 报告: {len(pdf_exports)} 个")
    
    for exp in pdf_exports[:3]:
        print(f"   - {exp['file_name']}")
        print(f"     大小: {exp['file_size'] / 1024:.2f} KB")
        print(f"     创建: {exp['created_at']}")


def test_report_with_date_range():
    """测试带日期范围的报告生成"""
    print("\n" + "=" * 60)
    print("测试带日期范围的报告生成")
    print("=" * 60)
    
    # 获取符号
    response = requests.get(f'{BASE_URL}/symbols/')
    symbols = response.json().get('symbols', [])
    
    if not symbols:
        print("❌ 没有可用的数据符号")
        return
    
    test_symbol = symbols[0]['symbol']
    print(f"\n为 {test_symbol} 生成指定日期范围的报告...")
    
    report_data = {
        'symbol': test_symbol,
        'start_date': '2024-01-01',
        'end_date': '2024-12-31',
        'include_charts': True,
        'include_statistics': True
    }
    
    print(f"   日期范围: {report_data['start_date']} 至 {report_data['end_date']}")
    
    response = requests.post(
        f'{BASE_URL}/export/report/',
        json=report_data,
        timeout=120
    )
    
    if response.status_code == 200:
        result = response.json()
        print("✅ 报告生成成功!")
        print(f"   文件名: {result['file_name']}")
    else:
        # 可能是日期范围内没有数据
        error = response.json().get('error', '未知错误')
        print(f"⚠️  生成失败: {error}")
        print("   (这可能是因为指定日期范围内没有数据)")


def main():
    """运行所有测试"""
    print("\n" + "🚀 " + "=" * 58)
    print("PDF 报告生成功能测试")
    print("=" * 60 + "\n")
    
    try:
        # 测试1: 基础报告生成
        result = test_generate_pdf_report()
        
        # 测试2: 导出记录列表
        test_list_exports()
        
        # 测试3: 带日期范围的报告
        test_report_with_date_range()
        
        print("\n" + "=" * 60)
        print("✅ 所有测试完成!")
        print("=" * 60)
        
        if result:
            print(f"\n💡 提示: 你可以在浏览器中访问以下链接查看报告:")
            print(f"   http://127.0.0.1:8000{result['file_url']}")
        
    except requests.exceptions.ConnectionError:
        print("\n❌ 错误: 无法连接到服务器")
        print("   请确保 Django 服务器正在运行:")
        print("   python manage.py runserver 8000")
    except Exception as e:
        print(f"\n❌ 测试过程中发生错误: {str(e)}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    main()
