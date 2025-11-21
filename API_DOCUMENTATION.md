# FinLab API 完整文档

## 基础信息

**Base URL**: `http://127.0.0.1:8000/api`  
**协议**: HTTP/HTTPS  
**数据格式**: JSON  
**字符编码**: UTF-8

---

## 目录

1. [数据采集接口](#数据采集接口)
2. [数据查询接口](#数据查询接口)
3. [统计分析接口](#统计分析接口)
4. [模型训练接口](#模型训练接口)
5. [报告生成接口](#报告生成接口)
6. [系统管理接口](#系统管理接口)

---

## 1. 数据采集接口

### 1.1 采集最新数据

**接口**: `POST /api/data/fetch-latest/`

**描述**: 从数据源采集最新的金融数据

**请求参数**:
```json
{
  "symbols": ["USDCNY=X", "GC=F", "DX-Y.NYB"],
  "days": 30
}
```

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| symbols | array | 否 | 货币对列表，不传则采集所有 |
| days | int | 否 | 采集天数，默认30 |

**响应示例**:
```json
{
  "success": true,
  "message": "数据采集完成",
  "etl_run_id": 123,
  "records_inserted": 180,
  "records_updated": 20,
  "duration": 15.5
}
```

**错误响应**:
```json
{
  "success": false,
  "error": "数据源连接失败",
  "detail": "Network timeout"
}
```

### 1.2 获取ETL运行记录

**接口**: `GET /api/data/etl-runs/`

**描述**: 查询ETL运行历史记录

**查询参数**:
- `limit`: 返回数量限制，默认50
- `offset`: 偏移量，用于分页
- `status`: 状态筛选 (success/error/running)

**响应示例**:
```json
{
  "count": 150,
  "results": [
    {
      "id": 123,
      "run_type": "manual",
      "status": "success",
      "start_time": "2024-11-20T10:00:00Z",
      "end_time": "2024-11-20T10:00:15Z",
      "records_processed": 200,
      "records_inserted": 180,
      "records_updated": 20,
      "error_message": null
    }
  ]
}
```

### 1.3 清除时间序列数据

**接口**: `POST /api/data/clear-timeseries/`

**描述**: 清除指定货币对的时间序列数据

**请求参数**:
```json
{
  "symbols": ["USDCNY=X"],
  "start_date": "2024-01-01",
  "end_date": "2024-11-20"
}
```

**响应示例**:
```json
{
  "success": true,
  "deleted_count": 1500,
  "message": "已删除1500条记录"
}
```

---

## 2. 数据查询接口

### 2.1 查询时间序列数据

**接口**: `GET /api/data/timeseries/`

**描述**: 查询指定时间范围和货币对的时间序列数据

**查询参数**:
- `symbols`: 货币对列表，逗号分隔，如 `USDCNY=X,GC=F`
- `start_date`: 开始日期，格式 `YYYY-MM-DD`
- `end_date`: 结束日期，格式 `YYYY-MM-DD`
- `fields`: 返回字段，逗号分隔

**请求示例**:
```
GET /api/data/timeseries/?symbols=USDCNY=X,GC=F&start_date=2024-11-01&end_date=2024-11-20
```

**响应示例**:
```json
{
  "data": [
    {
      "symbol": "USDCNY=X",
      "symbol_name": "美元/人民币",
      "date": "2024-11-20",
      "open": 7.2300,
      "high": 7.2450,
      "low": 7.2250,
      "close": 7.2345,
      "volume": 12500000,
      "change_pct": 0.15
    }
  ],
  "count": 100
}
```

### 2.2 获取货币对列表

**接口**: `GET /api/symbols/`

**描述**: 获取系统中所有可用的货币对

**查询参数**:
- `is_active`: 是否只返回活跃货币对，默认true

**响应示例**:
```json
{
  "symbols": [
    {
      "id": 1,
      "symbol": "USDCNY=X",
      "name": "美元/人民币",
      "asset_type": "forex",
      "is_active": true
    },
    {
      "id": 2,
      "symbol": "GC=F",
      "name": "黄金期货",
      "asset_type": "commodity",
      "is_active": true
    }
  ]
}
```

### 2.3 获取3D魔方数据

**接口**: `GET /api/data/cube/`

**描述**: 获取用于3D可视化的数据

**查询参数**:
- `symbols`: 货币对列表
- `days`: 天数，默认30

**响应示例**:
```json
{
  "symbols": [
    {
      "id": 1,
      "symbol": "USDCNY=X",
      "name": "美元/人民币"
    }
  ],
  "dates": [
    "2024-10-21",
    "2024-10-22",
    "2024-10-23"
  ],
  "data": [
    [
      {
        "date": "2024-10-21",
        "open": 7.23,
        "close": 7.25,
        "high": 7.26,
        "low": 7.22,
        "volume": 12000000,
        "change_pct": 0.15
      }
    ]
  ]
}
```

---

## 3. 统计分析接口

### 3.1 获取实时统计

**接口**: `GET /api/data/realtime-stats/`

**描述**: 获取实时统计数据

**响应示例**:
```json
{
  "total_symbols": 6,
  "total_records": 15420,
  "last_update": "2024-11-20T10:30:00Z",
  "price_changes": [
    {
      "symbol": "USDCNY=X",
      "name": "美元/人民币",
      "current_price": 7.2345,
      "change_pct": 0.15,
      "trend": "up"
    }
  ],
  "top_gainers": [...],
  "top_losers": [...]
}
```

### 3.2 相关性分析

**接口**: `GET /api/data/correlation/`

**描述**: 计算多个货币对之间的相关性

**查询参数**:
- `symbols`: 货币对列表
- `start_date`: 开始日期
- `end_date`: 结束日期
- `method`: 相关性方法 (pearson/spearman)

**响应示例**:
```json
{
  "correlation_matrix": [
    [1.0, 0.75, -0.23],
    [0.75, 1.0, -0.15],
    [-0.23, -0.15, 1.0]
  ],
  "symbols": ["USDCNY=X", "GC=F", "DX-Y.NYB"],
  "method": "pearson"
}
```

---

## 4. 模型训练接口

### 4.1 训练模型

**接口**: `POST /api/models/train/`

**描述**: 训练机器学习模型

**请求参数**:
```json
{
  "symbols": ["USDCNY=X", "DX-Y.NYB", "GC=F"],
  "target_symbol": "USDCNY=X",
  "model_type": "ridge",
  "config": {
    "start_date": "2024-01-01",
    "end_date": "2024-11-20",
    "add_lags": true,
    "lags": [1, 2, 3, 5, 7],
    "add_rolling": true,
    "windows": [5, 10, 20],
    "rolling_features": ["mean", "std"],
    "add_pct_change": true,
    "pct_periods": [1, 5, 10],
    "add_technical": true,
    "add_date": true,
    "target_type": "continuous",
    "horizon": 1
  }
}
```

**参数说明**:

| 参数 | 类型 | 说明 |
|------|------|------|
| symbols | array | 输入特征的货币对 |
| target_symbol | string | 预测目标货币对 |
| model_type | string | 模型类型: ridge/lasso/rf |
| config.add_lags | bool | 是否添加滞后特征 |
| config.add_rolling | bool | 是否添加滚动窗口特征 |
| config.add_technical | bool | 是否添加技术指标 |

**响应示例**:
```json
{
  "success": true,
  "model_path": "models/ridge_USDCNYX_20241120_103045.joblib",
  "model_type": "ridge",
  "metrics": {
    "r2": 0.8245,
    "rmse": 0.0121,
    "mae": 0.0095
  },
  "features": {
    "count": 48,
    "names": ["close_lag_1", "close_lag_2", "..."]
  },
  "training_time": 5.2
}
```

### 4.2 获取模型列表

**接口**: `GET /api/models/`

**描述**: 获取已训练的模型列表

**响应示例**:
```json
{
  "models": [
    {
      "filename": "ridge_USDCNYX.joblib",
      "path": "models/ridge_USDCNYX.joblib",
      "model_type": "ridge",
      "features": 48,
      "metrics": {
        "r2": 0.8245,
        "rmse": 0.0121,
        "mae": 0.0095
      },
      "size": 4938,
      "created_at": "2024-11-20T10:30:45Z"
    }
  ]
}
```

### 4.3 获取模型详情

**接口**: `GET /api/models/info/`

**描述**: 获取指定模型的详细信息

**查询参数**:
- `path`: 模型文件路径

**响应示例**:
```json
{
  "model_type": "ridge",
  "filename": "ridge_USDCNYX.joblib",
  "features": {
    "count": 48,
    "names": ["close_lag_1", "close_lag_2", "..."]
  },
  "metrics": {
    "r2": 0.8245,
    "rmse": 0.0121,
    "mae": 0.0095
  },
  "size": 4938,
  "created_at": "2024-11-20T10:30:45Z"
}
```

### 4.4 模型预测

**接口**: `POST /api/models/predict/`

**描述**: 使用训练好的模型进行预测

**请求参数**:
```json
{
  "model_path": "models/ridge_USDCNYX.joblib",
  "symbol": "USDCNY=X"
}
```

**响应示例**:
```json
{
  "success": true,
  "prediction": 7.2500,
  "confidence": 0.85,
  "features_used": 48
}
```

### 4.5 删除模型

**接口**: `DELETE /api/models/delete/`

**描述**: 删除指定的模型文件

**请求参数**:
```json
{
  "path": "models/ridge_USDCNYX.joblib"
}
```

**响应示例**:
```json
{
  "success": true,
  "message": "模型已删除"
}
```

### 4.6 特征重要性

**接口**: `GET /api/models/feature-importance/`

**描述**: 获取模型的特征重要性

**查询参数**:
- `path`: 模型文件路径

**响应示例**:
```json
{
  "features": [
    "close_lag_1",
    "close_lag_2",
    "close_ma_5",
    "rsi"
  ],
  "importance": [0.35, 0.22, 0.18, 0.12]
}
```

---

## 5. 报告生成接口

### 5.1 生成PDF报告

**接口**: `POST /api/reports/generate/`

**描述**: 生成金融分析PDF报告

**请求参数**:
```json
{
  "symbol": "USDCNY=X",
  "start_date": "2024-11-01",
  "end_date": "2024-11-20",
  "include_charts": true,
  "include_statistics": true,
  "include_predictions": true
}
```

**响应示例**:
```json
{
  "success": true,
  "report_path": "reports/report_USDCNYX_20241120_103045.pdf",
  "file_size": 524288,
  "download_url": "/api/reports/download/?path=report_USDCNYX_20241120_103045.pdf"
}
```

### 5.2 下载报告

**接口**: `GET /api/reports/download/`

**描述**: 下载生成的PDF报告

**查询参数**:
- `path`: 报告文件路径

**响应**: PDF文件流

**Headers**:
```
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"
```

---

## 6. 系统管理接口

### 6.1 健康检查

**接口**: `GET /api/health/`

**描述**: 检查系统健康状态

**响应示例**:
```json
{
  "status": "healthy",
  "database": "connected",
  "cache": "available",
  "version": "1.0.0",
  "timestamp": "2024-11-20T10:30:00Z"
}
```

### 6.2 系统统计

**接口**: `GET /api/system/stats/`

**描述**: 获取系统统计信息

**响应示例**:
```json
{
  "total_symbols": 6,
  "total_records": 15420,
  "total_models": 4,
  "total_reports": 25,
  "disk_usage": {
    "database": "125 MB",
    "models": "18 MB",
    "reports": "52 MB"
  },
  "last_etl_run": "2024-11-20T09:00:00Z"
}
```

---

## 错误代码

| 代码 | 说明 |
|------|------|
| 400 | 请求参数错误 |
| 401 | 未授权 |
| 403 | 禁止访问 |
| 404 | 资源不存在 |
| 500 | 服务器内部错误 |
| 503 | 服务暂时不可用 |

## 错误响应格式

```json
{
  "success": false,
  "error": "错误类型",
  "detail": "详细错误信息",
  "timestamp": "2024-11-20T10:30:00Z"
}
```

---

## 接口调用示例

### Python
```python
import requests

# 采集数据
response = requests.post(
    'http://127.0.0.1:8000/api/data/fetch-latest/',
    json={'symbols': ['USDCNY=X'], 'days': 30}
)
data = response.json()

# 查询数据
response = requests.get(
    'http://127.0.0.1:8000/api/data/timeseries/',
    params={
        'symbols': 'USDCNY=X,GC=F',
        'start_date': '2024-11-01',
        'end_date': '2024-11-20'
    }
)
data = response.json()
```

### JavaScript
```javascript
// 采集数据
const response = await fetch('http://127.0.0.1:8000/api/data/fetch-latest/', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    symbols: ['USDCNY=X'],
    days: 30
  })
})
const data = await response.json()

// 查询数据
const response = await axios.get('http://127.0.0.1:8000/api/data/timeseries/', {
  params: {
    symbols: 'USDCNY=X,GC=F',
    start_date: '2024-11-01',
    end_date: '2024-11-20'
  }
})
```

### cURL
```bash
# 采集数据
curl -X POST http://127.0.0.1:8000/api/data/fetch-latest/ \
  -H "Content-Type: application/json" \
  -d '{"symbols": ["USDCNY=X"], "days": 30}'

# 查询数据
curl "http://127.0.0.1:8000/api/data/timeseries/?symbols=USDCNY=X&start_date=2024-11-01&end_date=2024-11-20"
```

---

**API版本**: v1.0  
**最后更新**: 2024-11-20
