# 安全政策

## 支持的版本

| 版本 | 支持状态 |
|------|---------|
| 0.6.x | ✅ 支持 |
| < 0.6 | ❌ 不支持 |

## 报告漏洞

如果您发现安全漏洞，请**不要**在 GitHub Issues 公开报告。

请发送邮件至: **security@finlab.com**

包含以下信息:
- 漏洞描述
- 复现步骤
- 可能的影响范围
- 建议的修复方案（如有）

我们承诺:
- 在 24 小时内确认收到
- 在 72 小时内提供初步评估
- 在修复后公开致谢（如您愿意）

## 安全最佳实践

### 部署清单

1. **SECRET_KEY**: 使用至少 50 字符的随机字符串
2. **DEBUG**: 生产环境必须设为 `False`
3. **ALLOWED_HOSTS**: 明确列出允许的域名
4. **CORS**: 限制为已知前端域名
5. **HTTPS**: 启用 SSL/TLS
6. **数据库密码**: 使用强密码并定期轮换
7. **API 密钥**: 使用环境变量，不要提交到代码库

### 环境变量

```bash
# 生成安全的 SECRET_KEY
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

### 依赖更新

定期检查并更新依赖:

```bash
# 后端
pip list --outdated
pip install --upgrade <package>

# 前端
npm outdated
npm update
```






