# FinLab 数据流转报告

> 生成时间: 2025-11-27
> 本报告详细说明数据在各模块中的存储、处理和流转方式

---

## 📊 数据库架构概览

### 核心表结构

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   DataSource    │     │    Indicator    │     │   TimeSeries    │
│   (数据源)      │────▶│    (指标)       │────▶│  (时间序列)     │
│                 │     │                 │     │                 │
│ - yfinance      │     │ - USDCNY=X      │     │ - symbol        │
│ - worldbank     │     │ - GC=F          │     │ - name          │
│ - fred          │     │ - DX-Y.NYB      │     │ - start_date    │
└─────────────────┘     └─────────────────┘     │ - end_date      │
                                                └────────┬────────┘
                                                         │
                                                         ▼
                                          ┌─────────────────────────┐
                                          │    TimeSeriesData       │
                                          │    (时序数据点)         │
                                          │                         │
                                          │ - series (外键)         │
                                          │ - date                  │
                                          │ - value (收盘价)        │
                                          │ - open_value            │
                                          │ - high_value            │
                                          │ - low_value             │
                                          │ - close_value           │
                                          │ - volume                │
                                          └─────────────────────────┘
```

### 表关系说明

| 表名 | 作用 | 关键字段 |
|------|------|----------|
| `data_sources` | 定义数据来源 | `source_type`: yfinance/worldbank |
| `indicators` | 指标元数据 | `code`, `category`: fx/commodity/index |
| `time_series` | 具体数据系列 | `symbol`: USDCNY=X, GC=F 等 |
| `time_series_data` | **所有时序数据点** | `series_id` 区分不同数据 |

---

## 🔄 数据如何区分？

### 关键：`series_id` 外键

所有数据确实存在 **同一张表** (`time_series_data`)，但通过 `series_id` 区分：

```sql
-- 示例：查询美元/人民币数据
SELECT * FROM time_series_data 
WHERE series_id = (
    SELECT id FROM time_series WHERE symbol = 'USDCNY=X'
)
ORDER BY date DESC;

-- 示例：查询黄金期货数据  
SELECT * FROM time_series_data
WHERE series_id = (
    SELECT id FROM time_series WHERE symbol = 'GC=F'
)
ORDER BY date DESC;
```

### Django ORM 查询方式

```python
# 获取美元/人民币的所有数据
usdcny_series = TimeSeries.objects.get(symbol='USDCNY=X')
usdcny_data = usdcny_series.data_points.all()

# 获取黄金期货的所有数据
gold_series = TimeSeries.objects.get(symbol='GC=F')
gold_data = gold_series.data_points.all()

# 按日期范围筛选
from datetime import date
data = TimeSeriesData.objects.filter(
    series__symbol='USDCNY=X',
    date__gte=date(2025, 1, 1),
    date__lte=date(2025, 11, 26)
)
```

---

## 📥 模块1: 数据采集 (DataCollect)

### 数据流向

```
Yahoo Finance API / World Bank API
            │
            ▼
    ┌───────────────┐
    │  collectors.py │  ← 数据采集器
    └───────┬───────┘
            │
            ▼
    ┌───────────────┐
    │   Indicator   │  ← 创建/更新指标
    └───────┬───────┘
            │
            ▼
    ┌───────────────┐
    │  TimeSeries   │  ← 创建/更新序列
    └───────┬───────┘
            │
            ▼
    ┌───────────────────┐
    │  TimeSeriesData   │  ← 存储数据点
    └───────────────────┘
```

### 代码示例 (collectors.py)

```python
def collect_yahoo_finance(symbol, start_date, end_date):
    # 1. 下载数据
    df = yf.download(symbol, start=start_date, end=end_date)
    
    # 2. 查找或创建 TimeSeries
    series, created = TimeSeries.objects.get_or_create(
        symbol=symbol,
        defaults={'name': get_symbol_name(symbol)}
    )
    
    # 3. 批量插入数据点
    for date, row in df.iterrows():
        TimeSeriesData.objects.update_or_create(
            series=series,
            date=date,
            defaults={
                'value': row['Close'],
                'open_value': row['Open'],
                'high_value': row['High'],
                'low_value': row['Low'],
                'close_value': row['Close'],
                'volume': row['Volume']
            }
        )
```

---

## 📈 模块2: 数据可视化 (Visualization)

### 数据流向

```
前端请求: GET /api/timeseries/?symbol=USDCNY=X&start=2025-01-01
            │
            ▼
    ┌───────────────┐
    │   views.py    │  ← API 视图
    └───────┬───────┘
            │
            ▼
    SELECT * FROM time_series_data
    WHERE series_id = ? AND date BETWEEN ? AND ?
            │
            ▼
    ┌───────────────┐
    │   JSON响应    │  ← 返回前端
    └───────────────┘
            │
            ▼
    ┌───────────────┐
    │   ECharts     │  ← K线图/折线图
    └───────────────┘
