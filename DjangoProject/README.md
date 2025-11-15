# FinLab - 宏观指标汇率黄金联动分析与预测系统

基于 Django + Vue 的金融数据分析与机器学习平台，覆盖数据采集、清洗、建模、可视化和导出全流程。

## 项目概述

**项目方向**: 宏观指标—汇率/黄金联动分析与预测（方向 B）

### 核心功能
- ✅ **数据采集**: Yahoo Finance (汇率、黄金、指数)、World Bank (宏观指标)
- ✅ **数据存储**: MySQL 时序数据库，支持版本化与元数据管理
- ✅ **RESTful API**: 完整的 DRF 接口，支持 CRUD 与复杂查询
- ⏳ **数据清洗**: ETL 流水线（规划中）
- ⏳ **机器学习**: 回归/分类/聚类/时序预测（规划中）
- ⏳ **可视化**: ECharts 多轴时序图、热力图、特征重要性（规划中）
- ⏳ **导出**: CSV/Excel/JSON/PNG/PDF（规划中）

### 技术栈

**后端**
- Django 5.2.8 + Django REST Framework 3.16
- MySQL 8.0 (PyMySQL)
- pandas、numpy、scikit-learn、statsmodels
- yfinance、requests
- APScheduler (定时任务)

**前端** (规划中)
- Vue 3 + Vite
- Element Plus (UI组件)
- ECharts (数据可视化)
- Axios (HTTP客户端)

## 快速开始

### 环境要求
- Python 3.13+
- MySQL 8.0
- Node.js 20+ (前端开发)

### 后端安装

```powershell
# 1. 创建虚拟环境
cd d:\fu2\DjangoProject
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. 安装依赖
pip install -r requirements.txt

# 3. 配置数据库（确保 MySQL 已启动）
# 修改 .env 文件（参考 .env.example）

# 4. 数据库迁移
python manage.py migrate

# 5. 创建管理员（可选）
python manage.py createsuperuser

# 6. 启动开发服务器
python manage.py runserver 8000
```

### 测试 API

```powershell
# 运行自动化测试
python test_api.py
```

访问:
- API 根: http://127.0.0.1:8000/api/
- 健康检查: http://127.0.0.1:8000/api/health/
- Django Admin: http://127.0.0.1:8000/admin/

## 项目结构

```
DjangoProject/
├── DjangoProject/          # Django 项目配置
│   ├── settings.py         # 设置（数据库、CORS等）
│   ├── urls.py            # 根路由
│   └── __init__.py        # PyMySQL 注册
├── api/                   # 主应用
│   ├── models.py          # 9个核心数据模型
│   ├── serializers.py     # DRF 序列化器
│   ├── views.py           # API 视图与 ViewSet
│   ├── urls.py            # API 路由
│   ├── collectors.py      # 数据采集服务
│   ├── admin.py           # Django Admin 配置
│   └── migrations/        # 数据库迁移
├── requirements.txt       # Python 依赖
├── .env.example          # 环境变量模板
├── test_api.py           # API 测试脚本
├── API_DOCUMENTATION.md  # API 文档
└── README.md             # 本文件
```

## 数据模型

### 核心表
- **DataSource**: 数据源定义 (yfinance, worldbank等)
- **Indicator**: 指标元数据 (代码、名称、类别、频率)
- **TimeSeries**: 时间序列 (符号、名称、数据统计)
- **TimeSeriesData**: 时序数据点 (OHLCV)
- **ETLRun**: 采集/清洗任务记录
- **FeatureSet**: 特征集版本
- **ModelRun**: 模型训练任务
- **Prediction**: 预测结果
- **Export**: 导出任务

## API 端点示例

### 数据采集
```bash
curl -X POST http://127.0.0.1:8000/api/collect/ \
  -H "Content-Type: application/json" \
  -d '{
    "source_type": "yfinance",
    "parameters": {
      "symbols": ["USDCNY=X", "XAUUSD=X"],
      "start_date": "2024-01-01",
      "end_date": "2024-12-31"
    }
  }'
```

### 查询数据
```bash
curl "http://127.0.0.1:8000/api/timeseries/?symbol=USDCNY=X&start_date=2024-01-01"
```

