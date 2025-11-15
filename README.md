# FinLab - 宏观指标汇率黄金联动分析系统

完整的金融数据分析与机器学习平台，基于 **Django + Vue3 + MySQL**。

## 🎯 项目概述

本项目是一个完整的金融数据分析系统，涵盖数据采集、清洗、建模、可视化和导出全流程。

### 核心功能

- ✅ **数据采集**: Yahoo Finance (汇率、黄金、指数)、World Bank (宏观指标)
- ✅ **数据存储**: MySQL 时序数据库
- ✅ **RESTful API**: 11个完整接口
- ✅ **前端界面**: Vue3 + Element Plus + ECharts
- ✅ **数据可视化**: K线图、折线图、热力图
- ✅ **相关性分析**: 实时计算与可视化
- ⏳ **机器学习**: 回归/分类/聚类（规划中）
- ⏳ **数据导出**: 多格式导出（规划中）

## 🏗️ 技术架构

### 后端
- **框架**: Django 5.2.8 + DRF 3.16
- **数据库**: MySQL 8.0 (PyMySQL)
- **数据处理**: pandas, numpy, scikit-learn, statsmodels
- **数据源**: yfinance, World Bank API
- **任务调度**: APScheduler

### 前端
- **框架**: Vue 3.5 + Vite
- **UI组件**: Element Plus 2.11
- **图表**: ECharts 6.0
- **HTTP**: Axios
- **路由**: Vue Router 4

### 数据库
- **9个核心表**: DataSource, Indicator, TimeSeries, TimeSeriesData, ETLRun, FeatureSet, ModelRun, Prediction, Export

## 🚀 快速开始

### 环境要求
- Python 3.13+
- Node.js 20+
- MySQL 8.0

### 1. 后端启动

```powershell
# 进入后端目录
cd DjangoProject

# 激活虚拟环境
.\.venv\Scripts\Activate.ps1

# 启动服务器
python manage.py runserver 8000

# 或使用快速启动脚本
.\start_server.ps1
```

后端地址: http://127.0.0.1:8000

### 2. 前端启动

```powershell
# 进入前端目录
cd vue

# 启动开发服务器
npm run dev
```

前端地址: http://localhost:5173

## 📱 功能截图

### 系统页面

- **数据概览**: 统计卡片、数据列表、系统状态
- **数据采集**: Yahoo Finance、World Bank 数据源
- **数据可视化**: K线图、折线图、缩放导航
- **相关性分析**: 热力图、相关性矩阵表格
- **模型训练**: ML流水线规划（开发中）
- **数据导出**: 多格式导出（开发中）

## 📡 API 端点

### 核心接口

| 端点 | 方法 | 功能 | 状态 |
|------|------|------|------|
| `/api/health/` | GET | 健康检查 | ✅ |
| `/api/collect/` | POST | 数据采集 | ✅ |
| `/api/symbols/` | GET | 符号列表 | ✅ |
| `/api/timeseries/` | GET | 时序数据 | ✅ |
| `/api/metrics/correlation/` | POST | 相关性分析 | ✅ |
| `/api/series/` | GET | 时间序列管理 | ✅ |
| `/api/etl-runs/` | GET | ETL任务列表 | ✅ |

完整文档: [DjangoProject/API_DOCUMENTATION.md](./DjangoProject/API_DOCUMENTATION.md)

## 🗂️ 项目结构