```

---

## 🧊 模块3: 3D数据魔方 (DataCube)

### 数据流向

```
前端请求: GET /api/cube/3d-data/?days=30
            │
            ▼
    ┌───────────────────────────────────┐
    │  views.py (get_3d_cube_data)      │
    │                                   │
    │  1. 获取所有活跃的 TimeSeries     │
    │  2. 按日期聚合数据                │
    │  3. 计算涨跌幅                    │
    └───────────────┬───────────────────┘
                    │
                    ▼
    ┌───────────────────────────────────┐
    │  返回结构:                        │
    │  {                                │
    │    symbols: [{symbol, name}, ...],│
    │    dates: ['2025-01-01', ...],    │
    │    data: [                        │
    │      [{date, value, change}, ...] │  ← 每个 symbol 的数据
    │    ]                              │
    │  }                                │
    └───────────────┬───────────────────┘
                    │
                    ▼
    ┌───────────────────────────────────┐
    │  Three.js 3D 渲染                 │
    │  - X轴: 时间                      │
    │  - Y轴: 货币对                    │
    │  - Z轴: 涨跌幅                    │
    └───────────────────────────────────┘
```

### 数据区分逻辑

```python
def get_3d_cube_data(request):
    days = int(request.GET.get('days', 30))
    
    # 获取所有活跃的数据系列
    series_list = TimeSeries.objects.filter(is_active=True)
    
    result = {
        'symbols': [],
        'dates': [],
        'data': []
    }
    
    for series in series_list:
        # 每个 series 单独查询其数据点
        data_points = TimeSeriesData.objects.filter(
            series=series,  # ← 通过外键区分
            date__gte=start_date
        ).order_by('date')
        
        symbol_data = []
        for point in data_points:
            symbol_data.append({
                'date': point.date,
                'value': point.value,
                'change_pct': calculate_change(...)
            })
        
        result['data'].append(symbol_data)
    
    return JsonResponse(result)
```

---

## 🤖 模块4: AI智能分析

### 数据流向

```
前端请求: POST /api/ai/analyze/
{
  symbols: [...],
  summary: {avg_change, volatility, ...}
}
            │
            ▼
    ┌───────────────────────────────────┐
    │  ai_analysis.py                   │
    │                                   │
    │  1. 接收前端计算好的统计数据      │
    │  2. 构建提示词                    │
    │  3. 调用 Claude API               │
    │  4. 保存对话记录到 Markdown       │
    └───────────────┬───────────────────┘
                    │
                    ▼
    ┌───────────────────────────────────┐
    │  ai_chat_logs/chat_2025-11-26.md  │
    └───────────────────────────────────┘
```

### 数据来源

AI 分析的数据**不是直接从数据库读取**，而是：
1. 前端从 3D 魔方数据计算统计值
2. 发送到后端 AI 接口
3. AI 根据统计值生成分析

---

## 📊 模块5: 相关性分析 (Analysis)

### 数据流向

```
前端请求: POST /api/metrics/correlation/
{
  symbols: ['USDCNY=X', 'GC=F', 'DX-Y.NYB']
}
            │
            ▼
    ┌───────────────────────────────────┐
    │  views.py (calculate_correlation) │
    │                                   │
    │  1. 分别查询每个 symbol 的数据    │
    │  2. 对齐日期                      │
    │  3. 计算 Pearson 相关系数         │
    └───────────────────────────────────┘
            │
            ▼
    返回相关性矩阵:
    {
      'USDCNY=X': {'GC=F': -0.35, 'DX-Y.NYB': 0.82},
      'GC=F': {'USDCNY=X': -0.35, 'DX-Y.NYB': -0.45},
      ...
    }
```

### 核心查询代码

```python
def calculate_correlation(symbols, start_date, end_date):
    data_dict = {}
    
    for symbol in symbols:
        # 每个 symbol 单独查询
        series = TimeSeries.objects.get(symbol=symbol)
        data = TimeSeriesData.objects.filter(
            series=series,
            date__range=(start_date, end_date)
        ).values('date', 'value')
        
        data_dict[symbol] = pd.DataFrame(data)
    
    # 合并并计算相关性
    merged = pd.concat([df.set_index('date') for df in data_dict.values()], axis=1)
    correlation_matrix = merged.corr()
    
    return correlation_matrix
