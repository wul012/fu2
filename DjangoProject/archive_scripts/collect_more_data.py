"""
批量采集金融和宏观数据脚本
运行前确保 Django 服务器正在运行
"""
import sys
import os
import requests
import time
from datetime import datetime, timedelta

# 设置输出编码为UTF-8
if sys.platform == 'win32':
    os.system('chcp 65001 >nul 2>&1')
    sys.stdout.reconfigure(encoding='utf-8')

BASE_URL = "http://127.0.0.1:8000/api"

def collect_yfinance_data():
    """采集 Yahoo Finance 数据"""
    print("\n" + "="*60)
    print("第一步：采集 Yahoo Finance 金融数据")
    print("="*60)
    
    # 计算日期范围（最近1年）
    end_date = datetime.now()
    start_date = end_date - timedelta(days=365)
    
    symbols_to_collect = [
        ('GC=F', '黄金期货'),
        ('CL=F', '原油期货'),
        ('EURUSD=X', '欧元/美元'),
        ('GBPUSD=X', '英镑/美元'),
        ('XAUUSD=X', '黄金/美元'),  # 再试一次
    ]
    
    results = []
    
    for symbol, name in symbols_to_collect:
        print(f"\n正在采集: {name} ({symbol})...")
        
        payload = {
            "source_type": "yfinance",
            "parameters": {
                "symbols": [symbol],
                "start_date": start_date.strftime('%Y-%m-%d'),
                "end_date": end_date.strftime('%Y-%m-%d')
            }
        }
        
        try:
            response = requests.post(f"{BASE_URL}/collect/", json=payload, timeout=60)
            data = response.json()
            
            if response.status_code in [200, 201]:
                print(f"✅ 成功: {data.get('records_processed', 0)} 条记录")
                results.append({
                    'symbol': symbol,
                    'name': name,
                    'status': 'success',
                    'records': data.get('records_processed', 0)
                })
            else:
                print(f"❌ 失败: {data.get('message', 'Unknown error')}")
                results.append({
                    'symbol': symbol,
                    'name': name,
                    'status': 'failed',
                    'records': 0
                })
        except Exception as e:
            print(f"❌ 错误: {str(e)}")
            results.append({
                'symbol': symbol,
                'name': name,
                'status': 'error',
                'records': 0
            })
        
        # 延迟避免请求过快
        time.sleep(2)
    
    return results


def collect_worldbank_data():
    """采集 World Bank 宏观数据"""
    print("\n" + "="*60)
    print("第二步：采集 World Bank 宏观经济数据")
    print("="*60)
    
    countries = [
        ('USA', '美国'),
        ('CHN', '中国'),
    ]
    
    indicators = [
        'NY.GDP.MKTP.KD.ZG',  # GDP增长率
        'FP.CPI.TOTL.ZG',      # CPI通胀率
        'SL.UEM.TOTL.ZS',      # 失业率
    ]
    
    results = []
    
    for country_code, country_name in countries:
        print(f"\n正在采集: {country_name} ({country_code})...")
        
        payload = {
            "source_type": "worldbank",
            "parameters": {
                "country_code": country_code,
                "indicators": indicators,
                "start_year": 2010,
                "end_year": 2023
            }
        }
        
        try:
            response = requests.post(f"{BASE_URL}/collect/", json=payload, timeout=60)
            data = response.json()
            
            if response.status_code in [200, 201]:
                print(f"✅ 成功: {data.get('records_processed', 0)} 条记录")
                results.append({
                    'country': country_name,
                    'status': 'success',
                    'records': data.get('records_processed', 0)
                })
            else:
                print(f"❌ 失败: {data.get('message', 'Unknown error')}")
                results.append({
                    'country': country_name,
                    'status': 'failed',
                    'records': 0
                })
        except Exception as e:
            print(f"❌ 错误: {str(e)}")
            results.append({
                'country': country_name,
                'status': 'error',
                'records': 0
            })
        
        time.sleep(2)
    
    return results


def print_summary(yf_results, wb_results):
    """打印采集汇总"""
    print("\n" + "="*60)
    print("数据采集汇总")
    print("="*60)
    
    print("\n【Yahoo Finance 金融数据】")
    total_yf = 0
    for result in yf_results:
        status_icon = "✅" if result['status'] == 'success' else "❌"
        print(f"{status_icon} {result['name']:15s} {result['symbol']:12s} : {result['records']:4d} 条")
        if result['status'] == 'success':
            total_yf += result['records']
    
    print(f"\n小计: {total_yf} 条记录")
    
    print("\n【World Bank 宏观数据】")
    total_wb = 0
    for result in wb_results:
        status_icon = "✅" if result['status'] == 'success' else "❌"
        print(f"{status_icon} {result['country']:10s} : {result['records']:4d} 条")
        if result['status'] == 'success':
            total_wb += result['records']
    
    print(f"\n小计: {total_wb} 条记录")
    
    print("\n" + "="*60)
    print(f"总计采集: {total_yf + total_wb} 条记录")
    print("="*60)


def main():
    """主函数"""
    print("=" * 60)
    print(" FinLab 数据采集工具")
    print("=" * 60)
    print(f"开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # 检查服务器连接
    try:
        response = requests.get(f"{BASE_URL}/health/", timeout=5)
        if response.status_code == 200:
            print("✅ Django 服务器连接正常")
        else:
            print("❌ Django 服务器响应异常")
            return
    except Exception as e:
        print(f"❌ 无法连接到 Django 服务器: {str(e)}")
        print("请确保服务器正在运行: python manage.py runserver 8000")
        return
    
    # 采集数据
    start_time = time.time()
    
    yf_results = collect_yfinance_data()
    wb_results = collect_worldbank_data()
    
    # 打印汇总
    print_summary(yf_results, wb_results)
    
    elapsed_time = time.time() - start_time
    print(f"\n总耗时: {elapsed_time:.1f} 秒")
    print(f"结束时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    print("\n✨ 数据采集完成！现在可以进行多维度分析了。")


if __name__ == "__main__":
    main()
