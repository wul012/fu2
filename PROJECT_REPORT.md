# FinLab 项目总结报告

## 一、项目整体概述

**项目名称**：FinLab - 宏观指标汇率黄金联动分析与预测系统  
**技术形态**：后端 Django + DRF + MySQL，前端 Vue3 + Vite + Element Plus + ECharts

**项目目标**：围绕“宏观经济指标 - 汇率/黄金”这一主线，搭建一个从数据采集、清洗、建模到可视化与导出的完整分析平台，支持：

- 从 Yahoo Finance、World Bank 等外部数据源采集金融与宏观数据；
- 将数据标准化存入本地 MySQL 数据库；
- 提供 RESTful API 供前端界面和外部程序访问；
- 基于时间序列构建特征，训练机器学习模型，并输出预测结果；
- 通过前端可视化展示走势、相关性和模型结果，并支持数据导出。

**当前完成度（基于代码和文档实际情况）：**

- 后端核心数据模型与 REST API：✅ 已完成
- 数据采集（Yahoo Finance + World Bank）：✅ 已完成
- 时序查询与相关性分析：✅ 已完成
- 前端 Vue3 界面与主要页面：✅ 已基本完成
- 机器学习流水线（回归 + 部分方向预测）：✅ 已有可用版本
- 数据导出（CSV / JSON / XLSX）：✅ 已实现
- 测试与自动化检查：✅ 有 HTTP 级脚本与基础 pytest 测试，但覆盖率有限
- 生产环境配置与安全加固：⏳ 仍主要面向开发环境

整体来看，本项目已经从“demo”上升到“小型产品原型”的水平：数据流闭环、前后端协同、机器学习模块贯通，适合作为课程设计或作品展示。

---

## 二、技术栈与开发环境

**后端：**

- 框架：Django 5.2.8
- API：Django REST Framework 3.16
- 数据库：MySQL 8.0（PyMySQL 驱动）
- 数据处理与机器学习：pandas、numpy、scikit-learn、statsmodels
- 外部数据源：yfinance（Yahoo Finance）、World Bank API（通过 requests）
- 调度组件：APScheduler（预留定时任务能力）
- 配置与工具：python-dotenv、pytest、pytest-django

**前端：**

- 框架：Vue 3 + Vite
- UI 组件：Element Plus
- 图表组件：ECharts
- 路由：Vue Router 4
- HTTP 客户端：Axios

**工程辅助：**

- PowerShell 启动脚本：`DjangoProject/start_server.ps1`
- 开发文档：根目录 `README.md`、`DjangoProject/README.md`、`DjangoProject/API_DOCUMENTATION.md`
- Warp AI 项目说明：`WARP.md`

---

## 三、整体架构设计

项目采用前后端分离架构：

- **后端 Django** 提供 RESTful API：负责数据建模、采集与落库、清洗与特征工程、模型训练与预测、数据导出等。
- **前端 Vue3 SPA** 通过 `/api/...` 调用后端接口完成展示与交互。
- 开发环境下由 Vite dev server 将 `/api` 请求代理到 `http://127.0.0.1:8000`，避免 CORS 问题。

**顶层目录结构（简要）：**

- `DjangoProject/`：后端 Django 项目
  - `DjangoProject/`：项目配置（settings、urls、wsgi、asgi）
  - `api/`：主业务 App（模型、视图、采集、清洗、特征工程、机器学习、导出等）
  - `API_DOCUMENTATION.md`：后端接口文档
  - `test_api.py`、`test_ml_api.py`、`test_correlation_fix.py`：HTTP 级测试脚本
  - `.env.example`：环境变量示例
- `vue/`：前端 Vue3 项目
  - `src/router/`：路由配置
  - `src/api/`：前端 API 封装
  - `src/utils/request.js`：Axios 配置与拦截
  - `src/views/`：各业务页面
- 根目录：若干 Python 实验脚本（数据采集/模型训练实验）和项目级文档（`README.md`、`WARP.md` 等）。

---

## 四、后端设计与实现

### 4.1 数据模型（`api/models.py`）

数据模型围绕“数据源 → 指标 → 时间序列 → ETL → 特征集 → 模型训练 → 预测 → 导出”这一完整链路设计：