```
fu2/
├── DjangoProject/          # 后端 Django 项目
│   ├── api/               # 主应用
│   │   ├── models.py      # 数据模型
│   │   ├── views.py       # API 视图
│   │   ├── serializers.py # DRF 序列化
│   │   ├── collectors.py  # 数据采集
│   │   └── urls.py        # 路由配置
│   ├── DjangoProject/     # 项目配置
│   ├── requirements.txt   # Python 依赖
│   ├── test_api.py        # API 测试
│   └── README.md          # 后端文档
│
├── vue/                   # 前端 Vue 项目
│   ├── src/
│   │   ├── views/         # 页面组件
│   │   │   ├── Dashboard.vue
│   │   │   ├── DataCollect.vue
│   │   │   ├── Visualization.vue
│   │   │   ├── Analysis.vue
│   │   │   ├── Models.vue
│   │   │   └── Export.vue
│   │   ├── router/        # 路由配置
│   │   ├── api/           # API 封装
│   │   └── utils/         # 工具函数
│   ├── package.json       # 前端依赖
│   └── vite.config.js     # Vite 配置
│
└── README.md              # 本文件
```

## 💡 使用示例

### 1. 采集数据

在浏览器中打开 http://localhost:5173，进入"数据采集"页面：

1. 选择 Yahoo Finance 标签
2. 选择符号: USDCNY=X, XAUUSD=X
3. 设置日期范围
4. 点击"开始采集"

### 2. 查看可视化

进入"数据可视化"页面：

1. 选择数据系列
2. 设置日期范围
3. 查看 K线图/折线图
4. 使用缩放导航查看细节

### 3. 相关性分析

进入"相关性分析"页面：

1. 选择至少2个数据系列
2. 点击"分析"
3. 查看热力图和相关性矩阵

## 🧪 测试

### 后端API测试

```powershell
cd DjangoProject
python test_api.py
```

测试结果应显示 6/6 通过。

### 前端测试

浏览器访问 http://localhost:5173，测试各个页面功能。

## 📊 已实现功能

### ✅ 后端
- [x] 9个数据模型设计
- [x] Yahoo Finance 数据采集
- [x] World Bank 数据采集
- [x] RESTful API 接口
- [x] ETL 任务管理
- [x] Django Admin 管理
- [x] 相关性计算

### ✅ 前端
- [x] 侧边导航布局
- [x] 数据概览仪表盘
- [x] 数据采集控制面板
- [x] ECharts 数据可视化
- [x] 相关性分析热力图
- [x] 响应式设计

## 🔜 下一步计划

### 数据清洗
- [ ] 缺失值处理
- [ ] 异常值检测
- [ ] 归一化/标准化
- [ ] 特征工程

### 机器学习
- [ ] Ridge/XGBoost 回归
- [ ] LightGBM 分类
- [ ] KMeans 聚类
- [ ] Prophet/ARIMA 时序

### 导出功能
- [ ] CSV/Excel 导出
- [ ] PNG 图表导出
- [ ] PDF 报告生成
- [ ] LLM 自动摘要

## 🐛 已知问题

1. **Windows PowerShell 执行策略**: 需要临时设置执行策略
   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   ```

2. **MySQL 服务**: 需要手动启动或以管理员身份运行
   ```powershell
   Start-Service MySQL80
   ```

3. **代理问题**: pip 安装时可能遇到 SOCKS 代理错误，需清空代理环境变量

## 📝 常用命令

### 后端

```powershell
# 创建迁移
python manage.py makemigrations

# 执行迁移
python manage.py migrate

# 创建管理员
python manage.py createsuperuser

# 启动服务器
python manage.py runserver 8000

# 测试 API
python test_api.py
```

### 前端

```powershell
# 安装依赖
npm install

# 开发模式
npm run dev

# 构建生产版本
npm run build

# 预览生产构建
npm run preview
```

## 🔗 相关链接

- Django 文档: https://docs.djangoproject.com/
- Vue3 文档: https://vuejs.org/
- Element Plus: https://element-plus.org/
- ECharts: https://echarts.apache.org/
- yfinance: https://github.com/ranaroussi/yfinance

## 📄 许可证

MIT License

## 👥 贡献

欢迎提交 Issue 和 Pull Request！

---

**当前版本**: v0.2.0-alpha  
**最后更新**: 2024-11-13  
**状态**: ✅ 后端完成 | ✅ 前端基础完成 | ⏳ ML模块开发中
