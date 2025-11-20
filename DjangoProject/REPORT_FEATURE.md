# PDF 自动报告功能说明

## 📊 功能概述

FinLab 现在支持自动生成专业的 PDF 分析报告，包含：

- ✅ **数据统计摘要** - 均值、标准差、分位数等关键指标
- ✅ **数据趋势图表** - 专业的时序数据可视化
- ✅ **数据质量报告** - 缺失值、重复记录、完整性分析
- ✅ **最近数据表格** - 最新的数据记录展示
- ✅ **分析结论** - 基于数据的智能洞察

## 🚀 快速开始

### 1. 安装依赖

```bash
cd DjangoProject
pip install -r requirements.txt
```

新增依赖：
- `reportlab>=4.2.5` - PDF 生成
- `matplotlib>=3.9.0` - 图表生成
- `pillow>=11.0.0` - 图像处理

### 2. 启动服务

```bash
python manage.py runserver 8000
```

### 3. 使用前端界面

1. 访问 http://localhost:5173
2. 进入"数据导出"页面
3. 选择 **PDF 报告** 格式
4. 选择数据符号（如 USDCNY=X）
5. 可选设置日期范围
6. 点击"立即导出"

## 📡 API 使用

### 生成 PDF 报告

**端点**: `POST /api/export/report/`

**请求体**:
```json
{
  "symbol": "USDCNY=X",
  "start_date": "2024-01-01",
  "end_date": "2024-12-31",
  "include_charts": true,
  "include_statistics": true
}
```

**响应**:
```json
{
  "id": 1,
  "file_name": "report_USDCNY_20241201_143022.pdf",
  "file_path": "exports/report_USDCNY_20241201_143022.pdf",
  "file_size": 245678,
  "file_url": "/api/export/download/?path=exports/report_USDCNY_20241201_143022.pdf"
}
```

### 参数说明

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `symbol` | string | 是 | 数据符号，如 "USDCNY=X" |
| `start_date` | string | 否 | 开始日期 (YYYY-MM-DD) |
| `end_date` | string | 否 | 结束日期 (YYYY-MM-DD) |
| `include_charts` | boolean | 否 | 是否包含图表，默认 true |
| `include_statistics` | boolean | 否 | 是否包含统计分析，默认 true |

## 📋 报告内容

### 1. 标题页
- 报告生成时间
- 数据符号和名称
- 数据类别
- 数据范围
- 记录总数

### 2. 数据统计摘要
- 记录总数
- 平均值
- 标准差
- 最小值/最大值
- 25%/50%/75% 分位数

### 3. 数据趋势图表
- 高分辨率折线图（150 DPI）
- 自动日期格式化
- 填充区域增强可读性
- 网格线辅助分析

### 4. 数据质量报告
- 缺失值数量和比例
- 重复记录统计
- 数据完整性评分

### 5. 最近数据表格
- 最近 10 条数据记录
- 包含日期、开盘、最高、最低、收盘价

### 6. 分析结论
- 数据周期总结
- 数值范围分析
- 数据质量评估
- 波动性判断

## 🎨 报告样式

- **专业配色**: 使用品牌紫色渐变 (#667eea, #764ba2)
- **清晰排版**: A4 纸张，合理的边距和间距
- **表格美化**: 条纹背景、圆角边框
- **字体优化**: Helvetica 系列字体

## 💡 使用示例

### Python 代码调用

```python
import requests

# 生成报告
response = requests.post(
    'http://127.0.0.1:8000/api/export/report/',
    json={
        'symbol': 'USDCNY=X',
        'start_date': '2024-01-01',
        'end_date': '2024-12-31',
        'include_charts': True,
        'include_statistics': True
    }
)

if response.status_code == 200:
    data = response.json()
    print(f"报告已生成: {data['file_name']}")
    print(f"下载链接: http://127.0.0.1:8000{data['file_url']}")
```

### cURL 调用

```bash
curl -X POST http://127.0.0.1:8000/api/export/report/ \
  -H "Content-Type: application/json" \
  -d '{
    "symbol": "USDCNY=X",
    "start_date": "2024-01-01",
    "end_date": "2024-12-31",
    "include_charts": true,
    "include_statistics": true
  }'
```

## 📁 文件结构

```
DjangoProject/
├── api/
│   ├── report_generator.py    # PDF 报告生成器核心
│   ├── views.py               # 包含 generate_pdf_report 端点
│   └── urls.py                # API 路由配置
├── exports/                   # 生成的报告存储目录
│   └── report_*.pdf           # PDF 报告文件
└── requirements.txt           # 依赖配置
```

## 🔧 自定义报告

如果需要自定义报告内容或样式，可以修改 `api/report_generator.py`:

```python
# 修改颜色方案
report.styles.add(ParagraphStyle(
    name='CustomTitle',
    textColor=colors.HexColor('#your_color'),
    # ... 其他样式
))

# 添加新的章节
report.add_section_title("自定义章节")
report.add_paragraph("自定义内容...")

# 添加自定义图表
# 在 add_chart_from_dataframe 方法中修改
```

## 🐛 常见问题

### Q: 生成报告时出现 ImportError?
A: 确保已安装所有依赖：`pip install reportlab matplotlib pillow`

### Q: 中文显示乱码?
A: reportlab 默认支持英文，当前版本使用 Helvetica 字体。如需完整中文支持，需要注册中文字体：

```python
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
pdfmetrics.registerFont(TTFont('SimSun', 'path/to/simsun.ttf'))
```

### Q: 报告生成很慢?
A: 这是正常的，生成包含图表的 PDF 需要一定时间。已设置 120 秒超时，大多数情况下在 5-15 秒内完成。

### Q: 如何批量生成报告?
A: 可以编写脚本循环调用 API，或扩展后端添加批量生成功能。

## 📈 未来增强

计划添加的功能：
- [ ] 多符号对比报告
- [ ] 自定义报告模板
- [ ] 相关性分析章节
- [ ] 预测模型结果展示
- [ ] Word 格式导出
- [ ] 报告定时生成和发送

## 📝 许可证

MIT License

---

**版本**: v1.0.0  
**更新日期**: 2024-11-20  
**作者**: FinLab Team