1. **DataSource**
   - 表示数据源（如 Yahoo Finance、World Bank）。
   - 字段包括 `name`, `source_type`, `base_url`, `api_key_required`, `description`, `is_active` 等。
   - 作为其他实体（Indicator / ETLRun）的上游引用。

2. **Indicator**
   - 描述宏观/金融指标，如 GDP、CPI、汇率、指数等。
   - 字段包括 `code`, `name`, `category`, `frequency`, `unit`, `description`, `is_active`，并关联 `DataSource`。
   - `category` 细分为 `macro`, `fx`, `commodity`, `rate`, `index` 等，有利于前端过滤和查询。

3. **TimeSeries**
   - 某个 Indicator 下的具体时间序列（如 `USDCNY=X` 对应的美元/人民币汇率）。
   - 字段：`indicator`, `symbol`, `name`, `start_date`, `end_date`, `data_count`, `last_updated`, `is_active`, `metadata`。
   - 通过索引和联合唯一约束保证高效查询和数据一致性。

4. **TimeSeriesData**
   - 单个时间序列的具体数据点。
   - 字段：`series`, `date`, `value`, `open_value`, `high_value`, `low_value`, `close_value`, `volume` 等。
   - `unique_together(series, date)` 防重复；索引加快按日期和序列查询。

5. **ETLRun**
   - 记录数据采集/清洗/特征工程任务（ETL）的运行信息。
   - 字段包括 `task_type`（collect/clean/feature）、`status`、`start_time`、`end_time`、`records_processed`、`error_message`、`log`、`parameters` 等。
   - 便于排查问题及回溯任务历史。

6. **FeatureSet**
   - 抽象“特征集版本”，用于记录某次实验所用的特征列、目标列等。
   - 字段包括 `name`, `version`, `description`, `feature_columns`, `target_column` 等。

7. **ModelRun**
   - 记录一次模型训练任务。
   - 字段包括 `name`, `algorithm`, `task_type`, `feature_set`, `parameters`（超参配置）、`metrics`（评估指标）、`model_path`, `status`, `start_time`, `end_time`, `error_message` 等。
   - 为后续预测和模型管理提供可追踪的元信息。

8. **Prediction**
   - 存储基于某个 ModelRun 的预测结果。
   - 字段包括 `model_run`, `target_date`, `predicted_value`, `actual_value`, `confidence_lower`, `confidence_upper`, `metadata` 等。
   - 有利于对比“预测 vs 实际”，做回测和策略评估。

9. **Export**
   - 管理导出任务与生成的文件。
   - 字段包括 `export_type`, `file_name`, `file_path`, `file_size`, `status`, `parameters`, `error_message` 等。
   - 对应导出相关 API，以统一管理导出记录与文件生命周期。

整体来看，模型设计较为全面，覆盖了从原始数据到 ETL、特征、模型、预测、导出等多个层级，利于扩展和分析。

---

### 4.2 数据采集模块（`api/collectors.py`）

**YFinanceCollector**（Yahoo Finance）：

- 负责从 Yahoo Finance 采集汇率、黄金、指数等数据。
- 内置默认符号：`USDCNY=X`, `XAUUSD=X`, `DX-Y.NYB`, `GC=F`, `CL=F`。
- 对每个 symbol：
  1. 自动创建/获取对应的 `Indicator` 与 `TimeSeries`；
  2. 调用 `yf.Ticker(symbol).history(...)` 拉取一段时间内的日线数据；
  3. 将数据写入 `TimeSeriesData`（使用 `update_or_create` 防止重复）；
  4. 更新 `TimeSeries` 的 `start_date`, `end_date`, `data_count`, `last_updated` 等元信息。

**WorldBankCollector**（世界银行）：

- 负责按国家和指标采集宏观经济数据，如 GDP 增长率、CPI、失业率等。
- 通过 HTTP 请求 World Bank API，解析 JSON 返回结果；
- 使用 `country_code + indicator_code` 构造 `symbol`，并以每年 12 月 31 日作为时间点写入 `TimeSeriesData`。

**统一入口：`run_collection_task(source_type, parameters)`**

- 创建一条 `ETLRun` 记录，标记任务开始；
- 根据 `source_type` 选择对应 Collector 并执行采集；
- 记录采集条数和日志，更新任务状态为 `success` 或 `failed`，同时记录错误信息；
- 在异常情况下抛出错误，方便上层 API 捕获并返回相应错误响应。

