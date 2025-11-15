# FinLab API 文档

宏观指标-汇率/黄金联动分析与预测系统后端API

## 基础信息

- **Base URL**: `http://127.0.0.1:8000/api/`
- **数据格式**: JSON
- **认证**: 暂无（开发模式）

## API 端点

### 1. 健康检查

```http
GET /api/health/
```

**响应**:
```json
{
  "ok": true,
  "service": "finlab-api",
  "message": "healthy"
}
```

### 2. 数据采集

#### 2.1 采集 Yahoo Finance 数据

```http
POST /api/collect/
Content-Type: application/json

{
  "source_type": "yfinance",
  "parameters": {
    "symbols": ["USDCNY=X", "XAUUSD=X", "DX-Y.NYB"],
    "start_date": "2023-01-01",
    "end_date": "2024-12-31"
  }
}
```

**可用符号**:
- `USDCNY=X` - 美元/人民币汇率
- `XAUUSD=X` - 黄金/美元
- `DX-Y.NYB` - 美元指数
- `GC=F` - 黄金期货
- `CL=F` - 原油期货

**响应**:
```json
{
  "status": "success",
  "task_id": 1,
  "records_processed": 365,
  "log": "USDCNY=X: 365 records\nXAUUSD=X: 365 records..."
}
```

#### 2.2 采集 World Bank 数据

```http
POST /api/collect/
Content-Type: application/json

{
  "source_type": "worldbank",
  "parameters": {
    "country_code": "USA",
    "indicators": ["NY.GDP.MKTP.KD.ZG", "FP.CPI.TOTL.ZG"],
    "start_year": 2010,
    "end_year": 2023
  }
}
```

**可用指标**:
- `NY.GDP.MKTP.KD.ZG` - GDP增长率
- `FP.CPI.TOTL.ZG` - CPI通胀率
- `SL.UEM.TOTL.ZS` - 失业率
- `NY.GDP.MKTP.CD` - GDP(当前美元)

### 3. 数据查询

#### 3.1 获取可用符号列表

```http
GET /api/symbols/
```

**响应**:
```json
{
  "symbols": [
    {
      "symbol": "USDCNY=X",
      "name": "美元/人民币",
      "category": "fx",
      "data_count": 365,
      "start_date": "2023-01-01",
      "end_date": "2024-12-31",
      "last_updated": "2024-11-13T10:00:00Z"
    }
  ]
}
```

#### 3.2 查询时序数据

```http
GET /api/timeseries/?symbol=USDCNY=X&start_date=2024-01-01&end_date=2024-12-31
```

**响应**:
```json
{
  "symbol": "USDCNY=X",
  "name": "美元/人民币",
  "indicator": "美元/人民币",
  "category": "fx",
  "count": 365,
  "data": [
    {
      "date": "2024-01-01",
      "value": "7.1234",
      "open_value": "7.1100",
      "high_value": "7.1300",
      "low_value": "7.1050",
      "close_value": "7.1234",
      "volume": 1000000
    }
  ]
}
```

### 4. 分析功能

#### 4.1 计算相关性矩阵

```http
POST /api/metrics/correlation/
Content-Type: application/json

{
  "symbols": ["USDCNY=X", "XAUUSD=X", "DX-Y.NYB"],
  "start_date": "2023-01-01",
  "end_date": "2024-12-31"
}
```

**响应**:
```json
{
  "symbols": ["USDCNY=X", "XAUUSD=X", "DX-Y.NYB"],
  "correlation_matrix": [
    {
      "symbol": "USDCNY=X",
      "correlations": {
        "USDCNY=X": 1.0,
        "XAUUSD=X": -0.65,
        "DX-Y.NYB": 0.82
      }
    }
  ],
  "data_points": 365
}
```

### 5. RESTful 资源管理

#### 5.1 数据源

```http
GET    /api/sources/           # 列表
GET    /api/sources/{id}/      # 详情
POST   /api/sources/           # 创建
PUT    /api/sources/{id}/      # 更新
DELETE /api/sources/{id}/      # 删除
```

#### 5.2 指标

```http
GET    /api/indicators/        # 列表（支持过滤: ?category=fx&source=Yahoo Finance）
GET    /api/indicators/{id}/   # 详情
```

#### 5.3 时间序列

```http
GET    /api/series/            # 列表（支持过滤: ?symbol=USD）
GET    /api/series/{id}/       # 详情
GET    /api/series/{id}/data/  # 获取数据点（支持日期过滤）
```

#### 5.4 ETL任务

```http
GET    /api/etl-runs/          # 任务列表（支持过滤: ?task_type=collect&status=success）
GET    /api/etl-runs/{id}/     # 任务详情
```

## 使用示例

### Python (requests)

```python
import requests

# 采集数据
response = requests.post('http://127.0.0.1:8000/api/collect/', json={
    "source_type": "yfinance",
    "parameters": {
        "symbols": ["USDCNY=X", "XAUUSD=X"],
        "start_date": "2024-01-01",
        "end_date": "2024-12-31"
    }
})
print(response.json())

# 查询数据
response = requests.get('http://127.0.0.1:8000/api/timeseries/', params={
    'symbol': 'USDCNY=X',
    'start_date': '2024-01-01'
})
data = response.json()
```

### cURL

```bash
# 采集数据
curl -X POST http://127.0.0.1:8000/api/collect/ \
  -H "Content-Type: application/json" \
  -d '{
    "source_type": "yfinance",
    "parameters": {
      "symbols": ["USDCNY=X"],
      "start_date": "2024-01-01",
      "end_date": "2024-12-31"
    }
  }'

# 查询数据
curl "http://127.0.0.1:8000/api/timeseries/?symbol=USDCNY=X"
```

### JavaScript (axios)

```javascript
// 采集数据
const response = await axios.post('http://127.0.0.1:8000/api/collect/', {
  source_type: 'yfinance',
  parameters: {
    symbols: ['USDCNY=X', 'XAUUSD=X'],
    start_date: '2024-01-01',
    end_date: '2024-12-31'
  }
});

// 查询数据
const data = await axios.get('http://127.0.0.1:8000/api/timeseries/', {
  params: {
    symbol: 'USDCNY=X',
    start_date: '2024-01-01'
  }
});
```

## 错误码

- `200` - 成功
- `201` - 创建成功
- `400` - 请求参数错误
- `404` - 资源不存在
- `500` - 服务器错误

## 下一步

- [ ] 实现用户认证（JWT）
- [ ] 添加机器学习模型训练接口
- [ ] 添加预测接口
- [ ] 添加数据导出接口
- [ ] 添加定时任务调度