### 相关性分析
```bash
curl -X POST http://127.0.0.1:8000/api/metrics/correlation/ \
  -H "Content-Type: application/json" \
  -d '{
    "symbols": ["USDCNY=X", "XAUUSD=X", "DX-Y.NYB"],
    "start_date": "2024-01-01"
  }'
```

完整 API 文档见 [API_DOCUMENTATION.md](./API_DOCUMENTATION.md)

## 已完成功能

### ✅ 后端核心
- [x] Django + MySQL 环境搭建
- [x] 9个数据模型设计与迁移
- [x] DRF 序列化器与 ViewSet
- [x] Yahoo Finance 数据采集器 (汇率、黄金、指数)
- [x] World Bank 数据采集器 (宏观指标)
- [x] RESTful API (健康检查、采集、查询、相关性)
- [x] ETL 任务管理与日志
- [x] Django Admin 管理界面
- [x] API 自动化测试

## 下一步计划

### 🔄 数据清洗与特征工程
- [ ] 缺失值处理
- [ ] 异常值检测与处理
- [ ] 归一化/标准化
- [ ] 滞后特征生成
- [ ] 滚动统计特征

### 🤖 机器学习模块
- [ ] **回归**: Ridge、XGBoost (目标:汇率/黄金收益)
- [ ] **分类**: 风险开/关状态 (LightGBM/LogisticRegression)
- [ ] **聚类**: 宏观状态 (KMeans/GMM)
- [ ] **时序**: Prophet/ARIMA 基线对比
- [ ] 模型评估与持久化

### 📊 前端开发
- [ ] Vue3 + Vite 项目搭建
- [ ] Element Plus UI 组件集成
- [ ] 数据采集控制面板
- [ ] ECharts 时序图表（多轴、K线）
- [ ] 相关性热力图
- [ ] 模型训练与评估页面
- [ ] 预测结果展示
- [ ] 数据导出功能

### 📤 导出与报告
- [ ] CSV/Excel 导出
- [ ] JSON 导出
- [ ] PNG 图表导出
- [ ] PDF 报告生成
- [ ] LLM 自动摘要（可选）

### 🔧 其他
- [ ] 用户认证 (JWT)
- [ ] 定时任务调度 (APScheduler)
- [ ] 异步任务处理 (Celery，可选)
- [ ] 单元测试覆盖
- [ ] Docker 部署配置

## 数据源

### Yahoo Finance (yfinance)
- **USDCNY=X**: 美元/人民币汇率
- **XAUUSD=X**: 黄金/美元
- **DX-Y.NYB**: 美元指数
- **GC=F**: 黄金期货
- **CL=F**: 原油期货

### World Bank
- **NY.GDP.MKTP.KD.ZG**: GDP 实际增长率
- **FP.CPI.TOTL.ZG**: CPI 通胀率
- **SL.UEM.TOTL.ZS**: 失业率
- **NY.GDP.MKTP.CD**: GDP (当前美元)

## 开发指南

### 添加新数据源
1. 在 `api/collectors.py` 创建新的 Collector 类
2. 继承 `BaseCollector`
3. 实现 `get_source_type()` 和 `collect()` 方法
4. 在 `run_collection_task()` 中注册

### 添加新 API 端点
1. 在 `api/views.py` 创建视图函数或 ViewSet
2. 在 `api/serializers.py` 创建对应序列化器
3. 在 `api/urls.py` 注册路由

### 数据库变更
```powershell
python manage.py makemigrations
python manage.py migrate
```

## 常见问题

### MySQL 连接失败
- 确认 MySQL 服务已启动: `Start-Service MySQL80`
- 检查 `.env` 中的数据库配置
- 确认已安装 `pymysql` 和 `cryptography`

### 依赖安装失败
- 清除代理: `$env:HTTP_PROXY=''; $env:HTTPS_PROXY=''; $env:ALL_PROXY=''`
- 使用镜像: `pip install -i https://pypi.tuna.tsinghua.edu.cn/simple <package>`

### yfinance 数据获取失败
- 检查网络连接
- 确认符号代码正确
- 调整日期范围

## 贡献

欢迎提交 Issue 和 Pull Request！

## 许可

MIT License

## 联系方式

- 项目仓库: (待添加)
- 问题反馈: (待添加)

---

**当前版本**: v0.1.0-alpha  
**最后更新**: 2024-11-13  
**状态**: 开发中（后端 API 已完成，前端开发中）