该模块使采集逻辑清晰可扩展，新的数据源可以通过增加 Collector 子类接入。

---

### 4.3 数据清洗与对齐（`api/data_cleaning.py`）

**DataCleaner（单一 symbol 清洗）：**

- `load_data()`：从 `TimeSeriesData` 加载指定 symbol 的所有数据，构造以日期为索引的 DataFrame，并将 Decimal 转为 float。
- 缺失值处理：
  - `handle_missing_values(method='ffill'/'bfill'/'interpolate'/'drop')`
- 异常值检测与处理：
  - `detect_outliers(column='value', method='iqr'/'zscore', threshold=3)`
  - `remove_outliers(...)` / `clip_outliers(...)`
- 重采样与归一化：
  - `resample_data(freq='D'/'W'/'M', agg_method='last'/'mean'/'sum')`
  - `normalize_data(columns=None, method='minmax'/'zscore')`

**多序列对齐：`align_multiple_series(symbols, start_date, end_date)`**

- 对多个 symbol 的 `value` 列进行外连接合并，得到统一日期索引的宽表；
- 使用前向填充 + 后向填充处理缺失，再丢弃残余 NaN；
- 返回对齐后的 DataFrame，是相关性分析与特征工程的基础。

**清洗流水线：`run_cleaning_pipeline(symbol, config)`**

- 按配置顺序执行缺失值处理、异常值处理、重采样、归一化等步骤；
- 返回包含初始行数、最终行数、删除行数、列名、日期范围等信息的结果字典；
- 为今后构建“可配置的数据清洗流程”留出了接口。

---

### 4.4 特征工程模块（`api/feature_engineering.py`）

**FeatureEngineer** 针对对齐后的 DataFrame 提供丰富的特征构建能力：

- 滞后特征：`add_lag_features(lags=[1, 2, 3, 5, 7])`
- 滚动特征：`add_rolling_features(windows=[5, 10, 20], features=['mean', 'std', ...])`
- 差分特征：`add_diff_features(periods=[1, 7])`
- 百分比变化特征：`add_pct_change_features(periods=[1, 5, 10])`
- 技术指标：RSI、MACD、布林带、动量等（作用于指定价格列）；
- 日期特征：星期几、月份、季度、年份及对应的周期性 sin/cos 编码；
- 交互特征：自动或手工指定列对的乘积与比率。

**目标变量构造：`create_target_variable(df, target_col, horizon, target_type)`**

- 支持三类目标：
  - 连续值（价格等）；
  - 多分类方向（涨/跌/持平）；
  - 二分类（涨 or 跌）。

**特征集构建：`build_feature_set(symbols, target_symbol, config)`**

- 调用 `align_multiple_series` 对齐多 symbol；
- 使用 `FeatureEngineer` 叠加滞后、滚动、百分比、技术、日期等特征；
- 对目标 symbol 单独添加技术指标；
- 构造 `target` 列并丢弃目标缺失样本；
- 输出包含所有特征和目标变量的 DataFrame，可以直接用于训练模型。

---

### 4.5 机器学习模型与训练流水线

**MLModel（`api/ml_models.py`）：**

- 支持模型类型：`ridge`, `lasso`, `rf`, `xgboost`（可扩展）；
- 内部统一保存 `model`, `scaler`, `feature_names`, `metrics`, `metadata`；
- 提供：
  - `prepare_data()`：按时间顺序划分训练/测试集并标准化；
  - `train()` / `predict()`：训练与预测；
  - `evaluate()`：计算 MSE、RMSE、MAE、R²，以及价格方向准确率；
  - `cross_validate()`：基于时间序列切分的交叉验证；
  - `get_feature_importance()`：抽象层上的特征重要性获取；
  - `save_model()` / `load_model()`：统一保存和加载模型及相关信息。

**训练流水线：`train_model_pipeline(feature_df, config)`**

- 根据配置选择模型类型与超参数；
- 使用 TimeSeriesSplit 做简单超参搜索（例如不同 alpha 或树数）；
- 训练模型并评估训练与测试指标；
- 可选执行交叉验证，返回 CV 的 RMSE 统计；
- 计算特征重要性并保存模型到指定路径；
- 返回包括路径、指标、特征数、样本数等在内的训练结果。

**训练和预测 API（`api/ml_views.py`）：**