```

---

## 🤖 模块6: 机器学习 (ML)

### 数据流向

```
前端请求: POST /api/ml/train/
{
  symbol: 'USDCNY=X',
  model_type: 'ridge',
  features: ['lag_1', 'ma_5', 'volatility']
}
            │
            ▼
    ┌───────────────────────────────────┐
    │  ml_views.py (train_ml_model)     │
    │                                   │
    │  1. 查询该 symbol 的历史数据      │
    │  2. 特征工程（计算指标）          │
    │  3. 训练 sklearn 模型             │
    │  4. 保存模型到 ml_models/         │
    └───────────────────────────────────┘
```

### 数据预处理

```python
def prepare_ml_data(symbol):
    # 1. 获取原始数据
    series = TimeSeries.objects.get(symbol=symbol)
    data = TimeSeriesData.objects.filter(series=series).order_by('date')
    
    df = pd.DataFrame(list(data.values('date', 'value')))
    
    # 2. 特征工程
    df['lag_1'] = df['value'].shift(1)
    df['lag_5'] = df['value'].shift(5)
    df['ma_5'] = df['value'].rolling(5).mean()
    df['ma_20'] = df['value'].rolling(20).mean()
    df['volatility'] = df['value'].rolling(10).std()
    
    # 3. 目标变量
    df['target'] = df['value'].shift(-1)  # 预测下一天
    
    return df.dropna()
```

---

## 🧠 模块7: 深度学习 (DL)

### 数据流向

```
前端请求: POST /api/dl/train/
{
  symbols: ['USDCNY=X'],
  model_type: 'lstm',
  sequence_length: 20
}
            │
            ▼
    ┌───────────────────────────────────┐
    │  deep_learning/trainer.py         │
    │                                   │
    │  1. 查询数据                      │
    │  2. 构建序列数据集                │
    │  3. PyTorch LSTM 训练             │
    │  4. 保存模型到 dl_models/         │
    └───────────────────────────────────┘
```

### 序列数据构建

```python
def build_sequences(symbol, sequence_length=20):
    # 1. 获取数据
    series = TimeSeries.objects.get(symbol=symbol)
    data = TimeSeriesData.objects.filter(series=series).order_by('date')
    
    values = [float(d.value) for d in data]
    
    # 2. 构建滑动窗口序列
    X, y = [], []
    for i in range(len(values) - sequence_length):
        X.append(values[i:i+sequence_length])  # 前20天
        y.append(1 if values[i+sequence_length] > values[i+sequence_length-1] else 0)  # 涨/跌
    
    return torch.tensor(X), torch.tensor(y)
```

---

## 📋 总结

### 数据存储

| 问题 | 答案 |
|------|------|
| 数据存在哪？ | 全部存在 `time_series_data` 表 |
| 如何区分？ | 通过 `series_id` 外键关联不同的 `TimeSeries` |
| 每个 symbol 一张表？ | 否，共用一张表，用外键区分 |

### 各模块数据来源

| 模块 | 数据来源 | 区分方式 |
|------|----------|----------|
| 数据采集 | Yahoo/WorldBank API | 按 symbol 存入不同 series |
| 可视化 | `TimeSeriesData` | 按 series_id 筛选 |
| 3D魔方 | `TimeSeriesData` | 遍历所有 series |
| AI分析 | 前端计算的统计值 | 不直接查数据库 |
| 相关性 | `TimeSeriesData` | 分别查询后合并 |
| ML/DL | `TimeSeriesData` | 按 symbol 查询后处理 |

### 数据流转图

```
          ┌─────────────────────────────────────────────────────┐
          │                    数据采集                         │
          │  Yahoo Finance / World Bank → time_series_data     │
          └──────────────────────────┬──────────────────────────┘
                                     │
         ┌───────────────────────────┼───────────────────────────┐
         │                           │                           │
         ▼                           ▼                           ▼
  ┌─────────────┐           ┌─────────────┐           ┌─────────────┐
  │  可视化     │           │  3D魔方     │           │  相关性     │
  │ (ECharts)   │           │ (Three.js)  │           │  (热力图)   │
  └─────────────┘           └──────┬──────┘           └─────────────┘
                                   │
                                   ▼
                           ┌─────────────┐
                           │  AI 分析    │
                           │  (Claude)   │
                           └─────────────┘
         │                           │
         ▼                           ▼
  ┌─────────────┐           ┌─────────────┐
  │  ML 训练    │           │  DL 训练    │
  │ (sklearn)   │           │ (PyTorch)   │
  └─────────────┘           └─────────────┘
```

---

*报告生成完成*
