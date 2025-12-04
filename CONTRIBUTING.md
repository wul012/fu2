# 贡献指南

感谢您对 FinLab 项目的关注！本文档将指导您如何参与项目开发。

## 🚀 快速开始

### 环境要求

- Python 3.11+
- Node.js 20+
- MySQL 8.0
- Redis (可选，用于缓存)

### 本地开发

```bash
# 1. 克隆仓库
git clone https://github.com/your-org/finlab.git
cd finlab

# 2. 后端设置
cd DjangoProject
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 3. 配置环境变量
cp env.example .env
# 编辑 .env 填入数据库密码等

# 4. 数据库迁移
python manage.py migrate

# 5. 启动后端
python manage.py runserver 8000

# 6. 前端设置（新终端）
cd vue
npm install
npm run dev
```

### Docker 开发

```bash
# 使用 Docker Compose 一键启动
docker-compose -f docker-compose.dev.yml up -d
```

## 📝 开发规范

### Git 工作流

1. **Fork** 仓库到你的账户
2. 创建功能分支: `git checkout -b feature/your-feature`
3. 提交更改: `git commit -m 'feat: add new feature'`
4. 推送分支: `git push origin feature/your-feature`
5. 创建 **Pull Request**

### 提交消息格式

遵循 [Conventional Commits](https://www.conventionalcommits.org/):

```
<type>(<scope>): <description>

[optional body]

[optional footer]
```

**类型 (type)**:
- `feat`: 新功能
- `fix`: 修复 bug
- `docs`: 文档更新
- `style`: 代码格式（不影响功能）
- `refactor`: 重构
- `perf`: 性能优化
- `test`: 测试相关
- `chore`: 构建/工具

**示例**:
```
feat(api): add Monte Carlo simulation endpoint

- Implement GARCH-based volatility prediction
- Add threshold probability calculation
- Include VaR calculation

Closes #123
```

### 代码风格

**Python (后端)**:
- 使用 Black 格式化: `black api/`
- 使用 isort 排序导入: `isort api/`
- 使用 flake8 检查: `flake8 api/`
- 类型注解: 使用 `typing` 模块

**JavaScript/Vue (前端)**:
- 使用 ESLint: `npm run lint`
- 组件使用 `<script setup>` 语法
- 使用 Composition API

## 🧪 测试

### 后端测试

```bash
cd DjangoProject

# 运行所有测试
pytest

# 带覆盖率
pytest --cov=api --cov-report=html

# 只运行特定测试
pytest tests/test_api_endpoints.py -v
```

### 前端测试

```bash
cd vue

# 运行测试
npm run test

# 带 UI
npm run test:ui

# 覆盖率
npm run test:coverage
```

### 测试覆盖率要求

- 后端: ≥60%
- 前端: ≥40%

## 📁 项目结构

```
finlab/
├── DjangoProject/           # 后端
│   ├── api/                 # 主应用
│   │   ├── views/           # 视图模块
│   │   ├── models.py        # 数据模型
│   │   ├── serializers.py   # 序列化器
│   │   ├── exceptions.py    # 异常处理
│   │   └── ...
│   ├── deep_learning/       # 深度学习模块
│   ├── tests/               # 测试
│   └── DjangoProject/
│       └── settings/        # 配置
│           ├── base.py      # 基础配置
│           ├── development.py
│           ├── production.py
│           └── testing.py
│
├── vue/                     # 前端
│   ├── src/
│   │   ├── api/             # API 服务
│   │   ├── views/           # 页面组件
│   │   ├── components/      # 通用组件
│   │   └── router/          # 路由
│   └── tests/               # 测试
│
├── .github/workflows/       # CI/CD
├── docker-compose.yml       # 生产部署
└── docker-compose.dev.yml   # 开发环境
```

## 🔍 代码审查标准

PR 必须满足:

1. ✅ 所有 CI 检查通过
2. ✅ 有足够的测试覆盖
3. ✅ 代码风格符合规范
4. ✅ 有清晰的提交消息
5. ✅ 更新相关文档

## 📋 Issue 指南

### 报告 Bug

请包含:
- 环境信息（OS、Python/Node 版本）
- 复现步骤
- 预期行为 vs 实际行为
- 相关日志/截图

### 功能请求

请描述:
- 问题/需求背景
- 建议的解决方案
- 可能的替代方案

## 📞 联系方式

- GitHub Issues: 首选沟通方式
- Email: admin@finlab.com

---

感谢您的贡献！🎉