- `train_ml_model`：
  - 接收 `symbols`, `target_symbol`, `model_type`, `config` 等参数；
  - 针对**方向预测任务**实现了较为细致的特征构造与阈值搜索流程（Logistic 回归 + 校准 + 阈值调整）；
  - 针对**回归任务**则复用 `build_feature_set` 和 `train_model_pipeline`；
  - 训练完成后写入 `ModelRun` 记录，并追加 JSONL 和 Markdown 训练日志。

- `predict_next_value`：
  - 按 `model_path` 加载模型，从数据库拉取最新数据并构造与训练时一致的特征；
  - 对方向模型返回上涨概率、决策阈值和预测日期，对回归模型返回预测值和预测日期；
  - 将预测结果写入或更新 `Prediction` 表。

- 模型管理相关接口：
  - `list_models`：列出 `models/` 目录下所有模型文件及基础信息；
  - `model_info`：返回某个模型的类型、特征数、部分特征名、评估指标和 metadata；
  - `feature_importance`：在模型缺少内置重要性时，通过置乱特征并观察 F1 降幅估算特征重要性；
  - `delete_model`：删除 `models/` 目录下的模型文件并返回删除结果。

整体来说，机器学习部分不仅打通了训练和预测流程，还考虑了模型管理与可解释性（特征重要性），为进一步研究提供了基础设施。

---

### 4.6 业务 API 与导出功能

主要 API 汇总（部分）：

- 健康检查：`GET /api/health/`
- 数据采集：`POST /api/collect/`
- 可用符号列表：`GET /api/symbols/`
- 时序查询：`GET /api/timeseries/`（支持 symbol + 日期范围）
- 相关性分析：`POST /api/metrics/correlation/`
- 时间序列管理：
  - `GET /api/series/`（列表、分页、过滤）
  - `GET /api/series/{id}/data/`
- ETL 任务管理：`GET /api/etl-runs/` 等
- 数据清理/删除：`/api/data/clear-timeseries/`, `/api/data/delete-timeseries-range/`, `/api/data/clear-etl-runs/`
- 导出功能：
  - `POST /api/export/timeseries/`：导出为 csv/json/xlsx 文件并记录到 `Export`；
  - `GET /api/export/list/`：导出任务列表；
  - `GET /api/export/download/`：下载指定导出文件；
  - `POST /api/export/delete/`：删除导出文件及对应记录。

这些 API 的细节在 `API_DOCUMENTATION.md` 中有更完整说明。

---

## 五、前端设计与实现

前端主要作为后端 API 的可视化和交互层，使用 Vue3 + Element Plus 构建。

### 5.1 路由与页面（`vue/src/router/index.js`）

定义的核心路由：

- `/dashboard`：数据概览仪表盘（统计卡片、状态概览等）。
- `/collect`：数据采集页面（配置数据源、符号、时间范围等）。
- `/visualization`：时序数据可视化（K 线图、折线图、缩放导航等）。
- `/analysis`：相关性分析页面（热力图、相关性矩阵）。
- `/models`：模型训练与管理页面（配置参数、查看训练结果、模型列表等）。
- `/export`：导出管理页面（查看导出记录、触发导出、删除导出文件）。

通过 `meta.title` 设置页面标题，并统一加上 `- FinLab` 后缀。

### 5.2 API 封装（`vue/src/api/index.js`）

将后端主要接口封装为函数，统一使用 Axios 实例：

- 采集相关：`collectData`、`getETLRuns`、`clearTimeseriesData`、`clearEtlRuns`
- 时序相关：`getSymbols`、`getTimeSeries`、`getSeriesList`、`getSeriesData`
- 分析相关：`calculateCorrelation`
- 机器学习相关：`trainModel`、`getModels`、`getModelInfo`、`getFeatureImportance`、`predictValue`、`deleteModel`
- 导出相关：`exportTimeseries`、`listExports`、`deleteExport`

前端组件只需调用这些函数，不需要关心具体 URL 和请求配置，提高了可维护性。

### 5.3 请求与错误处理（`vue/src/utils/request.js`）

- 基于 Axios 创建实例，`baseURL='/api'`，由 Vite 代理到 Django；
- 请求拦截器预留了 token 注入位置；
- 响应拦截器：
  - 统一处理 HTTP 错误状态码（400/401/404/500 等）；
  - 使用 Element Plus 的 `ElMessage` 弹出错误信息；
  - 对网络错误（服务器未启动等）给出统一提示。

