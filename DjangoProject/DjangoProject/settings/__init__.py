"""
Django Settings Package
根据环境变量自动加载对应配置
"""
import os

# DJANGO_ENV 是整个项目的“环境开关”：
# - development：本地开发，默认值，权限和跨域都更宽松
# - testing：自动化测试，使用内存 SQLite，更快也更独立
# - production：线上环境，要求从环境变量读取密钥和数据库信息
env = os.getenv('DJANGO_ENV', 'development')

if env == 'production':
    from .production import *
elif env == 'testing':
    from .testing import *
else:
    from .development import *