这使得前端错误体验较好，也减少了重复处理。

---

## 六、测试与运维相关

### 6.1 HTTP 级别测试脚本

- `test_api.py`：
  - 通过 requests 请求本地已运行的 Django 服务；
  - 验证健康检查、采集、符号列表、时序查询、相关性分析、ETL 列表等功能；
  - 更偏“端到端冒烟测试”。

- `test_ml_api.py`：
  - 针对机器学习相关 API（模型列表、模型信息、特征重要性、训练接口）做基础验证。

- `test_correlation_fix.py`：
  - 专门测试 `XAUUSD=X` 在相关性分析中的错误处理逻辑；
  - 验证当符号缺失或无数据时，API 能返回友好错误与建议（如提示使用 GC=F 代替等）。

### 6.2 pytest 单元测试（基础）

- 在后端引入了 pytest 与 pytest-django，并增加 `pytest.ini` 配置；
- 新建 `DjangoProject/tests/test_api_basic.py`，使用 Django test client 对以下情况进行单元测试：
  - `/api/health/` 正常返回；
  - 查询不存在 symbol 时返回 404；
  - 相关性分析中所有 symbol 不存在时返回 404，并附带 `missing_symbols` 列表。

当前单元测试覆盖率不高，但为后续系统化引入 pytest 提供了基础结构。

### 6.3 运维辅助脚本

- `DjangoProject/start_server.ps1`：
  - 检查虚拟环境是否存在并激活；
  - 检查并启动 `MySQL80` 服务；
  - 执行 `python manage.py migrate --no-input`；
  - 启动 Django 开发服务器并输出常用访问地址。

该脚本简化了在 Windows 环境中的后端启动流程，提高了日常开发效率。

---

## 七、已知问题与局限性（仅描述现状，不涉及具体修复方案）

1. **生产环境配置与安全（当前主要面向开发）**
   - `settings.py` 中 `DEBUG=True`、`SECRET_KEY` 硬编码、`CORS_ALLOW_ALL_ORIGINS=True`，且未启用认证与权限控制；
   - `.env.example` 提供了环境变量模板，但当前设置并未系统性应用到所有敏感配置（例如 SECRET_KEY）；
   - 对本地实验和课程项目来说是合理的，但若公开部署到公网，需要额外安全加固。

2. **数据采集中的边缘情况处理**
   - 在 Yahoo Finance 数据中，如果某些交易日关键字段（如 `Close`）为 NaN，可能在转换为 Decimal 时触发异常，从而导致该 symbol 本次采集失败；
   - 异常会被记录到 `ETLRun` 的日志和错误信息中，不会影响其他 symbol 的采集，但统计信息可能不够直观。

3. **TimeSeries.data_count 统计值的语义**
   - 当前实现中 `data_count` 通常记录“本次采集插入的记录数”，而不是“该时间序列的总记录数”；
   - 对于多次重复采集同一 symbol 的场景，`data_count` 与实际总条数可能不一致；
   - 不影响查询和分析逻辑，但在 UI 展示上可能带来偏差。

4. **参数校验与错误处理的严格程度**
   - 部分视图（如 `get_timeseries`、`calculate_correlation`）直接使用字符串形式的日期参数过滤，如果调用方提供完全非法的日期字符串，可能触发异常并导致 500；
   - 实际场景中前端代码会保证参数格式正确，但从防御性编程角度看，有一定提升空间。

5. **导出与删除接口路径策略较保守**
   - 导出与删除接口通过检查 `path` 是否以 `exports/` 开头来限制文件操作范围；
   - 在当前仅写入相对路径且统一固定目录的前提下是安全的，但未来若扩展为多目录或绝对路径导出，需要进一步设计路径策略。

6. **测试覆盖范围有限**
   - HTTP 测试脚本和基础 pytest 测试覆盖了主要 happy path 和部分错误路径，但对复杂场景（例如多模型、多特征配置、长时间序列边界等）的自动化测试尚不充足；
   - 对于课程/作品展示足够，但若作为长期维护项目，需要持续增加测试用例。

---

（本报告仅总结当前项目结构与实现现状，不包含具体优化与修复措施。若需进一步规划优化/修复方案，可在单独文档中展开。）
